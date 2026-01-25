# /// script
# requires-python = ">=3.13"
# dependencies = [
#     "requests",
#     "python-dotenv",
# ]
# ///
import os
import json
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from dotenv import load_dotenv

load_dotenv()

def paginated_get_mosaics(url, headers, params=None):
    """Yield mosaic items over all pages."""
    # Setup session with retries
    session = requests.Session()
    retries = Retry(total=3, backoff_factor=1, status_forcelist=[429, 502, 503])
    session.mount("https://", HTTPAdapter(max_retries=retries))

    while True:
        r = session.get(url, headers=headers, params=params)
        r.raise_for_status()
        page = r.json()

        # Check the structure of the response
        if "mosaics" in page:
            # If the response contains a "mosaics" key
            items = page["mosaics"]
        elif "items" in page:
            # If the response contains an "items" key
            items = page["items"]
        else:
            # If neither, return empty list
            items = []

        for item in items:
            yield item

        # Check for next page link
        if "_links" in page and "_next" in page["_links"]:
            url = page["_links"]["_next"]
            params = {}  # _next already encodes params
        else:
            break

def list_available_mosaics():
    """
    Lists available Planet Basemaps mosaics with their names and IDs.
    """
    api_key = os.getenv("PL_API_KEY")

    if not api_key:
        print("Error: PL_API_KEY environment variable not found.")
        print("Please set your Planet API key in the environment variables.")
        return

    url = "https://api.planet.com/basemaps/v1/mosaics"
    headers = {"Authorization": f"api-key {api_key}"}

    try:
        # Get all mosaics using pagination
        all_mosaics = list(paginated_get_mosaics(url, headers))

        print(f"Total available mosaics: {len(all_mosaics)}")
        print("Available Planet Basemaps Mosaics:")
        print("-" * 50)

        for i, mosaic in enumerate(all_mosaics, 1):
            name = mosaic.get("name", "N/A")
            mosaic_id = mosaic.get("id", "N/A")
            updated = mosaic.get("updated", "N/A")

            print(f"{i:3d}. Name: {name}")
            print(f"     ID: {mosaic_id}")
            print(f"     Updated: {updated}")
            print("-" * 50)
    except requests.exceptions.RequestException as e:
        print(f"An error occurred while making the request: {e}")
    except json.JSONDecodeError as e:
        print(f"An error occurred while parsing the JSON response: {e}")

def list_global_monthly_mosaics():
    """
    Lists only Global Monthly mosaics.
    """
    api_key = os.getenv("PL_API_KEY")

    if not api_key:
        print("Error: PL_API_KEY environment variable not found.")
        print("Please set your Planet API key in the environment variables.")
        return

    url = "https://api.planet.com/basemaps/v1/mosaics"
    headers = {"Authorization": f"api-key {api_key}"}

    # Filter for global monthly mosaics
    params = {
        "name__contains": "global_monthly"
    }

    try:
        # Get all global monthly mosaics using pagination
        all_mosaics = list(paginated_get_mosaics(url, headers, params))

        print(f"Total Global Monthly mosaics: {len(all_mosaics)}")
        print("Available Global Monthly Mosaics:")
        print("-" * 50)

        for i, mosaic in enumerate(all_mosaics, 1):
            name = mosaic.get("name", "N/A")
            mosaic_id = mosaic.get("id", "N/A")
            updated = mosaic.get("updated", "N/A")

            print(f"{i:3d}. Name: {name}")
            print(f"     ID: {mosaic_id}")
            print(f"     Updated: {updated}")
            print("-" * 50)
    except requests.exceptions.RequestException as e:
        print(f"An error occurred while making the request: {e}")
    except json.JSONDecodeError as e:
        print(f"An error occurred while parsing the JSON response: {e}")

def list_non_global_monthly_mosaics():
    """
    Lists mosaics that are NOT Global Monthly mosaics.
    """
    api_key = os.getenv("PL_API_KEY")

    if not api_key:
        print("Error: PL_API_KEY environment variable not found.")
        print("Please set your Planet API key in the environment variables.")
        return

    url = "https://api.planet.com/basemaps/v1/mosaics"
    headers = {"Authorization": f"api-key {api_key}"}

    try:
        # Get all mosaics using pagination
        all_mosaics = list(paginated_get_mosaics(url, headers))

        # Filter out global monthly mosaics
        non_global_monthly = [m for m in all_mosaics if "global_monthly" not in m.get("name", "").lower()]

        print(f"Total non-Global Monthly mosaics: {len(non_global_monthly)}")
        print("Available Non-Global Monthly Mosaics:")
        print("-" * 50)

        for i, mosaic in enumerate(non_global_monthly, 1):
            name = mosaic.get("name", "N/A")
            mosaic_id = mosaic.get("id", "N/A")
            updated = mosaic.get("updated", "N/A")

            print(f"{i:3d}. Name: {name}")
            print(f"     ID: {mosaic_id}")
            print(f"     Updated: {updated}")
            print("-" * 50)
    except requests.exceptions.RequestException as e:
        print(f"An error occurred while making the request: {e}")
    except json.JSONDecodeError as e:
        print(f"An error occurred while parsing the JSON response: {e}")

if __name__ == "__main__":
    print("Listing all available mosaics...")
    list_available_mosaics()

    print("\nListing only Global Monthly mosaics...")
    list_global_monthly_mosaics()

    print("\nListing non-Global Monthly mosaics...")
    list_non_global_monthly_mosaics()