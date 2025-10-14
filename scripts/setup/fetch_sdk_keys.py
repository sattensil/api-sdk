#!/usr/bin/env python3
"""
Fetch SDK keys for environments after creating project/environment via API.
This is useful for getting the SDK keys you need for metrics/events.
"""
import argparse
import os
import sys
from typing import Dict, Any

import requests


def fetch_sdk_keys(access_token: str, project_key: str, base_url: str = "https://app.launchdarkly.com") -> Dict[str, str]:
    """Fetch SDK keys for all environments in a project."""
    url = f"{base_url}/api/v2/projects/{project_key}/environments"
    headers = {
        "Authorization": access_token,
        "Content-Type": "application/json",
    }
    
    response = requests.get(url, headers=headers)
    response.raise_for_status()
    
    environments = response.json()
    sdk_keys = {}
    
    for env in environments:
        env_key = env["key"]
        sdk_key = env.get("apiKey", {}).get("key")
        if sdk_key:
            sdk_keys[env_key] = sdk_key
            print(f"Environment '{env_key}': SDK key = {sdk_key}")
        else:
            print(f"Environment '{env_key}': No SDK key found")
    
    return sdk_keys


def main():
    parser = argparse.ArgumentParser(description="Fetch SDK keys for LaunchDarkly environments")
    parser.add_argument("--project", default=os.getenv("LD_PROJECT_KEY"), help="LaunchDarkly project key")
    parser.add_argument("--token", default=os.getenv("LD_ACCESS_TOKEN"), help="LaunchDarkly access token")
    parser.add_argument("--base", default=os.getenv("LD_API_BASE", "https://app.launchdarkly.com"), help="LaunchDarkly API base URL")
    args = parser.parse_args()
    
    if not args.project or not args.token:
        print("Error: LD_PROJECT_KEY and LD_ACCESS_TOKEN must be set (or passed via --project/--token)")
        sys.exit(1)
    
    try:
        sdk_keys = fetch_sdk_keys(args.token, args.project, args.base)
        print(f"\nFound {len(sdk_keys)} SDK keys")
        
        # Print as export commands for easy copy-paste
        print("\nExport commands:")
        for env_key, sdk_key in sdk_keys.items():
            print(f"export LD_SDK_KEY_{env_key.upper()}={sdk_key}")
            
    except requests.HTTPError as e:
        print(f"Error fetching SDK keys: {e}")
        if e.response.status_code == 401:
            print("Check your LD_ACCESS_TOKEN - it may be invalid or lack permissions")
        elif e.response.status_code == 404:
            print(f"Project '{args.project}' not found - check the project key")
        sys.exit(1)
    except Exception as e:
        print(f"Unexpected error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
