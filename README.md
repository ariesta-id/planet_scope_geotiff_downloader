# Planet SDK

> **Note:** This code was vibe coded using Qwen3-Coder via Qwen Code. Please review carefully and use responsibly.

## Overview

This repository contains scripts for working with Planet Labs satellite imagery. The main script, `filter_and_download_lowest_cloud.py`, allows you to filter satellite scenes by geographical area (defined in a GeoJSON file) and date range, then automatically download the image with the lowest cloud cover that meets your area coverage requirements.

## Installation

This project uses `uv` as a fast, modern Python package manager. For installation instructions, visit the [uv installation guide](https://docs.astral.sh/uv/getting-started/installation/).

## Setup

1. Clone this repository
2. Copy the `.envsample` file to `.env` and add your Planet API key:
   ```bash
   cp .envsample .env
   ```
   Then edit `.env` and replace `YOUR_PLANET_API_KEY_HERE` with your actual Planet API key.

## Usage

Run the script directly with `uv`:

```bash
uv run filter_and_download_lowest_cloud.py
```

The script accepts the following parameters:
- `geojson_file`: Path to the GeoJSON file defining the area of interest
- `date_start`: Start date in YYYY-MM-DD format
- `date_end`: End date in YYYY-MM-DD format
- `output_dir`: Directory to save the downloaded image (default: current directory)
- `item_type`: Type of item to search for (default: PSScene)
- `min_area_coverage`: Minimum required area coverage (0.0 to 1.0, default 1.0 = 100%)
- `max_cloud_cover`: Maximum allowed cloud cover (0.0 to 1.0, default 0.5 = 50%)

### Example

```bash
uv run filter_and_download_lowest_cloud.py
```

## Dependencies

This script uses the following Python packages (automatically managed by uv):
- python-dotenv
- requests
- geojson
- shapely
- pyyaml