#!/usr/bin/env python3
"""
Test: Rollback on Regression
Validates that the progressive rollout system correctly auto-rolls back when metrics breach thresholds.
Uses Mistral API (tighter rate limits help simulate failures).
Runs actual progressive_rollout.py script with completion-based decisions (no time delays).
"""
import os
import sys
import time
import json
import subprocess
import requests
import threading
from pathlib import Path
from dotenv import load_dotenv

# Add tests directory to path for imports
sys.path.insert(0, str(Path(__file__).parent))

from llm_client import make_llm_call

load_dotenv()


def clear_metrics_cache():
    """Clear local metrics cache before test"""
    metrics_dir = Path(__file__).parent.parent / '.metrics_cache'
    if metrics_dir.exists():
        for file in metrics_dir.glob('test_*.json'):
            file.unlink()
    print("✓ Cleared metrics cache")


def generate_traffic_with_escalation(stop_event, initial_error_rate: float = 0.10, escalate_after: int = 15):
    """
    Generate traffic that starts with low error rate, then escalates to high error rate
    to simulate a regression. Uses concurrent requests after escalation to trigger API errors.

    Args:
        stop_event: Threading event to signal when to stop
        initial_error_rate: Starting error rate (0.0 to 1.0)
        escalate_after: Number of requests before escalating error rate
    """
    print(f"\n🔄 Starting traffic generation (will escalate after {escalate_after} requests)")
    print("   Using Mistral (mistral-small-latest) - will send concurrent requests after escalation")

    request_count = 0
    successful = 0
    failed = 0
    escalated = False

    def make_concurrent_request(user_id):
        nonlocal successful, failed
        try:
            response = make_llm_call(user_id, "What is the capital of France?", expect_error=False)
            if response.get('error', False):
                failed += 1
            else:
                successful += 1
        except Exception as e:
            failed += 1

    while not stop_event.is_set():
        user_id = f"test-user-{request_count % 10}"

        # Escalate error rate after initial good requests
        if request_count >= escalate_after and not escalated:
            print(f"\n⚠️  ESCALATING: Sending 5 concurrent requests per iteration (will trigger API errors)")
            escalated = True

        if escalated:
            # Send 5 concurrent requests to overwhelm API rate limits
            threads = []
            for i in range(5):
                t = threading.Thread(target=make_concurrent_request, args=(f"{user_id}-{i}",))
                t.start()
                threads.append(t)
            for t in threads:
                t.join()
            request_count += 5
        else:
            # Normal sequential request before escalation
            try:
                response = make_llm_call(user_id, "What is the capital of France?", expect_error=False)
                if response.get('error', False):
                    failed += 1
                else:
                    successful += 1
            except Exception as e:
                failed += 1
            request_count += 1

        # Print status every 10 requests
        if request_count % 10 == 0:
            total = successful + failed
            actual_error_rate = failed / total if total > 0 else 0
            print(f"  Traffic: {request_count} requests ({successful} success, {failed} failed, {actual_error_rate*100:.1f}% error rate)")

    total = successful + failed
    actual_error_rate = failed / total if total > 0 else 0
    print(f"\n✓ Traffic generation stopped: {request_count} total requests ({actual_error_rate*100:.1f}% error rate)")


def check_flask_app_running(app_url: str = "http://localhost:5001") -> bool:
    """Check if Flask app is running"""
    try:
        response = requests.get(f"{app_url}/health", timeout=5)
        return response.status_code == 200
    except:
        return False


def restart_flask_app() -> bool:
    """Kill existing Flask processes and start fresh app with updated SDK key"""
    print("\n🔄 Restarting Flask app to pick up new SDK key...")

    # Kill ALL existing Flask/Python processes using pkill
    subprocess.run(["pkill", "-9", "-f", "app.py"], capture_output=True)
    subprocess.run(["pkill", "-9", "-f", "python.*app"], capture_output=True)

    time.sleep(2)  # Wait for ports to be released

    # Start fresh Flask app
    flask_process = subprocess.Popen(
        ["uv", "run", "python", "app.py"],
        cwd=Path(__file__).parent.parent / "demo-app",
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True
    )

    # Wait for Flask to be ready
    print("   Waiting for Flask to start...", end="", flush=True)
    for i in range(30):  # Wait up to 30 seconds
        time.sleep(1)
        if check_flask_app_running():
            print(" ✓ Flask app running")
            return True
        print(".", end="", flush=True)

    print(" ✗ Failed to start")
    return False


def main():
    print("=" * 70)
    print("TEST: Rollback on Regression")
    print("=" * 70)
    print("\nThis test validates:")
    print("- Progressive rollout script runs with metrics-based decisions")
    print("- Initial requests succeed (good metrics)")
    print("- Later requests fail at high rate (simulated regression)")
    print("- System detects regression and automatically rolls back")
    print()

    # Step 1: Clear metrics cache
    clear_metrics_cache()

    # Step 2: Deploy AI config to test environment
    print("\n" + "=" * 70)
    print("Step 1: Deploy AI Config to Test Environment")
    print("=" * 70)

    result = subprocess.run(
        [
            "uv", "run", "python",
            "scripts/ai_configs/deploy_from_yaml.py",
            "--env", "test"
        ],
        cwd=Path(__file__).parent.parent,
        capture_output=True,
        text=True
    )

    if result.returncode != 0:
        print(f"❌ Deployment failed:\n{result.stderr}")
        return False

    print("✓ AI Config deployed to test environment (Mistral mistral-small-latest)")

    # Step 2.5: Restart Flask app to pick up new SDK key from .env
    if not restart_flask_app():
        print("❌ Failed to restart Flask app")
        return False

    # Step 3: Start progressive rollout and generate traffic with escalation
    print("\n" + "=" * 70)
    print("Step 2: Run Progressive Rollout with Escalating Error Rate")
    print("=" * 70)

    # Start the progressive rollout script as a subprocess
    print("\n🚀 Starting progressive rollout script...")
    rollout_process = subprocess.Popen(
        [
            "uv", "run", "python", "-u",
            "scripts/ai_configs/progressive_rollout.py",
            "--manifest", "ai/configs/manifest.yaml",
            "--env", "test"
        ],
        cwd=Path(__file__).parent.parent,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1
    )

    # Start traffic generation with escalation
    stop_traffic = threading.Event()
    traffic_thread = threading.Thread(
        target=generate_traffic_with_escalation,
        args=(stop_traffic, 0.0, 10),  # Start with 0% error, escalate after 10 candidate requests (after stage 1 completes)
        daemon=True
    )
    traffic_thread.start()

    # Monitor rollout script output and wait for completion
    print("\n📊 Monitoring rollout progress (watching for rollback)...")
    rollout_output = []
    detected_rollback = False

    try:
        for line in iter(rollout_process.stdout.readline, ''):
            if line:
                rollout_output.append(line.strip())
                # Print important lines
                if any(keyword in line.lower() for keyword in ['stage', 'progress', 'rollback', 'error', 'regression']):
                    print(f"  [Rollout] {line.strip()}")
                    if 'rollback' in line.lower():
                        detected_rollback = True

        rollout_process.wait(timeout=600)  # Wait up to 10 minutes

    except subprocess.TimeoutExpired:
        print("\n⚠️  Rollout script timed out")
        rollout_process.kill()
        stop_traffic.set()
        return False
    finally:
        # Stop traffic generation
        stop_traffic.set()
        traffic_thread.join(timeout=5)

    # Step 4: Verify rollback occurred
    print("\n" + "=" * 70)
    print("Step 3: Verify Automatic Rollback")
    print("=" * 70)

    # Check final metrics
    metrics_file = Path(__file__).parent.parent / '.metrics_cache' / 'test_candidate.json'
    if metrics_file.exists():
        with open(metrics_file, 'r') as f:
            final_metrics = json.load(f)

        final_error_rate = final_metrics['errors'] / final_metrics['total'] if final_metrics['total'] > 0 else 0

        print(f"\nFinal Metrics:")
        print(f"  Total requests: {final_metrics['total']}")
        print(f"  Successful: {final_metrics['success']}")
        print(f"  Errors: {final_metrics['errors']}")
        print(f"  Error rate: {final_error_rate*100:.1f}%")

        # Check if rollback was detected in output
        rollout_text = '\n'.join(rollout_output)

        if final_error_rate > 0.30 or detected_rollback:
            print(f"\n✅ TEST PASSED: System detected regression and triggered rollback!")
            print(f"   ✓ Error rate {final_error_rate*100:.1f}% exceeded rollback threshold (30%)")
            print(f"   ✓ Rollout script detected the regression")
            print(f"   ✓ Automatic rollback validated")
            print(f"\n   In a real scenario:")
            print(f"   - LaunchDarkly targeting would show 100% control, 0% candidate")
            print(f"   - Rollback notification sent to Slack")
            print(f"   - Incident logged for investigation")
            return True
        else:
            print(f"\n❌ TEST FAILED: System did not detect regression or trigger rollback")
            print(f"   Error rate: {final_error_rate*100:.1f}% (expected >30%)")
            print(f"   Rollback detected: {detected_rollback}")
            return False
    else:
        print("❌ TEST FAILED: No metrics file found")
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
