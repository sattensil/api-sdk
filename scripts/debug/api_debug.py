#!/usr/bin/env python3
"""
Debug script to check LaunchDarkly API responses
"""
import os
import sys
import json
import requests


def debug_api():
    access_token = os.getenv("LD_ACCESS_TOKEN")
    if not access_token:
        print("Error: LD_ACCESS_TOKEN not set")
        return
    
    project_key = "ai-cookbook-demo"
    config_key = "support_assistant"
    env_key = "production"
    base_url = "https://app.launchdarkly.com"
    
    headers = {
        "Authorization": access_token,
        "Content-Type": "application/json",
    }
    
    print("=== Debugging LaunchDarkly API ===")
    
    # 1. Check if project exists
    print("\n1. Checking projects...")
    try:
        response = requests.get(f"{base_url}/api/v2/projects", headers=headers)
        print(f"Status: {response.status_code}")
        if response.status_code == 200:
            projects = response.json()
            print(f"Found {len(projects.get('items', []))} projects")
            for p in projects.get('items', []):
                if p['key'] == project_key:
                    print(f"✓ Project {project_key} exists")
                    break
            else:
                print(f"✗ Project {project_key} not found")
        else:
            print(f"Error: {response.text}")
    except Exception as e:
        print(f"Exception: {e}")
    
    # 2. Check environments
    print(f"\n2. Checking environments for project {project_key}...")
    try:
        response = requests.get(f"{base_url}/api/v2/projects/{project_key}/environments", headers=headers)
        print(f"Status: {response.status_code}")
        if response.status_code == 200:
            envs = response.json()
            print(f"Response: {json.dumps(envs, indent=2)}")
        else:
            print(f"Error: {response.text}")
    except Exception as e:
        print(f"Exception: {e}")
    
    # 3. Check AI Configs
    print(f"\n3. Checking AI Configs for project {project_key}...")
    try:
        headers_beta = {**headers, "LD-API-Version": "beta"}
        response = requests.get(f"{base_url}/api/v2/projects/{project_key}/ai-configs", headers=headers_beta)
        print(f"Status: {response.status_code}")
        if response.status_code == 200:
            configs = response.json()
            print(f"Response: {json.dumps(configs, indent=2)}")
        else:
            print(f"Error: {response.text}")
    except Exception as e:
        print(f"Exception: {e}")
    
    # 4. Try to create AI Config
    print(f"\n4. Trying to create AI Config {config_key}...")
    try:
        headers_beta = {**headers, "LD-API-Version": "beta"}
        payload = {
            "key": config_key,
            "name": "Support Assistant"
        }
        response = requests.post(f"{base_url}/api/v2/projects/{project_key}/ai-configs", 
                               headers=headers_beta, json=payload)
        print(f"Status: {response.status_code}")
        if response.status_code in [200, 201]:
            result = response.json()
            print(f"✓ Created AI Config: {json.dumps(result, indent=2)}")
        else:
            print(f"Error: {response.text}")
    except Exception as e:
        print(f"Exception: {e}")
    
    # 5. Check AI model configs
    print(f"\n5. Checking AI model configs...")
    try:
        headers_beta = {**headers, "LD-API-Version": "beta"}
        response = requests.get(f"{base_url}/api/v2/projects/{project_key}/ai-model-configs", headers=headers_beta)
        print(f"Status: {response.status_code}")
        if response.status_code == 200:
            models = response.json()
            print(f"Response: {json.dumps(models, indent=2)}")
        else:
            print(f"Error: {response.text}")
    except Exception as e:
        print(f"Exception: {e}")


if __name__ == "__main__":
    debug_api()
