#!/usr/bin/env python3
"""
Bootstrap AI Configs from manifest.yaml
Based on agents-demo/bootstrap patterns
"""
import os
import sys
import time
import yaml
import requests


class ManifestBootstrap:
    def __init__(self, api_key, manifest_path="ai/manifest.yaml"):
        self.api_key = api_key
        self.base_url = "https://app.launchdarkly.com"
        self.headers = {
            "Authorization": api_key,
            "Content-Type": "application/json",
        }
        self.headers_beta = {
            "Authorization": api_key,
            "LD-API-Version": "beta",
            "Content-Type": "application/json"
        }
        
        # Load manifest
        with open(manifest_path, 'r') as f:
            self.manifest = yaml.safe_load(f)
        
        self.project_key = self.manifest['project']['key']
        print(f"📦 Project: {self.project_key}")
    
    def create_project(self):
        """Create project from manifest."""
        project_data = self.manifest['project']
        
        print(f"\n🏗️  Creating project: {project_data['key']}")
        response = requests.post(f"{self.base_url}/api/v2/projects",
                               headers=self.headers,
                               json={
                                   "key": project_data['key'],
                                   "name": project_data['name']
                               })
        
        if response.status_code in [200, 201]:
            print(f"✓ Created project: {project_data['key']}")
        elif response.status_code == 409:
            print(f"✓ Project {project_data['key']} already exists")
        else:
            print(f"✗ Failed: {response.status_code} - {response.text}")
            return False
        
        time.sleep(0.5)
        return True
    
    def create_environments(self):
        """Create environments from manifest."""
        print(f"\n🌍 Creating environments...")
        
        for env_data in self.manifest['project']['environment']:
            response = requests.post(f"{self.base_url}/api/v2/projects/{self.project_key}/environments",
                                   headers=self.headers,
                                   json={
                                       "key": env_data['key'],
                                       "name": env_data['name'],
                                       "color": env_data['color'],
                                       "defaultTtl": 0
                                   })
            
            if response.status_code in [200, 201]:
                print(f"✓ Created environment: {env_data['key']}")
            elif response.status_code == 409:
                print(f"✓ Environment {env_data['key']} already exists")
            else:
                print(f"✗ Failed: {response.status_code} - {response.text}")
            
            time.sleep(0.5)
        
        return True
    
    def get_model_config_key(self, model_id):
        """Get LaunchDarkly model config key from model ID."""
        model_map = self.manifest.get('modelConfigKeys', {})
        return model_map.get(model_id, model_id)
    
    def create_ai_configs(self):
        """Create AI configs with initial variation from manifest."""
        print(f"\n🤖 Creating AI Configs...")
        
        for config_data in self.manifest['project']['ai_config']:
            print(f"\nAI Config: {config_data['key']}")
            
            # Get the disabled variation (first one)
            disabled_var = config_data['variations'][0]
            
            # Create AI Config with initial variation
            response = requests.post(f"{self.base_url}/api/v2/projects/{self.project_key}/ai-configs",
                                   headers=self.headers_beta,
                                   json={
                                       "key": config_data['key'],
                                       "name": config_data['name'],
                                       "provider": {"name": config_data['provider'].title()},
                                       "modelName": config_data['modelId'],
                                       "variation": {
                                           "key": disabled_var['key'],
                                           "name": disabled_var['name']
                                       }
                                   })
            
            if response.status_code in [200, 201]:
                print(f"✓ Created AI Config: {config_data['key']}")
            elif response.status_code == 409:
                print(f"✓ AI Config {config_data['key']} already exists")
            else:
                print(f"✗ Failed: {response.status_code} - {response.text}")
                continue
            
            time.sleep(0.5)
            
            # Create additional variations
            for variation in config_data['variations'][1:]:  # Skip disabled
                self.create_variation(config_data['key'], config_data['modelId'], variation)
        
        return True
    
    def create_variation(self, config_key, model_id, variation_data):
        """Create a variation for an AI Config."""
        model_config_key = self.get_model_config_key(model_id)
        
        print(f"  Creating variation: {variation_data['key']}")
        
        payload = {
            "key": variation_data['key'],
            "name": variation_data['name'],
            "messages": [],  # Required empty array for agent mode
            "instructions": variation_data['instructions'],
            "tools": [{"key": tool, "version": 1} for tool in variation_data.get('tools', [])],
            "modelConfigKey": model_config_key,
            "parameters": variation_data.get('parameters', {}),
            "includeInSnippet": False,
            "archived": False,
            "published": True
        }
        
        response = requests.post(f"{self.base_url}/api/v2/projects/{self.project_key}/ai-configs/{config_key}/variations",
                               headers=self.headers_beta,
                               json=payload)
        
        if response.status_code in [200, 201]:
            print(f"  ✓ Created variation: {variation_data['key']}")
        elif response.status_code == 409:
            print(f"  ✓ Variation {variation_data['key']} already exists")
        else:
            print(f"  ✗ Failed: {response.status_code} - {response.text}")
        
        time.sleep(0.5)
    
    def run_bootstrap(self):
        """Run the complete bootstrap process."""
        print("🚀 AI Configs Cookbook Bootstrap")
        print("=" * 50)
        
        steps = [
            ("Create Project", self.create_project),
            ("Create Environments", self.create_environments),
            ("Create AI Configs & Variations", self.create_ai_configs),
        ]
        
        for step_name, step_func in steps:
            try:
                if not step_func():
                    print(f"\n❌ Failed at: {step_name}")
                    return False
            except Exception as e:
                print(f"\n❌ Exception in {step_name}: {e}")
                return False
        
        print("\n" + "=" * 50)
        print("✨ Bootstrap complete!")
        print("\nNext steps:")
        print("  1. Check LaunchDarkly dashboard")
        print("  2. Run targeting updates with update_targeting.py")
        print("  3. Test progressive rollouts")
        
        return True


def main():
    api_key = os.getenv("LD_ACCESS_TOKEN")
    if not api_key:
        print("❌ LD_ACCESS_TOKEN environment variable not set")
        print("Get your token from: LaunchDarkly UI → Account Settings → Access Tokens")
        return
    
    bootstrap = ManifestBootstrap(api_key)
    success = bootstrap.run_bootstrap()
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()


