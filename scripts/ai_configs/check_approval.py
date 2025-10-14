#!/usr/bin/env python3
"""
LaunchDarkly Approval Status Checker
Polls approval status and waits for approval before proceeding
"""
import os
import sys
import time
import argparse
from typing import Optional
from datetime import datetime, timedelta
from dotenv import load_dotenv

load_dotenv()


class ApprovalChecker:
    def __init__(self, request_id: str, api_key: Optional[str] = None):
        self.request_id = request_id
        self.api_key = api_key or os.getenv("LD_API_KEY")

        if not self.api_key:
            raise ValueError("LD_API_KEY not found in environment")

    def wait_for_approval(self, poll_interval: int = 120, timeout: int = 172800) -> bool:
        """
        Wait for approval to be granted

        Args:
            poll_interval: Seconds between status checks (default: 120 = 2 minutes)
            timeout: Maximum wait time in seconds (default: 172800 = 48 hours)

        Returns:
            True if approved, False if denied or timeout
        """
        print("=" * 60)
        print("⏳ Waiting for Approval")
        print("=" * 60)

        # Special case: no approval needed
        if self.request_id == "no-approval-needed":
            print("✅ No approval required - proceeding")
            return True

        print(f"\nRequest ID: {self.request_id}")
        print(f"Poll interval: {poll_interval} seconds")
        print(f"Timeout: {timeout / 3600:.1f} hours")
        print()

        start_time = datetime.now()
        timeout_time = start_time + timedelta(seconds=timeout)
        check_count = 0

        while datetime.now() < timeout_time:
            check_count += 1
            elapsed = (datetime.now() - start_time).total_seconds()
            elapsed_str = self._format_duration(elapsed)

            print(f"[Check {check_count}] Elapsed: {elapsed_str} - Checking approval status...")

            status = self._check_approval_status()

            if status == "approved":
                print("\n" + "=" * 60)
                print("✅ APPROVED")
                print("=" * 60)
                print(f"Approval granted after {elapsed_str}")
                return True
            elif status == "denied":
                print("\n" + "=" * 60)
                print("❌ DENIED")
                print("=" * 60)
                print("Approval was denied")
                return False
            elif status == "pending":
                remaining = (timeout_time - datetime.now()).total_seconds()
                remaining_str = self._format_duration(remaining)
                print(f"   Status: Pending (timeout in {remaining_str})")
                time.sleep(poll_interval)
            else:
                print(f"   Status: Unknown - continuing to wait")
                time.sleep(poll_interval)

        print("\n" + "=" * 60)
        print("⏱️  TIMEOUT")
        print("=" * 60)
        print(f"Approval not received within {timeout / 3600:.1f} hours")
        return False

    def _check_approval_status(self) -> str:
        """
        Check current approval status

        In a production system, this would:
        1. Query approval management system
        2. Check database for approval records
        3. Query LaunchDarkly workflow approvals API (when available)

        For this implementation using GitHub environment protection:
        - GitHub Actions will pause at the environment step
        - Designated approvers will manually approve in GitHub UI
        - This script is mainly for demonstration
        - The actual approval happens via GitHub's built-in mechanism

        Returns:
            'approved', 'denied', or 'pending'
        """
        try:
            # For GitHub Actions environment protection:
            # The workflow automatically pauses and this script won't actually run
            # until after approval is granted by GitHub's approval mechanism

            # For demonstration, we'll check an environment variable that could be
            # set by the approval system
            approval_status = os.getenv(f"APPROVAL_STATUS_{self.request_id}")

            if approval_status == "approved":
                return "approved"
            elif approval_status == "denied":
                return "denied"
            else:
                return "pending"

        except Exception as e:
            print(f"   Error checking status: {e}")
            return "pending"

    def _format_duration(self, seconds: float) -> str:
        """Format duration in human-readable form"""
        if seconds < 60:
            return f"{seconds:.0f}s"
        elif seconds < 3600:
            return f"{seconds / 60:.1f}m"
        else:
            hours = int(seconds / 3600)
            minutes = int((seconds % 3600) / 60)
            return f"{hours}h {minutes}m"


def main():
    parser = argparse.ArgumentParser(description="Wait for approval before proceeding")
    parser.add_argument(
        "--request-id",
        required=True,
        help="Approval request ID to check"
    )
    parser.add_argument(
        "--poll-interval",
        type=int,
        default=120,
        help="Seconds between status checks (default: 120)"
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=172800,
        help="Maximum wait time in seconds (default: 172800 = 48 hours)"
    )
    parser.add_argument(
        "--api-key",
        help="LaunchDarkly API key (or set LD_API_KEY env var)"
    )

    args = parser.parse_args()

    checker = ApprovalChecker(args.request_id, args.api_key)
    approved = checker.wait_for_approval(args.poll_interval, args.timeout)

    sys.exit(0 if approved else 1)


if __name__ == "__main__":
    main()
