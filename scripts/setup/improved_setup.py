#!/usr/bin/env python3
"""
Improved AI Configs Cookbook Setup Script
Based on working patterns from agents-demo/bootstrap
"""
import os
import sys
import json
import requests
import yaml
import time


class ImprovedAICookbookSetup:
    def __init__(self, api_key, base_url="https://app.launchdarkly.com"):
        self.api_key = api_key
        self.base_url = base_url
        self.headers = {
            "Authorization": api_key,
            "Content-Type": "application/json",
        }
        self.headers_beta = {
            "Authorization": api_key,
            "LD-API-Version": "beta",
            "Content-Type": "application/json"
        }
    
    def check_api_token(self):
        """Check if API token is valid."""
        print("🔑 Checking API token...")
        
        try:
            response = requests.get(f"{self.base_url}/api/v2/projects", headers=self.headers)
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
    
    def create_project(self, project_key):
        """Create project."""
        print(f"🏗️  Creating project: {project_key}")
        
        try:
            response = requests.post(f"{self.base_url}/api/v2/projects", headers=self.headers, json={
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
        
        return True
    
    def create_environment(self, project_key, env_key):
        """Create environment with all required fields."""
        print(f"🌍 Creating environment: {env_key}")
        
        try:
            response = requests.post(f"{self.base_url}/api/v2/projects/{project_key}/environments", 
                                   headers=self.headers, json={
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
        
        return True
    
    def create_ai_config(self, project_key, config_key):
        """Create AI Config."""
        print(f"🤖 Creating AI Config: {config_key}")
        
        try:
            response = requests.post(f"{self.base_url}/api/v2/projects/{project_key}/ai-configs", 
                                   headers=self.headers_beta, json={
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
        
        return True
    
    def create_ai_model_config(self, project_key):
        """Create AI model config with proper LaunchDarkly model config keys."""
        print("🔧 Creating AI model config...")
        
        # Use the correct LaunchDarkly model config key format
        model_config = {
            "key": "OpenAI.gpt-4o-mini-2024-07-18",
            "name": "OpenAI gpt-4o-mini",
            "provider": "openai",
            "model": "gpt-4o-mini"
        }
        
        try:
            response = requests.post(f"{self.base_url}/api/v2/projects/{project_key}/ai-model-configs", 
                                   headers=self.headers_beta, json=model_config)
            if response.status_code in [200, 201]:
                print(f"✅ Created AI model config: {model_config['key']}")
            elif response.status_code == 409:
                print(f"✅ AI model config {model_config['key']} already exists")
            else:
                print(f"❌ Error creating AI model config: {response.status_code} - {response.text}")
                return False
        except Exception as e:
            print(f"❌ Exception creating AI model config: {e}")
            return False
        
        return True
    
    def create_variation(self, project_key, config_key, variation_data):
        """Create AI Config variation using agent mode (instructions + tools)."""
        variation_key = variation_data["key"]
        print(f"🧩 Creating variation: {variation_key}")
        
        url = f"{self.base_url}/api/v2/projects/{project_key}/ai-configs/{config_key}/variations"
        
        # Use agent mode structure (instructions + tools) instead of messages
        payload = {
            "key": variation_key,
            "name": variation_key,
            "instructions": variation_data["instructions"],
            "tools": variation_data.get("tools", []),
            "modelConfigKey": variation_data["modelConfigKey"],
            "parameters": variation_data.get("parameters", {}),
            "includeInSnippet": False,
            "archived": False,
            "published": True
        }
        
        print(f"DEBUG: Sending payload: {json.dumps(payload, indent=2)}")
        
        try:
            response = requests.post(url, headers=self.headers_beta, json=payload)
            if response.status_code in [200, 201]:
                print(f"✅ Created variation: {variation_key}")
                time.sleep(0.5)
                return True
            elif response.status_code == 409:
                print(f"✅ Variation {variation_key} already exists")
                return True
            else:
                print(f"❌ Error creating variation: {response.status_code} - {response.text}")
                return False
        except Exception as e:
            print(f"❌ Exception creating variation: {e}")
            return False
    
    def update_targeting(self, project_key, config_key, env_key, variation_key, control_key):
        """Update targeting using semantic patch."""
        print(f"🎯 Setting up targeting...")
        
        url = f"{self.base_url}/api/v2/projects/{project_key}/environments/{env_key}/ai-configs/{config_key}/targeting"
        
        # Use semantic patch format
        payload = {
            "updateFallthrough": {
                "rollout": {
                    "rolloutContextKind": "user",
                    "bucketBy": "key",
                    "variations": [
                        {"variation": variation_key, "weight": 0},
                        {"variation": control_key, "weight": 100000}
                    ]
                }
            }
        }
        
        # Use semantic patch headers
        patch_headers = self.headers_beta.copy()
        patch_headers["Content-Type"] = "application/json; domain-model=launchdarkly.semanticpatch"
        
        try:
            response = requests.patch(url, headers=patch_headers, json=payload)
            if response.status_code == 200:
                print("✅ Targeting updated (100% control)")
                return True
            else:
                print(f"❌ Error updating targeting: {response.status_code} - {response.text}")
                return False
        except Exception as e:
            print(f"❌ Exception updating targeting: {e}")
            return False
    
    def verify_setup(self, project_key, config_key, env_key):
        """Verify the setup is working."""
        print(f"\n🔍 Verifying setup...")
        
        # Check environments
        try:
            response = requests.get(f"{self.base_url}/api/v2/projects/{project_key}/environments", headers=self.headers)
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
            response = requests.get(f"{self.base_url}/api/v2/projects/{project_key}/ai-configs", headers=self.headers_beta)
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
    
    def run_setup(self):
        """Run the complete setup."""
        project_key = "ai-cookbook-demo"
        config_key = "support_assistant"
        env_key = "production"
        
        print("🚀 AI Configs Cookbook Setup (Improved)")
        print("=" * 50)
        
        # Check API token
        if not self.check_api_token():
            return False
        
        # Setup steps
        steps = [
            ("Create Project", lambda: self.create_project(project_key)),
            ("Create Environment", lambda: self.create_environment(project_key, env_key)),
            ("Create AI Config", lambda: self.create_ai_config(project_key, config_key)),
            ("Create AI Model Config", lambda: self.create_ai_model_config(project_key)),
        ]
        
        for step_name, step_func in steps:
            if not step_func():
                print(f"\n❌ Setup failed at: {step_name}")
                return False
        
        # Create variations
        print(f"\n🧩 Creating variations...")
        
        # Load config
        with open("ai/configs/support_assistant.yaml", "r") as f:
            config = yaml.safe_load(f)
        
        # Create main variation
        variation_key = f"{config_key}__gpt-4o-mini__{int(time.time())}"
        variation_data = {
            "key": variation_key,
            "instructions": "You are a helpful, concise support assistant. Prefer short answers with actionable steps.",
            "tools": [],
            "modelConfigKey": "OpenAI.gpt-4o-mini-2024-07-18",
            "parameters": config.get("parameters", {})
        }
        
        if not self.create_variation(project_key, config_key, variation_data):
            print("❌ Failed to create main variation")
            return False
        
        # Create control variation
        control_key = f"{config_key}__control"
        control_data = {
            "key": control_key,
            "instructions": "You are a conservative, helpful support assistant. Always provide safe, standard responses.",
            "tools": [],
            "modelConfigKey": "OpenAI.gpt-4o-mini-2024-07-18",
            "parameters": {**config.get("parameters", {}), "temperature": 0.1}
        }
        
        if not self.create_variation(project_key, config_key, control_data):
            print("❌ Failed to create control variation")
            return False
        
        # Set up targeting
        if not self.update_targeting(project_key, config_key, env_key, variation_key, control_key):
            print("❌ Failed to set up targeting")
            return False
        
        # Verify setup
        self.verify_setup(project_key, config_key, env_key)
        
        print(f"\n🎉 Setup complete!")
        print(f"✅ Project: {project_key}")
        print(f"✅ AI Config: {config_key}")
        print(f"✅ Main variation: {variation_key}")
        print(f"✅ Control variation: {control_key}")
        
        return True


def main():
    api_key = os.getenv("LD_ACCESS_TOKEN")
    if not api_key:
        print("❌ LD_ACCESS_TOKEN environment variable not set")
        print("Get your token from: LaunchDarkly UI → Account Settings → Access Tokens")
        print("Then set it with: export LD_ACCESS_TOKEN='your-token-here'")
        return
    
    setup = ImprovedAICookbookSetup(api_key)
    success = setup.run_setup()
    
    if success:
        print("\n🚀 You can now run:")
        print("  uv run scripts/demo/interactive_demo.py")
        print("  uv run scripts/test/test_demo.py")
    else:
        print("\n❌ Setup failed - check the errors above")


if __name__ == "__main__":
    main()

