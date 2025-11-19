#!/usr/bin/env python3
# /// script
# requires-python = ">=3.13"
# dependencies = [
#     "python-dotenv",
#     "requests",
#     "geojson",
#     "shapely",
#     "pyyaml",
# ]
# ///

"""
Script to filter scenes by geojson and dates, then download the one with lowest cloud cover.
"""

import os
import requests
import json
import time
from datetime import datetime
from dotenv import load_dotenv
import geojson
import yaml
from shapely.geometry import shape, Polygon, mapping
from shapely.ops import unary_union


def download_lowest_cloud_cover_image(geojson_file, date_start, date_end, output_dir=None, item_type="PSScene",
                                      min_area_coverage=1, max_cloud_cover=0.5):
    """
    Filter scenes by geojson and dates, then download the one with lowest cloud cover that meets area coverage requirements.

    Args:
        geojson_file (str): Path to the geojson file defining the area of interest
        date_start (str): Start date in YYYY-MM-DD format
        date_end (str): End date in YYYY-MM-DD format
        output_dir (str): Directory to save the downloaded image (default: current directory)
        item_type (str): Type of item to search for (default: PSScene)
        min_area_coverage (float): Minimum required area coverage (0.0 to 1.0, default 0.5 = 50%)
        max_cloud_cover (float): Maximum allowed cloud cover (0.0 to 1.0, default 0.5 = 50%)

    Returns:
        str: Path to the downloaded file or None if download failed
    """
    # Load environment variables from .env file
    load_dotenv()

    # Load configuration from YAML file
    config = load_config()

    # Get the API key from environment variables
    API_KEY = os.getenv('PL_API_KEY')

    if not API_KEY:
        print("Error: PL_API_KEY not found in environment variables or .env file")
        return None

    # Setup Planet Data API base URL
    URL = "https://api.planet.com/data/v1"

    # Setup the session
    session = requests.Session()

    # Authenticate
    session.auth = (API_KEY, "")

    # Read the geojson file
    with open(geojson_file, 'r') as f:
        geojson_data = json.load(f)

    # Extract the geometry from the geojson
    geometry = geojson_data['features'][0]['geometry']

    # Create a Shapely geometry from the ROI
    roi_shape = shape(geometry)
    roi_area = roi_shape.area

    print(f"Getting filtered scenes from {date_start} to {date_end} for the area from {geojson_file}...")
    print(f"Minimum area coverage required: {min_area_coverage*100:.1f}%")
    print(f"Maximum cloud cover allowed: {max_cloud_cover*100:.1f}%")

    # Define the search parameters
    search_endpoint = f"{URL}/quick-search"

    # Create the request payload
    search_payload = {
        "item_types": [item_type],
        "filter": {
            "type": "AndFilter",
            "config": [
                {
                    "type": "DateRangeFilter",
                    "field_name": "acquired",
                    "config": {
                        "gte": f"{date_start}T00:00:00.000Z",
                        "lte": f"{date_end}T23:59:59.999Z"
                    }
                },
                {
                    "type": "GeometryFilter",
                    "field_name": "geometry",
                    "config": geometry
                },
                {
                    "type": "StringInFilter",
                    "field_name": "quality_category",
                    "config": ["standard"]
                },
                {
                    "type": "StringInFilter",
                    "field_name": "item_type",
                    "config": [item_type]
                }
            ]
        }
    }

    # Make the POST request to search for scenes
    print("Making API request to search for scenes...")
    res = session.post(search_endpoint, json=search_payload)

    print(f"Response Status Code: {res.status_code}")

    if res.status_code == 200:
        response_data = res.json()

        print(f"Found {len(response_data.get('features', []))} scenes")

        if len(response_data.get('features', [])) == 0:
            print("No scenes found matching the criteria.")
            return None

        # Filter scenes based on cloud cover and area coverage
        scenes = response_data.get('features', [])
        valid_scenes = []

        for scene in scenes:
            cloud_cover = float(scene['properties']['cloud_cover'])

            # Check max cloud cover constraint
            if cloud_cover > max_cloud_cover:
                continue

            # Calculate area coverage
            scene_geometry = shape(scene['geometry'])
            intersection = roi_shape.intersection(scene_geometry)
            area_coverage = intersection.area / roi_area

            # Check min area coverage constraint
            if area_coverage < min_area_coverage:
                continue

            valid_scenes.append({
                'scene': scene,
                'cloud_cover': cloud_cover,
                'area_coverage': area_coverage
            })

        if not valid_scenes:
            print(f"No scenes found that meet both cloud cover (≤{max_cloud_cover*100:.1f}%) "
                  f"and area coverage (≥{min_area_coverage*100:.1f}%) requirements.")
            return None

        print(f"Found {len(valid_scenes)} scenes that meet the requirements.")

        # Find the scene with the lowest cloud cover among valid scenes
        best_scene_data = min(valid_scenes, key=lambda x: x['cloud_cover'])
        best_scene = best_scene_data['scene']

        scene_id = best_scene['id']
        cloud_cover = best_scene['properties']['cloud_cover']
        acquisition_date = best_scene['properties']['acquired']
        area_coverage = best_scene_data['area_coverage']

        print(f"Best scene: {scene_id}")
        print(f"Cloud cover: {cloud_cover}")
        print(f"Area coverage: {area_coverage:.2%}")
        print(f"Acquisition date: {acquisition_date}")

        # Get the assets for this scene
        assets_url = f"{URL}/item-types/{item_type}/items/{scene_id}/assets/"
        print(f"Getting assets for scene {scene_id}...")
        assets_response = session.get(assets_url)

        if assets_response.status_code == 200:
            assets = assets_response.json()

            # Try to activate the ortho_analytic_4b_sr asset (GeoTIFF format)
            asset_type_to_activate = 'ortho_analytic_4b_sr'

            if asset_type_to_activate not in assets:
                # If ortho_analytic_4b_sr is not available, try ortho_visual as fallback
                asset_type_to_activate = 'ortho_visual'

            if asset_type_to_activate in assets:
                activation_url = assets[asset_type_to_activate]['_links']['activate']

                print(f"Activating {asset_type_to_activate} asset...")
                activation_response = session.post(activation_url)

                if activation_response.status_code in [200, 202, 204]:
                    print(f"Activation request sent successfully. Status code: {activation_response.status_code}")

                    # Poll for asset status until it becomes active
                    max_wait_time = config['activation']['max_wait_time']  # maximum wait time from config
                    wait_interval = config['activation']['wait_interval']  # wait interval from config
                    elapsed_time = 0

                    while elapsed_time < max_wait_time:
                        print(f"Waiting for asset to become active... ({elapsed_time}/{max_wait_time}s elapsed)")
                        time.sleep(wait_interval)
                        elapsed_time += wait_interval

                        # Get assets again to check status
                        assets_response = session.get(assets_url)
                        if assets_response.status_code == 200:
                            updated_assets = assets_response.json()

                            if asset_type_to_activate in updated_assets:
                                asset_status = updated_assets[asset_type_to_activate]['status']
                                print(f"Current asset status: {asset_status}")

                                if asset_status == 'active':
                                    print("Asset is now active! Downloading...")

                                    download_url = updated_assets[asset_type_to_activate]['location']

                                    # Download the image
                                    print(f"Downloading {asset_type_to_activate} asset...")
                                    img_response = session.get(download_url)

                                    if img_response.status_code == 200:
                                        # Use configured output directory if output_dir is not specified
                                        if output_dir is None:
                                            output_dir = config['download']['output_dir']

                                        # Create filename with scene ID, date, and cloud cover info
                                        file_ext = ".tif" if asset_type_to_activate == "ortho_analytic_4b_sr" else ".jpg"
                                        filename = f"{output_dir}/planet_{scene_id}_{asset_type_to_activate}_cloud_{cloud_cover:.2f}_coverage_{area_coverage:.2f}{file_ext}"

                                        # Ensure output directory exists
                                        os.makedirs(output_dir, exist_ok=True)

                                        with open(filename, 'wb') as f:
                                            f.write(img_response.content)
                                        print(f"Image downloaded successfully to {filename}")
                                        return filename
                                    else:
                                        print(f"Failed to download image. Status code: {img_response.status_code}")
                                        print(f"Response: {img_response.text}")
                                        return None
                                elif asset_status in ['activating', 'processing']:
                                    # Continue waiting
                                    continue
                                elif asset_status in ['inactive', 'failed']:
                                    print(f"Asset activation failed with status: {asset_status}")
                                    return None
                                else:
                                    print(f"Unexpected asset status: {asset_status}")
                                    return None
                            else:
                                print(f"{asset_type_to_activate} asset not found in updated assets list.")
                                return None
                        else:
                            print(f"Failed to get updated assets. Status code: {assets_response.status_code}")
                            return None
                    else:
                        print(f"Timeout: Asset did not become active within {max_wait_time} seconds.")
                        return None
                else:
                    print(f"Activation request failed. Status code: {activation_response.status_code}")
                    print(f"Response: {activation_response.text}")
                    return None
            else:
                print(f"No suitable assets available for this scene. Available assets:")
                for asset_type, asset_info in assets.items():
                    print(f"  {asset_type}: {asset_info.get('status', 'unknown status')}")
                return None
        else:
            print(f"Failed to get assets. Status code: {assets_response.status_code}")
            print(f"Response: {assets_response.text}")
            return None
    else:
        print(f"Error: API call failed with status code {res.status_code}")
        print(f"Response: {res.text}")
        return None


def load_config():
    """Load configuration from config.yaml file"""
    try:
        with open('config.yaml', 'r') as f:
            config = yaml.safe_load(f)
        return config
    except FileNotFoundError:
        print("Warning: config.yaml not found, using default values")
        return {
            'activation': {
                'max_wait_time': 600,  # 10 minutes
                'wait_interval': 30,   # 30 seconds
            },
            'download': {
                'output_dir': '.',
            }
        }
    except yaml.YAMLError as e:
        print(f"Error parsing config.yaml: {e}")
        return {
            'activation': {
                'max_wait_time': 600,  # 10 minutes
                'wait_interval': 30,   # 30 seconds
            },
            'download': {
                'output_dir': '.',
            }
        }


# Example usage
if __name__ == "__main__":
    # Example usage with your current setup
    result = download_lowest_cloud_cover_image(
        geojson_file="sample.geojson",
        date_start="2023-07-01",
        date_end="2023-07-31",
        output_dir=".",
        min_area_coverage=1,
        max_cloud_cover=0.5,
    )

    if result:
        print(f"Successfully downloaded: {result}")
    else:
        print("Download failed.")