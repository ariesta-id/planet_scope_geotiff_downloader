# /// script
# requires-python = ">=3.13"
# dependencies = [
#     "requests",
#     "python-dotenv",
# ]
# ///
import os
import json
import pathlib
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from dotenv import load_dotenv

load_dotenv()

def print_available_series():
    """
    Pretty prints the JSON of series available from the Planet Basemaps API.
    """
    api_key = os.getenv("PL_API_KEY")

    if not api_key:
        print("Error: PL_API_KEY environment variable not found.")
        print("Please set your Planet API key in the environment variables.")
        return

    url = "https://api.planet.com/basemaps/v1/series"

    headers = {"Authorization": f"api-key {api_key}"}

    try:
        response = requests.get(url, headers=headers)

        if response.status_code == 200:
            series_data = response.json()
            print(json.dumps(series_data, indent=2))
        else:
            print(f"Error: Received status code {response.status_code}")
            print(f"Response: {response.text}")

    except requests.exceptions.RequestException as e:
        print(f"An error occurred while making the request: {e}")
    except json.JSONDecodeError as e:
        print(f"An error occurred while parsing the JSON response: {e}")


def get_global_monthly_mosaic_id(mosaic_name: str):
    """
    Gets the ID of a Global Monthly mosaic by its name.

    Args:
        mosaic_name (str): Name of the mosaic (e.g. 'global_monthly_2022_01_mosaic')

    Returns:
        str: The ID of the mosaic, or None if not found
    """
    api_key = os.getenv("PL_API_KEY")

    if not api_key:
        print("Error: PL_API_KEY environment variable not found.")
        print("Please set your Planet API key in the environment variables.")
        return None

    url = "https://api.planet.com/basemaps/v1/mosaics"
    headers = {"Authorization": f"api-key {api_key}"}

    params = {
        "name__is": mosaic_name
    }

    try:
        response = requests.get(url, headers=headers, params=params)
        response.raise_for_status()

        mosaics = response.json().get("mosaics", [])
        if not mosaics:
            print(f"No mosaic found with name {mosaic_name}")
            return None

        mosaic = mosaics[0]
        return mosaic["id"]

    except requests.exceptions.RequestException as e:
        print(f"An error occurred while making the request: {e}")
        return None
    except json.JSONDecodeError as e:
        print(f"An error occurred while parsing the JSON response: {e}")
        return None


def download_global_monthly_quads(mosaic_name: str, bbox: list, output_dir: str = "./global_monthly_download"):
    """
    Downloads all quads for a Global Monthly mosaic intersecting a bounding box.

    Args:
        mosaic_name (str): Name of the Global Monthly mosaic (e.g. 'global_monthly_2022_01_mosaic')
        bbox (list): Area of interest as [lon_min, lat_min, lon_max, lat_max]
        output_dir (str): Directory to save the downloaded quads

    Returns:
        bool: True if download was successful, False otherwise
    """
    api_key = os.getenv("PL_API_KEY")

    if not api_key:
        print("Error: PL_API_KEY environment variable not found.")
        print("Please set your Planet API key in the environment variables.")
        return False

    # Setup session with retries
    session = requests.Session()
    session.auth = (api_key, "")
    retries = Retry(total=10, backoff_factor=1, status_forcelist=[429, 502, 503])
    session.mount("https://", HTTPAdapter(max_retries=retries))

    # Create output directory
    output_path = pathlib.Path(output_dir)
    output_path.mkdir(exist_ok=True)

    # Get mosaic ID by name
    print(f"Looking up mosaic: {mosaic_name}")
    mosaic_id = get_global_monthly_mosaic_id(mosaic_name)
    if not mosaic_id:
        print(f"Could not find mosaic with name: {mosaic_name}")
        return False

    print(f"Found mosaic: {mosaic_name} (id={mosaic_id})")

    # First, get the list of quads to download (without downloading yet)
    quad_params = {
        "bbox": ",".join(map(str, bbox))  # lx,ly,ux,uy in degrees
    }

    BASEMAPS_API_URL = "https://api.planet.com/basemaps/v1/mosaics"
    quads_url = f"{BASEMAPS_API_URL}/{mosaic_id}/quads"

    def paginated_get_quads(url, params):
        """Yield quad items over all pages."""
        while True:
            r = session.get(url, params=params)
            r.raise_for_status()
            page = r.json()
            for item in page["items"]:
                yield item
            if "_next" in page.get("_links", {}):
                url = page["_links"]["_next"]
                params = {}  # _next already encodes params
            else:
                break

    # Count total quads first
    all_quads = list(paginated_get_quads(quads_url, quad_params))
    print(f"Found {len(all_quads)} quads intersecting the area.")

    # Prepare list of quads to download (skip existing files)
    quads_to_download = []
    for quad in all_quads:
        quad_id = quad["id"]
        download_url = quad["_links"]["download"]  # direct COG link
        out_path = output_path / f"{mosaic_name}_{quad_id}.tif"

        # Only add to download list if file doesn't already exist
        if not out_path.exists():
            quads_to_download.append((quad_id, download_url, out_path))

    print(f"Will download {len(quads_to_download)} quads (skipping {len(all_quads) - len(quads_to_download)} existing files)")

    # Now download the quads
    try:
        for i, (quad_id, download_url, out_path) in enumerate(quads_to_download, 1):
            print(f"Downloading quad {i}/{len(quads_to_download)}: {quad_id} -> {out_path}")
            with session.get(download_url, stream=True) as r:
                r.raise_for_status()
                with open(out_path, "wb") as f:
                    for chunk in r.iter_content(chunk_size=1024 * 1024):
                        if chunk:
                            f.write(chunk)

        print(f"Download completed successfully! {len(quads_to_download)} quads downloaded.")
        return True

    except requests.exceptions.RequestException as e:
        print(f"An error occurred while downloading quads: {e}")
        return False


if __name__ == "__main__":
    # Test the functions
    print("Available series:")
    print_available_series()

    print("\nFinding Global Monthly mosaic for Gorontalo in January 2020:")

    # Example for January 2020
    # mosaic_name = "global_monthly_2020_01_mosaic"
    mosaic_name = "ps_partner_monthly_sen2_normalized_analytic_2021_01_mosaic"

    # Bounding box around the specific point: 123.050044, 0.702028
    point_lon, point_lat = 123.050044, 0.702028
    # Using a small buffer around the point: [lon_min, lat_min, lon_max, lat_max]
    gorontalo_bbox = [point_lon - 0.005, point_lat - 0.005,
                      point_lon + 0.005, point_lat + 0.005]  # About 550m x 550m

    success = download_global_monthly_quads(mosaic_name, gorontalo_bbox)
    if success:
        print("Download completed successfully!")
    else:
        print("Download failed.")