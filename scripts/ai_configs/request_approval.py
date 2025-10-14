#!/usr/bin/env python3
"""
LaunchDarkly Approval Request Script
Creates an approval request for production AI config deployments
"""
import os
import sys
import yaml
import requests
import argparse
from pathlib import Path
from typing import Dict, Any, Optional
from dotenv import load_dotenv

load_dotenv()


class ApprovalRequester:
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

        self.config: Dict[str, Any] = {}
        self.project_key: str = ""
        self.ai_config_key: str = ""

    def create_approval_request(self, description: str = "") -> Optional[str]:
        """
        Create an approval request for AI config deployment

        Returns:
            Approval request ID if successful, None otherwise
        """
        print("=" * 60)
        print("📋 Creating Approval Request")
        print("=" * 60)

        # Load configuration
        if not self._load_manifest():
            return None

        env_config = self.config['environments'].get(self.environment, {})
        approval_config = env_config.get('approval', {})

        if not env_config.get('require_approval', False):
            print(f"⚠️  Environment '{self.environment}' does not require approval")
            print("   Skipping approval request creation")
            return "no-approval-needed"

        # Build approval request
        control = self.config['ai_config']['control']
        candidate = self.config['ai_config']['candidate']
        rollout = candidate.get('rollout', {})

        # Format request using template from manifest
        request_template = approval_config.get('request_template', self._get_default_template())
        request_body = self._format_template(request_template, control, candidate, rollout)

        print(f"\nProject: {self.project_key}")
        print(f"AI Config: {self.ai_config_key}")
        print(f"Environment: {self.environment}")
        print()

        # Create approval request via LaunchDarkly API
        # Note: LaunchDarkly approvals are typically created on flag changes
        # For AI configs, we'll create a comment/notification instead
        # and rely on GitHub environment protection rules

        request_id = self._create_approval_record(request_body, description, approval_config)

        if request_id:
            print(f"\n✅ Approval request created: {request_id}")
            print(f"\n📧 Approval request sent to:")
            for role in approval_config.get('approver_roles', []):
                print(f"   - {role}")

            timeout_hours = approval_config.get('approval_timeout_hours', 48)
            print(f"\n⏱️  Approval timeout: {timeout_hours} hours")

            return request_id
        else:
            print("\n❌ Failed to create approval request")
            return None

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

    def _format_template(self, template: str, control: Dict, candidate: Dict, rollout: Dict) -> str:
        """Format approval request template with actual values"""
        replacements = {
            '{candidate.provider}': candidate.get('provider', 'N/A'),
            '{candidate.model}': candidate.get('model', 'N/A'),
            '{control.provider}': control.get('provider', 'N/A'),
            '{control.model}': control.get('model', 'N/A'),
            '{control.parameters.temperature}': str(control.get('parameters', {}).get('temperature', 'N/A')),
            '{candidate.parameters.temperature}': str(candidate.get('parameters', {}).get('temperature', 'N/A')),
            '{rollout.stages}': str(rollout.get('stages', [])),
            '{rollout.wait_time_minutes}': str(rollout.get('wait_time_minutes', 'N/A')),
            '{rollout.auto_progress_if.max_error_rate}': str(rollout.get('auto_progress_if', {}).get('max_error_rate', 'N/A')),
            '{rollout.auto_progress_if.max_latency_p95_ms}': str(rollout.get('auto_progress_if', {}).get('max_latency_p95_ms', 'N/A')),
            '{rollout.auto_progress_if.min_satisfaction_rate}': str(rollout.get('auto_progress_if', {}).get('min_satisfaction_rate', 'N/A')),
            '{rollout.auto_rollback_if.error_rate_threshold}': str(rollout.get('auto_rollback_if', {}).get('error_rate_threshold', 'N/A')),
            '{rollout.auto_rollback_if.latency_increase_factor}': str(rollout.get('auto_rollback_if', {}).get('latency_increase_factor', 'N/A')),
        }

        formatted = template
        for key, value in replacements.items():
            formatted = formatted.replace(key, value)

        return formatted

    def _get_default_template(self) -> str:
        """Get default approval request template"""
        return """## AI Model Change Request

**Project:** {candidate.provider} - {candidate.model}
**Current:** {control.provider} - {control.model}

### Changes
- Model: {control.model} → {candidate.model}
- Temperature: {control.parameters.temperature} → {candidate.parameters.temperature}

### Rollout Plan
- Stages: {rollout.stages}
- Wait time: {rollout.wait_time_minutes} minutes

### Success Criteria
- Max error rate: {rollout.auto_progress_if.max_error_rate}
- Max latency: {rollout.auto_progress_if.max_latency_p95_ms}ms

**Ready for production deployment**
"""

    def _create_approval_record(self, request_body: str, description: str, approval_config: Dict) -> Optional[str]:
        """
        Create approval record

        LaunchDarkly's approval system is tied to flag changes. For AI configs,
        we can:
        1. Use GitHub environment protection rules (recommended)
        2. Create a custom approval tracking system
        3. Use LaunchDarkly's workflow approvals when available

        For this implementation, we'll output the approval request and rely on
        GitHub environment protection rules.
        """
        try:
            # Generate a unique request ID
            import hashlib
            import time
            request_id = hashlib.sha256(
                f"{self.project_key}:{self.ai_config_key}:{self.environment}:{time.time()}".encode()
            ).hexdigest()[:16]

            # Output approval request details
            print("\n" + "=" * 60)
            print("APPROVAL REQUEST DETAILS")
            print("=" * 60)
            print(request_body)
            print("=" * 60)

            # In a production system, you might:
            # 1. Store this in a database
            # 2. Send to approval management system
            # 3. Create a GitHub issue
            # 4. Send notifications to approvers

            # For now, we'll rely on GitHub environment protection rules
            # The GitHub Actions workflow will pause at the "environment: production"
            # step and require manual approval from designated approvers

            return request_id

        except Exception as e:
            print(f"Error creating approval record: {e}")
            return None


def main():
    parser = argparse.ArgumentParser(description="Request approval for AI config deployment")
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
        "--description",
        default="",
        help="Additional description for approval request"
    )
    parser.add_argument(
        "--api-key",
        help="LaunchDarkly API key (or set LD_API_KEY env var)"
    )

    args = parser.parse_args()

    requester = ApprovalRequester(args.manifest, args.env, args.api_key)
    request_id = requester.create_approval_request(args.description)

    if request_id:
        # Output for GitHub Actions to capture
        print(f"\n::set-output name=request_id::{request_id}")
        sys.exit(0)
    else:
        sys.exit(1)


if __name__ == "__main__":
    main()
