#!/usr/bin/env python3
"""
Test version of the AI Configs Cookbook Demo - runs automatically with env vars
"""
import os
import sys
import time
from typing import Dict, Any, Optional
import json
import subprocess

import requests
import yaml


class AICookbookTest:
    def __init__(self):
        self.access_token: Optional[str] = os.getenv("LD_ACCESS_TOKEN")
        self.project_key: str = "ai-cookbook-test"
        self.config_key: str = "support_assistant"
        self.env_key: str = "production"
        self.base_url: str = "https://app.launchdarkly.com"
        
        if not self.access_token:
            print("Error: LD_ACCESS_TOKEN environment variable not set")
            print("Set it with: export LD_ACCESS_TOKEN='your-token-here'")
            sys.exit(1)
        
    def make_request(self, method: str, path: str, data: Optional[Dict] = None, beta: bool = False) -> requests.Response:
        """Make authenticated request to LaunchDarkly API."""
        url = f"{self.base_url}{path}"
        headers = {
            "Authorization": self.access_token,
            "Content-Type": "application/json",
        }
        if beta:
            headers["LD-API-Version"] = "beta"
        
        if method.upper() == "GET":
            response = requests.get(url, headers=headers)
        elif method.upper() == "POST":
            response = requests.post(url, headers=headers, json=data)
        elif method.upper() == "PATCH":
            response = requests.patch(url, headers=headers, json=data)
        else:
            raise ValueError(f"Unsupported method: {method}")
        
        try:
            response.raise_for_status()
        except requests.HTTPError as e:
            print(f"API Error: {e}")
            if e.response.status_code == 401:
                print("Invalid access token. Please check your API key.")
            elif e.response.status_code == 404:
                print("Resource not found. Check your project/config keys.")
            elif e.response.status_code == 400:
                print(f"Bad Request: {e.response.text}")
            raise
        
        return response
    
    def step1_test_api_token(self):
        """Step 1: Test API token by making a simple request."""
        print("\n=== Step 1: Testing API Token ===")
        
        try:
            # Test with a simple API call
            response = self.make_request("GET", "/api/v2/projects")
            projects = response.json()
            print(f"✓ API token valid - found {len(projects.get('items', []))} projects")
            return True
        except Exception as e:
            print(f"✗ API token test failed: {e}")
            return False
    
    def step2_bootstrap_project(self):
        """Step 2: Bootstrap project, environment, and AI config."""
        print("\n=== Step 2: Bootstrap LaunchDarkly Resources ===")
        
        try:
            # Create project
            print("Creating project...")
            self.make_request("POST", "/api/v2/projects", {
                "key": self.project_key,
                "name": "AI Cookbook Test"
            })
            print(f"✓ Created project: {self.project_key}")
            
            # Create environment
            print("Creating production environment...")
            self.make_request("POST", f"/api/v2/projects/{self.project_key}/environments", {
                "key": self.env_key,
                "name": "Production",
                "color": "#00AA00",
                "defaultTtl": 0,
                "secureMode": False,
                "defaultTrackEvents": False,
                "requireComments": False,
                "confirmChanges": False
            })
            print(f"✓ Created environment: {self.env_key}")
            
            # Create AI Config
            print("Creating AI Config...")
            self.make_request("POST", f"/api/v2/projects/{self.project_key}/ai-configs", {
                "key": self.config_key,
                "name": "Support Assistant"
            }, beta=True)
            print(f"✓ Created AI Config: {self.config_key}")
            
            # Create AI model config
            print("Creating AI model config...")
            self.make_request("POST", f"/api/v2/projects/{self.project_key}/ai-model-configs", {
                "key": "openai__gpt-4o-mini",
                "name": "OpenAI gpt-4o-mini",
                "provider": "openai",
                "model": "gpt-4o-mini"
            }, beta=True)
            print("✓ Created AI model config: openai__gpt-4o-mini")
            
            return True
            
        except Exception as e:
            print(f"Error during bootstrap: {e}")
            return False
    
    def step3_get_sdk_keys(self):
        """Step 3: Fetch SDK keys."""
        print("\n=== Step 3: Get SDK Keys ===")
        
        try:
            response = self.make_request("GET", f"/api/v2/projects/{self.project_key}/environments")
            environments = response.json()
            
            print("SDK Keys:")
            for env in environments.get("items", []):
                env_key = env["key"]
                sdk_key = env.get("apiKey", {}).get("key")
                if sdk_key:
                    print(f"  {env_key}: {sdk_key}")
                    if env_key == self.env_key:
                        self.sdk_key = sdk_key
                else:
                    print(f"  {env_key}: No SDK key found")
            
            return True
            
        except Exception as e:
            print(f"Error fetching SDK keys: {e}")
            self.sdk_key = None
            return False
    
    def step4_publish_variations(self):
        """Step 4: Publish main and control variations."""
        print("\n=== Step 4: Publish AI Config Variations ===")
        
        # Load main config
        with open("ai/configs/support_assistant.yaml", "r") as f:
            main_config = yaml.safe_load(f)
        
        # Create main variation
        variation_key = f"{self.config_key}__gpt-4o-mini__{int(time.time())}"
        main_payload = {
            "key": variation_key,
            "name": variation_key,
            "value": {
                "modelConfigKey": main_config["modelConfigKey"],
                "parameters": main_config.get("parameters", {}),
                "messages": main_config.get("messages", []),
                "tools": main_config.get("tools", [])
            },
            "includeInSnippet": False,
            "archived": False,
            "published": True
        }
        
        print(f"Publishing main variation: {variation_key}")
        try:
            # Try to create first
            self.make_request("POST", f"/api/v2/projects/{self.project_key}/ai-configs/{self.config_key}/variations", 
                            main_payload, beta=True)
            print("✓ Main variation published")
            self.main_variation_key = variation_key
        except Exception as e:
            print(f"Error publishing main variation: {e}")
            # Try to update if create failed
            try:
                self.make_request("PATCH", f"/api/v2/projects/{self.project_key}/ai-configs/{self.config_key}/variations/{variation_key}", 
                                main_payload, beta=True)
                print("✓ Main variation updated")
                self.main_variation_key = variation_key
            except Exception as e2:
                print(f"Error updating main variation: {e2}")
                return False
        
        # Create control variation
        control_key = f"{self.config_key}__control"
        control_payload = {
            "key": control_key,
            "name": control_key,
            "value": {
                "modelConfigKey": main_config["modelConfigKey"],
                "parameters": {**main_config.get("parameters", {}), "temperature": 0.1},
                "messages": [
                    {"role": "system", "content": "You are a conservative, helpful support assistant. Always provide safe, standard responses."},
                    {"role": "user", "content": "{{ input }}"}
                ],
                "tools": []
            },
            "includeInSnippet": False,
            "archived": False,
            "published": True
        }
        
        print(f"Publishing control variation: {control_key}")
        try:
            # Try to create first
            self.make_request("POST", f"/api/v2/projects/{self.project_key}/ai-configs/{self.config_key}/variations", 
                            control_payload, beta=True)
            print("✓ Control variation published")
            self.control_variation_key = control_key
        except Exception as e:
            print(f"Error publishing control variation: {e}")
            # Try to update if create failed
            try:
                self.make_request("PATCH", f"/api/v2/projects/{self.project_key}/ai-configs/{self.config_key}/variations/{control_key}", 
                                control_payload, beta=True)
                print("✓ Control variation updated")
                self.control_variation_key = control_key
            except Exception as e2:
                print(f"Error updating control variation: {e2}")
                return False
        
        return True
    
    def step5_start_rollout(self):
        """Step 5: Start progressive rollout."""
        print("\n=== Step 5: Start Progressive Rollout ===")
        
        if not hasattr(self, 'main_variation_key') or not hasattr(self, 'control_variation_key'):
            print("Error: Variations not published. Skipping rollout.")
            return False
        
        rollout_percentages = [5, 25, 50, 100]
        
        for percent in rollout_percentages:
            print(f"\nRolling out {percent}% to candidate...")
            
            # Calculate weights (LaunchDarkly uses 0-100000 scale)
            candidate_weight = int(percent * 1000)
            control_weight = 100000 - candidate_weight
            
            rollout_payload = {
                "updateFallthrough": {
                    "rollout": {
                        "rolloutContextKind": "user",
                        "bucketBy": "key",
                        "variations": [
                            {"variation": self.main_variation_key, "weight": candidate_weight},
                            {"variation": self.control_variation_key, "weight": control_weight}
                        ]
                    }
                }
            }
            
            try:
                self.make_request("PATCH", 
                                f"/api/v2/projects/{self.project_key}/environments/{self.env_key}/ai-configs/{self.config_key}/targeting",
                                rollout_payload, beta=True)
                print(f"✓ Rolled out {percent}% to candidate")
                
                if percent < 100:
                    print(f"Waiting 5 seconds before next step...")
                    time.sleep(5)
                    
            except Exception as e:
                print(f"Error during rollout: {e}")
                return False
        
        print("✓ Rollout complete!")
        return True
    
    def step6_send_metrics(self):
        """Step 6: Send sample metrics."""
        print("\n=== Step 6: Send Sample Metrics ===")
        
        if not hasattr(self, 'sdk_key') or not self.sdk_key:
            print("No SDK key available. Skipping metrics.")
            return True
        
        try:
            events_url = f"https://events.launchdarkly.com/api/v2/metric/{self.env_key}"
            headers = {
                "Authorization": self.sdk_key,
                "Content-Type": "application/json"
            }
            
            # Send sample latency metric
            metric_event = {
                "kind": "metric",
                "creationDate": int(time.time() * 1000),
                "metricKey": "support_assistant_latency_ms",
                "value": 350.0,
                "contextKeys": {"user": "demo-user-123"}
            }
            
            response = requests.post(events_url, headers=headers, json=[metric_event])
            response.raise_for_status()
            print("✓ Sample metric sent")
            return True
            
        except Exception as e:
            print(f"Error sending metrics: {e}")
            return False
    
    def step7_rollback(self):
        """Step 7: Rollback to control."""
        print("\n=== Step 7: Rollback to Control ===")
        
        if not hasattr(self, 'main_variation_key') or not hasattr(self, 'control_variation_key'):
            print("Error: Variation keys not available. Cannot rollback.")
            return False
        
        rollback_payload = {
            "updateFallthrough": {
                "rollout": {
                    "rolloutContextKind": "user",
                    "bucketBy": "key",
                    "variations": [
                        {"variation": self.main_variation_key, "weight": 0},
                        {"variation": self.control_variation_key, "weight": 100000}
                    ]
                }
            }
        }
        
        try:
            self.make_request("PATCH", 
                            f"/api/v2/projects/{self.project_key}/environments/{self.env_key}/ai-configs/{self.config_key}/targeting",
                            rollback_payload, beta=True)
            print("✓ Rolled back to 100% control")
            return True
            
        except Exception as e:
            print(f"Error during rollback: {e}")
            return False
    
    def run_test(self):
        """Run the complete test workflow."""
        print("🧪 AI Configs Cookbook Test")
        print("=" * 50)
        
        steps = [
            ("API Token Test", self.step1_test_api_token),
            ("Bootstrap Resources", self.step2_bootstrap_project),
            ("Get SDK Keys", self.step3_get_sdk_keys),
            ("Publish Variations", self.step4_publish_variations),
            ("Start Rollout", self.step5_start_rollout),
            ("Send Metrics", self.step6_send_metrics),
            ("Rollback", self.step7_rollback),
        ]
        
        results = {}
        
        for step_name, step_func in steps:
            try:
                result = step_func()
                results[step_name] = result
                if not result:
                    print(f"❌ {step_name} failed")
                else:
                    print(f"✅ {step_name} passed")
            except Exception as e:
                print(f"❌ {step_name} failed with exception: {e}")
                results[step_name] = False
        
        print("\n" + "=" * 50)
        print("Test Results:")
        for step_name, result in results.items():
            status = "✅ PASS" if result else "❌ FAIL"
            print(f"  {step_name}: {status}")
        
        passed = sum(results.values())
        total = len(results)
        print(f"\nOverall: {passed}/{total} steps passed")
        
        if passed == total:
            print("🎉 All tests passed!")
        else:
            print("⚠️  Some tests failed - check the output above")
        
        return passed == total


def main():
    test = AICookbookTest()
    success = test.run_test()
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
