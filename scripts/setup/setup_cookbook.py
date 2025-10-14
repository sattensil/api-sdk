#!/usr/bin/env python3
"""
Setup script to help configure and test the AI Configs cookbook
"""
import os
import sys
import json
import requests
import yaml


def check_api_token():
    """Check if API token is valid."""
    access_token = os.getenv("LD_ACCESS_TOKEN")
    if not access_token:
        print("❌ LD_ACCESS_TOKEN environment variable not set")
        print("Get your token from: LaunchDarkly UI → Account Settings → Access Tokens")
        print("Then set it with: export LD_ACCESS_TOKEN='your-token-here'")
        return False
    
    print("🔑 Checking API token...")
    headers = {"Authorization": access_token, "Content-Type": "application/json"}
    
    try:
        response = requests.get("https://app.launchdarkly.com/api/v2/projects", headers=headers)
        if response.status_code == 200:
            projects = response.json()
            print(f"✅ API token valid - found {len(projects.get('items', []))} projects")
            return True
        else:
            print(f"❌ API token invalid: {response.status_code} - {response.text}")
            return False
    except Exception as e:
        print(f"❌ Error checking API token: {e}")
        return False


def setup_project():
    """Set up the project, environment, and AI config."""
    access_token = os.getenv("LD_ACCESS_TOKEN")
    project_key = "ai-cookbook-demo"
    config_key = "support_assistant"
    env_key = "production"
    base_url = "https://app.launchdarkly.com"
    
    headers = {"Authorization": access_token, "Content-Type": "application/json"}
    headers_beta = {**headers, "LD-API-Version": "beta"}
    
    print(f"\n🏗️  Setting up project: {project_key}")
    
    # 1. Create project
    print("Creating project...")
    try:
        response = requests.post(f"{base_url}/api/v2/projects", headers=headers, json={
            "key": project_key,
            "name": "AI Cookbook Demo"
        })
        if response.status_code in [200, 201]:
            print(f"✅ Created project: {project_key}")
        elif response.status_code == 409:
            print(f"✅ Project {project_key} already exists")
        else:
            print(f"❌ Error creating project: {response.status_code} - {response.text}")
            return False
    except Exception as e:
        print(f"❌ Exception creating project: {e}")
        return False
    
    # 2. Create environment
    print("Creating production environment...")
    try:
        response = requests.post(f"{base_url}/api/v2/projects/{project_key}/environments", headers=headers, json={
            "key": env_key,
            "name": "Production",
            "color": "#00AA00",
            "defaultTtl": 0,
            "secureMode": False,
            "defaultTrackEvents": False,
            "requireComments": False,
            "confirmChanges": False
        })
        if response.status_code in [200, 201]:
            print(f"✅ Created environment: {env_key}")
        elif response.status_code == 409:
            print(f"✅ Environment {env_key} already exists")
        else:
            print(f"❌ Error creating environment: {response.status_code} - {response.text}")
            return False
    except Exception as e:
        print(f"❌ Exception creating environment: {e}")
        return False
    
    # 3. Create AI Config
    print("Creating AI Config...")
    try:
        response = requests.post(f"{base_url}/api/v2/projects/{project_key}/ai-configs", headers=headers_beta, json={
            "key": config_key,
            "name": "Support Assistant"
        })
        if response.status_code in [200, 201]:
            print(f"✅ Created AI Config: {config_key}")
        elif response.status_code == 409:
            print(f"✅ AI Config {config_key} already exists")
        else:
            print(f"❌ Error creating AI Config: {response.status_code} - {response.text}")
            return False
    except Exception as e:
        print(f"❌ Exception creating AI Config: {e}")
        return False
    
    # 4. Create AI model config
    print("Creating AI model config...")
    try:
        response = requests.post(f"{base_url}/api/v2/projects/{project_key}/ai-model-configs", headers=headers_beta, json={
            "key": "openai__gpt-4o-mini",
            "name": "OpenAI gpt-4o-mini",
            "provider": "openai",
            "model": "gpt-4o-mini"
        })
        if response.status_code in [200, 201]:
            print("✅ Created AI model config: openai__gpt-4o-mini")
        elif response.status_code == 409:
            print("✅ AI model config openai__gpt-4o-mini already exists")
        else:
            print(f"❌ Error creating AI model config: {response.status_code} - {response.text}")
            return False
    except Exception as e:
        print(f"❌ Exception creating AI model config: {e}")
        return False
    
    return True


def verify_setup():
    """Verify the setup is working."""
    access_token = os.getenv("LD_ACCESS_TOKEN")
    project_key = "ai-cookbook-demo"
    config_key = "support_assistant"
    env_key = "production"
    base_url = "https://app.launchdarkly.com"
    
    headers = {"Authorization": access_token, "Content-Type": "application/json"}
    headers_beta = {**headers, "LD-API-Version": "beta"}
    
    print(f"\n🔍 Verifying setup...")
    
    # Check environments
    try:
        response = requests.get(f"{base_url}/api/v2/projects/{project_key}/environments", headers=headers)
        if response.status_code == 200:
            envs = response.json()
            print(f"✅ Found {len(envs.get('items', []))} environments")
            for env in envs.get('items', []):
                if env['key'] == env_key:
                    sdk_key = env.get('apiKey', {}).get('key')
                    if sdk_key:
                        print(f"✅ SDK key for {env_key}: {sdk_key}")
                    else:
                        print(f"⚠️  No SDK key found for {env_key}")
        else:
            print(f"❌ Error checking environments: {response.status_code}")
    except Exception as e:
        print(f"❌ Exception checking environments: {e}")
    
    # Check AI Configs
    try:
        response = requests.get(f"{base_url}/api/v2/projects/{project_key}/ai-configs", headers=headers_beta)
        if response.status_code == 200:
            configs = response.json()
            print(f"✅ Found {len(configs.get('items', []))} AI Configs")
            for config in configs.get('items', []):
                if config['key'] == config_key:
                    print(f"✅ AI Config {config_key} exists")
                    break
            else:
                print(f"❌ AI Config {config_key} not found")
        else:
            print(f"❌ Error checking AI Configs: {response.status_code}")
    except Exception as e:
        print(f"❌ Exception checking AI Configs: {e}")


def create_sample_variation():
    """Create a sample variation to test."""
    access_token = os.getenv("LD_ACCESS_TOKEN")
    project_key = "ai-cookbook-demo"
    config_key = "support_assistant"
    base_url = "https://app.launchdarkly.com"
    
    headers_beta = {
        "Authorization": access_token,
        "Content-Type": "application/json",
        "LD-API-Version": "beta"
    }
    
    print(f"\n🧪 Creating sample variation...")
    
    # Load the config
    with open("ai/configs/support_assistant.yaml", "r") as f:
        config = yaml.safe_load(f)
    
    variation_key = f"{config_key}__test__sample"
    payload = {
        "key": variation_key,
        "name": variation_key,
        "value": {
            "modelConfigKey": config["modelConfigKey"],
            "parameters": config.get("parameters", {}),
            "messages": config.get("messages", []),
            "tools": config.get("tools", [])
        },
        "includeInSnippet": False,
        "archived": False,
        "published": True
    }
    
    try:
        response = requests.post(f"{base_url}/api/v2/projects/{project_key}/ai-configs/{config_key}/variations", 
                               headers=headers_beta, json=payload)
        if response.status_code in [200, 201]:
            print(f"✅ Created sample variation: {variation_key}")
            return True
        else:
            print(f"❌ Error creating variation: {response.status_code} - {response.text}")
            return False
    except Exception as e:
        print(f"❌ Exception creating variation: {e}")
        return False


def main():
    print("🚀 AI Configs Cookbook Setup")
    print("=" * 50)
    
    # Check API token
    if not check_api_token():
        return
    
    # Setup project
    if not setup_project():
        print("\n❌ Setup failed")
        return
    
    # Verify setup
    verify_setup()
    
    # Create sample variation
    if create_sample_variation():
        print("\n🎉 Setup complete! You can now run:")
        print("  uv run scripts/demo/interactive_demo.py")
        print("  uv run scripts/test/test_demo.py")
    else:
        print("\n⚠️  Setup mostly complete, but variation creation failed")


if __name__ == "__main__":
    main()

