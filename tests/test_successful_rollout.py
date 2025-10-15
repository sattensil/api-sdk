#!/usr/bin/env python3
"""
Test: Successful Progressive Rollout
Validates that the progressive rollout system correctly auto-progresses through stages
when metrics are good. Uses OpenAI (better rate limits) for reliable testing.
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


def generate_continuous_traffic(stop_event, error_rate: float = 0.05):
    """
    Continuously generate LLM traffic with controlled error rate
    Uses OpenAI with rate limiting to avoid 429 errors

    Args:
        stop_event: Threading event to signal when to stop
        error_rate: Proportion of requests that should fail (0.0 to 1.0)
    """
    print(f"\n🔄 Starting continuous traffic generation (target error rate: {error_rate*100:.0f}%)")
    print("   Using OpenAI (gpt-4o-mini) with 0.5s delay between requests")

    request_count = 0
    successful = 0
    failed = 0

    while not stop_event.is_set():
        user_id = f"test-user-{request_count % 10}"

        # Determine if this request should fail based on error_rate
        should_fail = (request_count % 20) < (error_rate * 20)

        if should_fail:
            # Use a prompt that will cause an error
            prompt = "X" * 50000  # Extremely long prompt to trigger token limit error
        else:
            prompt = "What is the capital of France?"

        try:
            response = make_llm_call(user_id, prompt, expect_error=should_fail)
            # Track actual outcome, not just expected outcome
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

        # Rate limiting - 0.5s delay between requests to avoid 429 errors
        time.sleep(0.5)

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
    import signal
    import psutil

    print("\n🔄 Restarting Flask app to pick up new SDK key...")

    # Kill existing Flask processes
    try:
        for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
            try:
                cmdline = proc.info.get('cmdline', [])
                if cmdline and any('app.py' in str(cmd) for cmd in cmdline):
                    print(f"   Killing Flask process {proc.info['pid']}")
                    proc.send_signal(signal.SIGKILL)
                    proc.wait(timeout=3)
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
    except Exception as e:
        print(f"   Warning: Error killing processes: {e}")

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
    print("TEST: Successful Progressive Rollout")
    print("=" * 70)
    print("\nThis test validates:")
    print("- Progressive rollout script runs with metrics-based decisions")
    print("- System auto-progresses through stages: 5% -> 25% -> 50% -> 100%")
    print("- Good metrics (≤20% error rate) trigger auto-progression")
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
            "--manifest", "ai/configs/manifest_openai_success.yaml",
            "--env", "test"
        ],
        cwd=Path(__file__).parent.parent,
        capture_output=True,
        text=True
    )

    if result.returncode != 0:
        print(f"❌ Deployment failed:\n{result.stderr}")
        return False

    print("✓ AI Config deployed to test environment (OpenAI gpt-4o-mini)")

    # Step 2.5: Restart Flask app to pick up new SDK key from .env
    if not restart_flask_app():
        print("❌ Failed to restart Flask app")
        return False

    # Step 3: Start progressive rollout in background and generate traffic
    print("\n" + "=" * 70)
    print("Step 2: Run Progressive Rollout with Continuous Traffic")
    print("=" * 70)

    # Start the progressive rollout script as a subprocess
    print("\n🚀 Starting progressive rollout script...")
    rollout_process = subprocess.Popen(
        [
            "uv", "run", "python", "-u",
            "scripts/ai_configs/progressive_rollout.py",
            "--manifest", "ai/configs/manifest_openai_success.yaml",
            "--env", "test"
        ],
        cwd=Path(__file__).parent.parent,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1
    )

    # Start continuous traffic generation in a background thread
    stop_traffic = threading.Event()
    traffic_thread = threading.Thread(
        target=generate_continuous_traffic,
        args=(stop_traffic, 0.05),  # 5% error rate
        daemon=True
    )
    traffic_thread.start()

    # Monitor rollout script output and wait for completion
    print("\n📊 Monitoring rollout progress...")
    rollout_output = []

    try:
        for line in iter(rollout_process.stdout.readline, ''):
            if line:
                rollout_output.append(line.strip())
                # Print important lines
                if any(keyword in line.lower() for keyword in ['stage', 'progress', 'rollback', 'error', 'completed']):
                    print(f"  [Rollout] {line.strip()}")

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

    # Step 4: Verify rollout completed successfully
    print("\n" + "=" * 70)
    print("Step 3: Verify Rollout Completed Successfully")
    print("=" * 70)

    # Check if rollout process succeeded
    if rollout_process.returncode != 0:
        print(f"\n❌ TEST FAILED: Rollout script exited with error code {rollout_process.returncode}")
        print("\nRollout output:")
        for line in rollout_output[-20:]:  # Print last 20 lines
            print(f"  {line}")
        return False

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

        # Check if rollout output indicates progression through stages
        rollout_text = '\n'.join(rollout_output)
        reached_100 = '100%' in rollout_text or 'completed' in rollout_text.lower()

        if final_error_rate <= 0.20 and reached_100:
            print(f"\n✅ TEST PASSED: Progressive rollout completed successfully!")
            print(f"   ✓ Error rate {final_error_rate*100:.1f}% is within threshold (≤20%)")
            print(f"   ✓ Rollout script auto-progressed through all stages")
            print(f"   ✓ Metrics-based decision making validated")
            return True
        elif final_error_rate > 0.20:
            print(f"\n❌ TEST FAILED: Error rate {final_error_rate*100:.1f}% exceeded threshold")
            return False
        else:
            print(f"\n⚠️  TEST INCONCLUSIVE: Rollout may not have completed all stages")
            print(f"   Check rollout logs above to verify progression")
            return False
    else:
        print("❌ TEST FAILED: No metrics file found")
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
