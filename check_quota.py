# /// script
# requires-python = ">=3.13"
# dependencies = [
#     "python-dotenv",
#     "requests",
# ]
# ///
"""
Script to check Planet API quota usage.
Supports checking via the experimental subscriptions endpoint and products endpoint.
"""

import os
import sys
import json
import argparse
import requests
from requests.auth import HTTPBasicAuth

# Load environment variables from .env file
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    # If dotenv is not installed, continue without loading .env
    pass


def get_api_key():
    """Get Planet API key from environment variable."""
    api_key = os.getenv('PL_API_KEY')
    if not api_key:
        raise ValueError("PL_API_KEY environment variable not set")
    return api_key


def check_subscriptions_quota(api_key):
    """
    Check quota via the experimental subscriptions endpoint.
    Works for quota-style plans.
    """
    url = "https://api.planet.com/auth/v1/experimental/public/my/subscriptions"

    try:
        response = requests.get(url, auth=HTTPBasicAuth(api_key, ''))
        response.raise_for_status()

        subscriptions = response.json()

        print("=== Subscriptions Quota Information ===")
        for subscription in subscriptions:
            print(f"Subscription: {subscription.get('id', 'Unknown')}")
            print(f"  Type: {subscription.get('type', 'Unknown')}")

            # Check for quota fields
            quota_sqkm = subscription.get('quota_sqkm')
            quota_used = subscription.get('quota_used')

            if quota_sqkm is not None and quota_used is not None:
                remaining = quota_sqkm - quota_used
                print(f"  Total Quota: {quota_sqkm} sq km")
                print(f"  Used: {quota_used} sq km")
                print(f"  Remaining: {remaining} sq km")
                print(f"  Usage Percentage: {(quota_used / quota_sqkm) * 100:.2f}%")
            else:
                print("  No quota information available for this subscription")

            print()

        return subscriptions

    except requests.exceptions.RequestException as e:
        print(f"Error fetching subscription quota: {e}")
        return None


def check_products_quota(api_key):
    """
    Check quota via the products endpoint.
    Works for quota-enabled products like Planetary Variables, ARPS, some PlanetScope.
    """
    url = "https://api.planet.com/account/v1/my/products"

    headers = {
        "Authorization": f"api-key {api_key}",
        "Content-Type": "application/json"
    }

    try:
        response = requests.get(url, headers=headers)
        response.raise_for_status()

        products = response.json().get('products', [])

        print("=== Products Quota Information ===")
        for product in products:
            print(f"Product: {product.get('id', 'Unknown')}")
            print(f"  Name: {product.get('name', 'Unknown')}")

            # Check for quota fields
            quota_total = product.get('quota_total')
            quota_used = product.get('quota_used')

            if quota_total is not None and quota_used is not None:
                remaining = quota_total - quota_used
                print(f"  Total Quota: {quota_total}")
                print(f"  Used: {quota_used}")
                print(f"  Remaining: {remaining}")
                print(f"  Usage Percentage: {(quota_used / quota_total) * 100:.2f}%")
            else:
                print("  No quota information available for this product")

            print()

        return products

    except requests.exceptions.RequestException as e:
        print(f"Error fetching products quota: {e}")
        return None


def main():
    parser = argparse.ArgumentParser(description="Check Planet API quota usage")
    parser.add_argument('--subscriptions', action='store_true',
                        help="Check quota via subscriptions endpoint")
    parser.add_argument('--products', action='store_true',
                        help="Check quota via products endpoint")

    args = parser.parse_args()

    try:
        api_key = get_api_key()
    except ValueError as e:
        print(f"Error: {e}")
        sys.exit(1)

    # If no specific option is selected, check both
    if not args.subscriptions and not args.products:
        args.subscriptions = True
        args.products = True

    if args.subscriptions:
        check_subscriptions_quota(api_key)

    if args.products:
        check_products_quota(api_key)


if __name__ == "__main__":
    main()