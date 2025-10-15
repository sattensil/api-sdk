#!/usr/bin/env python3
"""
Progressive Rollout Orchestration
Automates staged rollout of AI model changes with metrics-based decision making
"""
import os
import sys
import time
import yaml
import requests
import argparse
from pathlib import Path
from typing import Dict, Any, Optional, List
from datetime import datetime, timedelta
from dotenv import load_dotenv

load_dotenv()


class ProgressiveRollout:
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
        self.current_stage: int = 0
        self.rollout_config: Dict[str, Any] = {}

    def execute(self) -> bool:
        """Execute progressive rollout"""
        print("=" * 60)
        print("🚀 Progressive Rollout Orchestration")
        print("=" * 60)

        # Load configuration
        if not self._load_manifest():
            return False

        # Get rollout configuration
        self.rollout_config = self.config['ai_config']['candidate'].get('rollout', {})

        if not self.rollout_config.get('enabled', False):
            print("❌ Rollout not enabled in manifest")
            return False

        stages = self.rollout_config.get('stages', [5, 25, 50, 100])
        wait_time_minutes = self.rollout_config.get('wait_time_minutes', 30)

        print(f"\nProject: {self.project_key}")
        print(f"AI Config: {self.ai_config_key}")
        print(f"Environment: {self.environment}")
        print(f"Rollout Stages: {stages}")
        print(f"Wait Time: {wait_time_minutes} minutes between stages")
        print()

        # Get targeting variation IDs
        variation_map = self._get_targeting_variation_map()
        if not variation_map:
            print("❌ Failed to get variation mapping")
            return False

        control_id = variation_map.get('control')
        candidate_id = variation_map.get('candidate')

        if not control_id or not candidate_id:
            print(f"❌ Missing variation IDs: control={control_id}, candidate={candidate_id}")
            return False

        print(f"✓ Control variation ID: {control_id}")
        print(f"✓ Candidate variation ID: {candidate_id}")
        print()

        # Execute rollout stages
        for i, stage_percentage in enumerate(stages):
            self.current_stage = i
            print(f"\n{'=' * 60}")
            print(f"Stage {i+1}/{len(stages)}: Rolling out to {stage_percentage}%")
            print(f"{'=' * 60}")

            # Update targeting to this stage percentage
            if not self._update_targeting(control_id, candidate_id, stage_percentage):
                print(f"❌ Failed to update targeting to {stage_percentage}%")
                self._rollback(control_id, candidate_id)
                return False

            print(f"✅ Updated targeting: {100-stage_percentage}% control, {stage_percentage}% candidate")

            # If this is the last stage (100%), we're done
            if stage_percentage == 100:
                print("\n" + "=" * 60)
                print("🎉 Rollout Complete!")
                print("=" * 60)
                self._send_notification("on_completion", {
                    "stage": stage_percentage,
                    "status": "completed"
                })
                return True

            # Check metrics based on completion count (not time)
            check_interval_seconds = self.rollout_config.get('check_interval_seconds', 5)

            if wait_time_minutes == 0:
                print(f"\nWaiting for minimum samples before progressing to next stage...")
                print("Monitoring metrics for auto-progress/rollback conditions (completion-based)...")
                # No time limit - check until we have enough samples
                max_checks = 1000  # Safety limit to prevent infinite loop
            else:
                print(f"\nWaiting {wait_time_minutes} minutes before next stage...")
                print("Monitoring metrics for auto-progress/rollback conditions...")
                max_checks = int((wait_time_minutes * 60) // check_interval_seconds)

            checks_needed = max_checks

            for check_num in range(checks_needed):
                time.sleep(check_interval_seconds)
                if wait_time_minutes == 0:
                    print(f"  [Check #{check_num+1}] Checking metrics...")
                else:
                    elapsed_minutes = ((check_num + 1) * check_interval_seconds) / 60
                    print(f"  [{elapsed_minutes:.1f}/{wait_time_minutes} min] Checking metrics...")

                # Check metrics
                decision = self._check_metrics(stage_percentage)

                if decision == "rollback":
                    print("\n❌ Metrics indicate rollback required!")
                    self._rollback(control_id, candidate_id)
                    return False
                elif decision == "progress":
                    print(f"\n✅ Metrics look good! Progressing to next stage early.")
                    self._send_notification("on_progress", {
                        "stage": stage_percentage,
                        "next_stage": stages[i+1] if i+1 < len(stages) else 100,
                        "reason": "Metrics met auto-progress criteria"
                    })
                    break
                # else "wait" - continue monitoring

            print(f"✅ Stage {stage_percentage}% complete")
            self._send_notification("on_progress", {
                "stage": stage_percentage,
                "next_stage": stages[i+1] if i+1 < len(stages) else 100
            })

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

            # Map variation keys to targeting IDs
            for variation in ai_config.get('variations', []):
                key = variation.get('key')
                targeting_id = variation.get('_id')  # This is the targeting variation ID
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

            # Semantic patch format for LaunchDarkly AI Config targeting
            payload = {
                "environmentKey": self.environment,
                "instructions": [
                    {
                        "kind": "updateFallthroughVariationOrRollout",
                        "rolloutWeights": {
                            control_id: control_weight * 1000,
                            candidate_id: candidate_percentage * 1000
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

    def _check_metrics(self, current_percentage: int) -> str:
        """
        Check metrics and decide: 'progress', 'wait', or 'rollback'

        Returns:
            'progress' - Metrics are good, can progress to next stage
            'wait' - Metrics are acceptable, continue waiting
            'rollback' - Metrics are bad, rollback immediately
        """
        try:
            auto_progress = self.rollout_config.get('auto_progress_if', {})
            auto_rollback = self.rollout_config.get('auto_rollback_if', {})
            min_samples = self.rollout_config.get('min_samples_per_stage', 10)

            # Get candidate variation metrics from LaunchDarkly Events API
            candidate_metrics = self._get_candidate_metrics()

            if not candidate_metrics:
                print("    No metrics data yet")
                return "wait"

            total_events = candidate_metrics.get('total', 0)
            success_events = candidate_metrics.get('success', 0)
            error_events = candidate_metrics.get('errors', 0)

            # Calculate error rate
            error_rate = error_events / total_events if total_events > 0 else 0

            print(f"    Candidate metrics: {total_events} total, {success_events} success, {error_events} errors ({error_rate*100:.1f}% error rate)")

            # Check if we have minimum samples
            if total_events < min_samples:
                print(f"    Waiting for more samples ({total_events}/{min_samples})")
                return "wait"

            # Check rollback conditions first (highest priority)
            max_rollback_error_rate = auto_rollback.get('error_rate_threshold', 0.30)
            if error_rate > max_rollback_error_rate:
                print(f"    ⚠️ Error rate {error_rate*100:.1f}% exceeds rollback threshold {max_rollback_error_rate*100:.1f}%")
                return "rollback"

            # Check auto-progress conditions
            max_error_rate = auto_progress.get('max_error_rate', 0.20)
            if error_rate <= max_error_rate:
                print(f"    ✅ Error rate {error_rate*100:.1f}% is within threshold {max_error_rate*100:.1f}% with {total_events} samples")
                return "progress"

            # Metrics are acceptable but not good enough to progress early
            print(f"    Metrics acceptable, continuing to wait...")
            return "wait"

        except Exception as e:
            print(f"    Error checking metrics: {e}")
            return "wait"  # Default to wait on error

    def _get_candidate_metrics(self) -> Dict[str, int]:
        """
        Get metrics for candidate variation from HTTP endpoint or local file

        Returns dict with: total, success, errors
        """
        try:
            import json

            # Try HTTP endpoint first (if metrics_url is configured)
            metrics_config = self.config.get('metrics', {})
            metrics_url_env = metrics_config.get('url_env', 'METRICS_URL')
            metrics_url = os.getenv(metrics_url_env) or metrics_config.get('default_url')

            if metrics_url:
                try:
                    response = requests.get(f"{metrics_url}/metrics/candidate", timeout=5)
                    if response.status_code == 200:
                        data = response.json()
                        return {
                            'total': data.get('total', 0),
                            'success': data.get('success', 0),
                            'errors': data.get('errors', 0)
                        }
                except Exception as e:
                    print(f"    Warning: Could not fetch metrics from HTTP endpoint: {e}")

            # Fallback to local metrics cache
            metrics_file = Path('.metrics_cache') / f"{self.environment}_candidate.json"

            if not metrics_file.exists():
                return {}

            with open(metrics_file, 'r') as f:
                data = json.load(f)

            return {
                'total': data.get('total', 0),
                'success': data.get('success', 0),
                'errors': data.get('errors', 0)
            }

        except Exception as e:
            print(f"    Error getting candidate metrics: {e}")
            return {}

    def _rollback(self, control_id: str, candidate_id: str) -> bool:
        """Rollback to 100% control, 0% candidate"""
        print("\n" + "=" * 60)
        print("⚠️  ROLLING BACK")
        print("=" * 60)

        success = self._update_targeting(control_id, candidate_id, 0)

        if success:
            print("✅ Rolled back to 100% control")
            self._send_notification("on_rollback", {
                "stage": self.current_stage,
                "reason": "Metrics exceeded rollback thresholds"
            })
        else:
            print("❌ Rollback failed - manual intervention required!")

        return success

    def _send_notification(self, event_type: str, data: Dict[str, Any]):
        """Send notification (Slack, email, etc.)"""
        try:
            notifications = self.rollout_config.get('notifications', {})
            event_config = notifications.get(event_type, {})

            if not event_config.get('enabled', False):
                return

            channels = event_config.get('channels', [])

            # Build notification message
            if event_type == "on_progress":
                message = f"✅ Stage {data.get('stage')}% complete. Moving to {data.get('next_stage')}%"
            elif event_type == "on_completion":
                message = f"🎉 Rollout complete! Candidate now at {data.get('stage')}%"
            elif event_type == "on_rollback":
                message = f"⚠️ ROLLBACK at stage {data.get('stage')}%! Reason: {data.get('reason')}"
            else:
                message = f"Rollout event: {event_type}"

            message += f"\nProject: {self.project_key}\nAI Config: {self.ai_config_key}\nEnvironment: {self.environment}"

            # Send to Slack if configured
            if "slack" in channels:
                slack_webhook = os.getenv(notifications.get('slack_webhook_env', 'SLACK_WEBHOOK_URL'))
                if slack_webhook:
                    requests.post(slack_webhook, json={"text": message})
                    print(f"📢 Sent notification to Slack")

            # TODO: Implement email and pagerduty notifications

        except Exception as e:
            print(f"Warning: Failed to send notification: {e}")


def main():
    parser = argparse.ArgumentParser(description="Progressive rollout orchestration")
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
        "--api-key",
        help="LaunchDarkly API key (or set LD_API_KEY env var)"
    )

    args = parser.parse_args()

    rollout = ProgressiveRollout(args.manifest, args.env, args.api_key)
    success = rollout.execute()

    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
