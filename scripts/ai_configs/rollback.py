#!/usr/bin/env python3
"""
Emergency Rollback Script
Immediately rolls back AI config to 100% control (0% candidate)
"""
import os
import sys
import yaml
import requests
import argparse
from pathlib import Path
from typing import Dict, Any, Optional
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()


class EmergencyRollback:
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

    def execute_rollback(self, reason: str = "Manual rollback") -> bool:
        """
        Execute emergency rollback to 100% control

        Args:
            reason: Reason for rollback (for logging/notifications)

        Returns:
            True if successful, False otherwise
        """
        print("=" * 60)
        print("🚨 EMERGENCY ROLLBACK")
        print("=" * 60)

        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        print(f"\nTimestamp: {timestamp}")
        print(f"Environment: {self.environment}")
        print(f"Reason: {reason}")
        print()

        # Load configuration
        if not self._load_manifest():
            return False

        print(f"Project: {self.project_key}")
        print(f"AI Config: {self.ai_config_key}")
        print()

        # Get variation IDs
        variation_map = self._get_targeting_variation_map()
        if not variation_map:
            print("❌ Failed to get variation mapping")
            return False

        control_id = variation_map.get('control')
        candidate_id = variation_map.get('candidate')

        if not control_id or not candidate_id:
            print(f"❌ Missing variation IDs: control={control_id}, candidate={candidate_id}")
            return False

        print(f"Control ID: {control_id}")
        print(f"Candidate ID: {candidate_id}")
        print()

        # Execute rollback: 100% control, 0% candidate
        print("Executing rollback to 100% control...")

        if self._update_targeting(control_id, candidate_id, 0):
            print("\n" + "=" * 60)
            print("✅ ROLLBACK SUCCESSFUL")
            print("=" * 60)
            print("AI config now serving 100% control variation")
            print()

            # Send notifications
            self._send_notification(reason, timestamp)

            # Log rollback
            self._log_rollback(reason, timestamp)

            return True
        else:
            print("\n" + "=" * 60)
            print("❌ ROLLBACK FAILED")
            print("=" * 60)
            print("Manual intervention required!")
            print()

            # Send emergency notification
            self._send_emergency_notification(reason)

            return False

    def _load_manifest(self) -> bool:
        """Load and parse manifest.yaml"""
        try:
            with open(self.manifest_path, 'r') as f:
                self.config = yaml.safe_load(f)

            self.project_key = self.config['project']['key']
            self.ai_config_key = self.config['ai_config']['key']

            return True
        except Exception as e:
            print(f"❌ Error loading manifest: {e}")
            return False

    def _get_targeting_variation_map(self) -> Dict[str, str]:
        """Get mapping of variation keys to targeting variation IDs"""
        try:
            response = requests.get(
                f"{self.base_url}/api/v2/projects/{self.project_key}/ai-configs/{self.ai_config_key}",
                headers=self.headers_beta
            )

            if response.status_code != 200:
                print(f"Error getting AI config: {response.status_code} - {response.text}")
                return {}

            ai_config = response.json()
            variation_map = {}

            for variation in ai_config.get('variations', []):
                key = variation.get('key')
                targeting_id = variation.get('_id')
                if key and targeting_id:
                    variation_map[key] = targeting_id

            return variation_map

        except Exception as e:
            print(f"Error getting variation map: {e}")
            return {}

    def _update_targeting(self, control_id: str, candidate_id: str, candidate_percentage: int) -> bool:
        """Update targeting to specified rollout percentage"""
        try:
            control_weight = 100 - candidate_percentage

            payload = {
                "environmentKey": self.environment,
                "instructions": [
                    {
                        "kind": "updateFallthroughVariationOrRollout",
                        "rollout": {
                            "variations": [
                                {"variationId": control_id, "weight": control_weight * 1000},
                                {"variationId": candidate_id, "weight": candidate_percentage * 1000}
                            ]
                        }
                    }
                ]
            }

            response = requests.patch(
                f"{self.base_url}/api/v2/projects/{self.project_key}/ai-configs/{self.ai_config_key}/targeting",
                headers=self.headers_beta,
                json=payload
            )

            if response.status_code in [200, 201]:
                return True
            else:
                print(f"Error updating targeting: {response.status_code} - {response.text}")
                return False

        except Exception as e:
            print(f"Error in _update_targeting: {e}")
            return False

    def _send_notification(self, reason: str, timestamp: str):
        """Send rollback notification"""
        try:
            slack_webhook = os.getenv("SLACK_WEBHOOK_URL")
            if slack_webhook:
                message = f"""🚨 EMERGENCY ROLLBACK EXECUTED

Environment: {self.environment}
Project: {self.project_key}
AI Config: {self.ai_config_key}
Timestamp: {timestamp}
Reason: {reason}

Status: ✅ Rolled back to 100% control (0% candidate)

Action Required: Investigate cause and resolve issues before attempting redeployment.
"""
                requests.post(slack_webhook, json={"text": message})
                print("📢 Notification sent to Slack")

        except Exception as e:
            print(f"Warning: Failed to send notification: {e}")

    def _send_emergency_notification(self, reason: str):
        """Send emergency notification when rollback fails"""
        try:
            slack_webhook = os.getenv("SLACK_WEBHOOK_URL")
            if slack_webhook:
                message = f"""🚨🚨🚨 EMERGENCY: ROLLBACK FAILED 🚨🚨🚨

Environment: {self.environment}
Project: {self.project_key}
AI Config: {self.ai_config_key}
Reason: {reason}

Status: ❌ ROLLBACK FAILED - MANUAL INTERVENTION REQUIRED

IMMEDIATE ACTION REQUIRED:
1. Check LaunchDarkly console
2. Manually set targeting to 100% control
3. Investigate rollback failure cause
"""
                requests.post(slack_webhook, json={"text": message})

        except Exception as e:
            print(f"Failed to send emergency notification: {e}")

    def _log_rollback(self, reason: str, timestamp: str):
        """Log rollback event"""
        try:
            log_dir = Path("logs")
            log_dir.mkdir(exist_ok=True)

            log_file = log_dir / f"rollback_{self.environment}.log"

            with open(log_file, 'a') as f:
                f.write(f"\n{'=' * 60}\n")
                f.write(f"Rollback Event: {timestamp}\n")
                f.write(f"Environment: {self.environment}\n")
                f.write(f"Project: {self.project_key}\n")
                f.write(f"AI Config: {self.ai_config_key}\n")
                f.write(f"Reason: {reason}\n")
                f.write(f"Status: SUCCESS\n")
                f.write(f"{'=' * 60}\n")

            print(f"📝 Rollback logged to {log_file}")

        except Exception as e:
            print(f"Warning: Failed to log rollback: {e}")


def main():
    parser = argparse.ArgumentParser(description="Execute emergency rollback")
    parser.add_argument(
        "--manifest",
        default="ai/configs/manifest.yaml",
        help="Path to manifest.yaml"
    )
    parser.add_argument(
        "--env",
        choices=["test", "production"],
        required=True,
        help="Target environment"
    )
    parser.add_argument(
        "--reason",
        default="Manual rollback",
        help="Reason for rollback"
    )
    parser.add_argument(
        "--api-key",
        help="LaunchDarkly API key (or set LD_API_KEY env var)"
    )
    parser.add_argument(
        "--confirm",
        action="store_true",
        help="Skip confirmation prompt (use in scripts)"
    )

    args = parser.parse_args()

    # Confirmation prompt (unless --confirm flag is used)
    if not args.confirm:
        print("=" * 60)
        print("⚠️  EMERGENCY ROLLBACK CONFIRMATION")
        print("=" * 60)
        print(f"\nEnvironment: {args.env}")
        print(f"Action: Roll back to 100% control (0% candidate)")
        print(f"Reason: {args.reason}")
        print()
        confirm = input("Type 'ROLLBACK' to confirm: ")

        if confirm != "ROLLBACK":
            print("\n❌ Rollback cancelled")
            sys.exit(1)
        print()

    rollback = EmergencyRollback(args.manifest, args.env, args.api_key)
    success = rollback.execute_rollback(args.reason)

    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
