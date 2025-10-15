#!/usr/bin/env python3
"""
Deploy AI Config from YAML Manifest
Reads manifest.yaml and deploys control and candidate variations to LaunchDarkly
"""
import os
import sys
import time
import yaml
import requests
import argparse
from pathlib import Path
from typing import Dict, Any, Optional
from dotenv import load_dotenv

# Load environment variables from .env
load_dotenv()


class AIConfigDeployer:
    def __init__(self, manifest_path: str, environment: str, api_key: Optional[str] = None):
        self.manifest_path = Path(manifest_path)
        self.environment = environment
        self.api_key = api_key or os.getenv("LD_API_KEY")
        self.base_url = "https://app.launchdarkly.com"

        if not self.api_key:
            raise ValueError("LD_API_KEY not found in environment")

        self.headers = {
            "Authorization": self.api_key,
            "Content-Type": "application/json",
        }
        self.headers_beta = {
            "Authorization": self.api_key,
            "LD-API-Version": "beta",
            "Content-Type": "application/json"
        }

        self.config: Dict[str, Any] = {}
        self.project_key: str = ""
        self.ai_config_key: str = ""
        self.candidate_variation_id: Optional[str] = None

    def deploy(self) -> bool:
        """Execute deployment"""
        print(f"🚀 Deploying AI Config from {self.manifest_path}")
        print(f"   Environment: {self.environment}")
        print()

        # Load and validate config
        if not self._load_manifest():
            return False

        # Deploy steps
        steps = [
            ("Create/Update Project", self._ensure_project),
            ("Create/Update Environment", self._ensure_environment),
            ("Create/Update AI Config", self._ensure_ai_config),
            ("Deploy Control Variation", self._deploy_control),
            ("Deploy Candidate Variation", self._deploy_candidate),
        ]

        for step_name, step_func in steps:
            print(f"\n--- {step_name} ---")
            if not step_func():
                print(f"❌ Failed: {step_name}")
                return False
            print(f"✅ {step_name} complete")

        print("\n" + "=" * 60)
        print("✅ Deployment Complete!")
        print("=" * 60)
        print(f"\nProject: {self.project_key}")
        print(f"AI Config: {self.ai_config_key}")
        print(f"Environment: {self.environment}")

        # Fetch and update SDK key in .env
        sdk_key = self._get_sdk_key()
        if sdk_key:
            env_var_name = f"LD_SDK_KEY_{self.environment.upper()}"
            self._update_env_file(env_var_name, sdk_key)
            print(f"\n✅ Added to .env file:")
            print(f"{env_var_name}={sdk_key}")

        print(f"\nView in LaunchDarkly:")
        print(f"https://app.launchdarkly.com/projects/{self.project_key}/ai-configs/{self.ai_config_key}")

        return True

    def _load_manifest(self) -> bool:
        """Load and parse manifest.yaml"""
        try:
            with open(self.manifest_path, 'r') as f:
                self.config = yaml.safe_load(f)

            self.project_key = self.config['project']['key']
            self.ai_config_key = self.config['ai_config']['key']

            print(f"✓ Loaded manifest: {self.manifest_path}")
            return True
        except Exception as e:
            print(f"❌ Error loading manifest: {e}")
            return False

    def _ensure_project(self) -> bool:
        """Create project if it doesn't exist"""
        try:
            # Check if project exists
            response = requests.get(
                f"{self.base_url}/api/v2/projects/{self.project_key}",
                headers=self.headers
            )

            if response.status_code == 200:
                print(f"Project '{self.project_key}' already exists")
                return True

            # Create project
            project_config = self.config['project']
            response = requests.post(
                f"{self.base_url}/api/v2/projects",
                headers=self.headers,
                json={
                    "key": project_config['key'],
                    "name": project_config['name']
                }
            )

            if response.status_code in [200, 201]:
                print(f"Created project: {self.project_key}")
                return True
            else:
                print(f"Error creating project: {response.status_code} - {response.text}")
                return False

        except Exception as e:
            print(f"Error ensuring project: {e}")
            return False

    def _ensure_environment(self) -> bool:
        """Create environment if it doesn't exist"""
        try:
            env_config = self.config['environments'][self.environment]
            env_key = env_config['key']

            # Check if environment exists
            response = requests.get(
                f"{self.base_url}/api/v2/projects/{self.project_key}/environments",
                headers=self.headers
            )

            if response.status_code == 200:
                envs = response.json().get('items', [])
                for env in envs:
                    if env['key'] == env_key:
                        print(f"Environment '{env_key}' already exists")
                        return True

            # Create environment
            response = requests.post(
                f"{self.base_url}/api/v2/projects/{self.project_key}/environments",
                headers=self.headers,
                json={
                    "key": env_key,
                    "name": env_config.get('name', env_key.title()),
                    "color": "00AA00",
                    "defaultTtl": 0
                }
            )

            if response.status_code in [200, 201]:
                print(f"Created environment: {env_key}")
                return True
            else:
                print(f"Error creating environment: {response.status_code} - {response.text}")
                return False

        except Exception as e:
            print(f"Error ensuring environment: {e}")
            return False

    def _ensure_ai_config(self) -> bool:
        """Create or update AI Config"""
        try:
            ai_config = self.config['ai_config']
            candidate = ai_config['candidate']

            # Check if AI Config exists
            response = requests.get(
                f"{self.base_url}/api/v2/projects/{self.project_key}/ai-configs/{self.ai_config_key}",
                headers=self.headers_beta
            )

            if response.status_code == 200:
                print(f"AI Config '{self.ai_config_key}' already exists")
                # TODO: Could update it here if needed
                return True

            # Create AI Config
            response = requests.post(
                f"{self.base_url}/api/v2/projects/{self.project_key}/ai-configs",
                headers=self.headers_beta,
                json={
                    "key": self.ai_config_key,
                    "name": ai_config['name'],
                    "mode": ai_config.get('mode', 'agent'),
                    "provider": {"name": candidate['provider']},
                    "modelName": candidate['model'],
                    "variation": {
                        "key": "enabled",
                        "name": "enabled",
                        "instructions": candidate['instructions'],
                        "tools": []
                    }
                }
            )

            if response.status_code in [200, 201]:
                print(f"Created AI Config: {self.ai_config_key}")
                time.sleep(0.5)
                return True
            else:
                print(f"Error creating AI Config: {response.status_code} - {response.text}")
                return False

        except Exception as e:
            print(f"Error ensuring AI Config: {e}")
            return False

    def _deploy_control(self) -> bool:
        """Deploy control variation"""
        try:
            control = self.config['ai_config']['control']
            return self._deploy_variation(control, "Control (Baseline)")
        except Exception as e:
            print(f"Error deploying control: {e}")
            return False

    def _deploy_candidate(self) -> bool:
        """Deploy candidate variation"""
        try:
            candidate = self.config['ai_config']['candidate']
            return self._deploy_variation(candidate, "Candidate (New)")
        except Exception as e:
            print(f"Error deploying candidate: {e}")
            return False


    def _get_sdk_key(self) -> Optional[str]:
        """Fetch SDK key for the current environment"""
        try:
            # Get all environments for the project
            response = requests.get(
                f"{self.base_url}/api/v2/projects/{self.project_key}/environments",
                headers=self.headers
            )

            if response.status_code == 200:
                environments = response.json().get('items', [])

                # Find the environment we're looking for
                for env in environments:
                    if env.get('key') == self.environment:
                        # SDK key is nested in apiKey.key
                        sdk_key = env.get('apiKey', {})
                        if isinstance(sdk_key, str):
                            return sdk_key
                        return sdk_key.get('key')

                print(f"Warning: Environment '{self.environment}' not found")
                return None
            else:
                print(f"Warning: Could not fetch SDK key: {response.status_code}")
                return None

        except Exception as e:
            print(f"Warning: Error fetching SDK key: {e}")
            return None

    def _update_env_file(self, var_name: str, value: str):
        """Update or add environment variable to .env file"""
        try:
            env_file = Path(".env")

            # Read existing content
            if env_file.exists():
                with open(env_file, 'r') as f:
                    lines = f.readlines()
            else:
                lines = []

            # Check if variable already exists
            var_prefix = f"{var_name}="
            updated = False

            for i, line in enumerate(lines):
                if line.startswith(var_prefix):
                    lines[i] = f"{var_name}={value}\n"
                    updated = True
                    break

            # If not found, add it
            if not updated:
                # Add after LD_API_KEY if it exists
                inserted = False
                for i, line in enumerate(lines):
                    if line.startswith("LD_API_KEY="):
                        lines.insert(i + 1, f"{var_name}={value}\n")
                        inserted = True
                        break

                if not inserted:
                    # Add at the end
                    if lines and not lines[-1].endswith('\n'):
                        lines.append('\n')
                    lines.append(f"{var_name}={value}\n")

            # Write back
            with open(env_file, 'w') as f:
                f.writelines(lines)

        except Exception as e:
            print(f"Warning: Could not update .env file: {e}")

    def _deploy_variation(self, variation_config: Dict[str, Any], description: str) -> bool:
        """Deploy a single variation"""
        try:
            variation_key = variation_config['key']
            model_config_key = f"{variation_config['provider']}.{variation_config['model']}"

            payload = {
                "key": variation_key,
                "name": variation_config['name'],
                "messages": [],  # Required empty array for agent mode
                "instructions": variation_config['instructions'],
                "tools": variation_config.get('tools', []),
                "modelConfigKey": model_config_key,
                "parameters": variation_config.get('parameters', {}),
                "includeInSnippet": False,
                "archived": False,
                "published": True
            }

            print(f"Deploying {description}")
            print(f"  Key: {variation_key}")
            print(f"  Provider: {variation_config['provider']}")
            print(f"  Model: {variation_config['model']}")

            response = requests.post(
                f"{self.base_url}/api/v2/projects/{self.project_key}/ai-configs/{self.ai_config_key}/variations",
                headers=self.headers_beta,
                json=payload
            )

            if response.status_code in [200, 201]:
                print(f"✓ Variation '{variation_key}' deployed")

                # Store the variation ID if this is the candidate
                if variation_key == 'candidate':
                    variation_data = response.json()
                    self.candidate_variation_id = variation_data.get('_id')
                    if self.candidate_variation_id:
                        print(f"  Captured variation ID: {self.candidate_variation_id}")

                time.sleep(0.5)
                return True
            elif response.status_code == 409:
                print(f"✓ Variation '{variation_key}' already exists")
                # Could update it here if needed
                return True
            else:
                print(f"Error deploying variation: {response.status_code} - {response.text}")
                return False

        except Exception as e:
            print(f"Error in _deploy_variation: {e}")
            return False


def main():
    parser = argparse.ArgumentParser(description="Deploy AI Config from YAML manifest")
    parser.add_argument(
        "--manifest",
        default="ai/configs/manifest.yaml",
        help="Path to manifest.yaml (default: ai/configs/manifest.yaml)"
    )
    parser.add_argument(
        "--env",
        choices=["test", "production"],
        required=True,
        help="Target environment"
    )
    parser.add_argument(
        "--api-key",
        help="LaunchDarkly API key (or set LD_API_KEY env var)"
    )

    args = parser.parse_args()

    deployer = AIConfigDeployer(args.manifest, args.env, args.api_key)
    success = deployer.deploy()

    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
