#!/usr/bin/env python3
"""
Cleanup Script - Deletes the LaunchDarkly project for a fresh start
"""
import os
import sys
import requests
import argparse
from dotenv import load_dotenv

load_dotenv()


def delete_project(project_key: str, api_key: str = None):
    """Delete a LaunchDarkly project"""
    api_key = api_key or os.getenv("LD_API_KEY")

    if not api_key:
        print("❌ LD_API_KEY not found in environment")
        return False

    base_url = "https://app.launchdarkly.com"
    headers = {
        "Authorization": api_key,
        "Content-Type": "application/json"
    }

    print(f"🗑️  Deleting project: {project_key}")

    try:
        response = requests.delete(
            f"{base_url}/api/v2/projects/{project_key}",
            headers=headers
        )

        if response.status_code == 204:
            print(f"✅ Project '{project_key}' deleted successfully")
            return True
        elif response.status_code == 404:
            print(f"ℹ️  Project '{project_key}' not found (already deleted or doesn't exist)")
            return True
        else:
            print(f"❌ Error deleting project: {response.status_code} - {response.text}")
            return False

    except Exception as e:
        print(f"❌ Exception: {e}")
        return False


def main():
    parser = argparse.ArgumentParser(description="Delete LaunchDarkly project")
    parser.add_argument(
        "--project",
        default="ai-ci-cd-demo",
        help="Project key to delete (default: ai-ci-cd-demo)"
    )
    parser.add_argument(
        "--api-key",
        help="LaunchDarkly API key (or set LD_API_KEY env var)"
    )
    parser.add_argument(
        "--confirm",
        action="store_true",
        help="Skip confirmation prompt"
    )

    args = parser.parse_args()

    if not args.confirm:
        confirm = input(f"⚠️  Are you sure you want to delete project '{args.project}'? (yes/no): ")
        if confirm.lower() != "yes":
            print("Cancelled")
            return

    success = delete_project(args.project, args.api_key)
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
