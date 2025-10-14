#!/usr/bin/env python3
"""
Metrics Monitoring Script
Analyzes AI model performance metrics and provides rollout decisions
"""
import os
import sys
import yaml
import argparse
import statistics
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime, timedelta
from dotenv import load_dotenv

load_dotenv()


class MetricsMonitor:
    def __init__(self, manifest_path: str, environment: str):
        self.manifest_path = Path(manifest_path)
        self.environment = environment
        self.config: Dict[str, Any] = {}
        self.rollout_config: Dict[str, Any] = {}

    def analyze(self, comparison_window_minutes: int = 30) -> str:
        """
        Analyze metrics and return decision: 'progress', 'wait', or 'rollback'

        Args:
            comparison_window_minutes: Time window to analyze metrics

        Returns:
            'progress' - Metrics meet auto-progress criteria
            'wait' - Metrics are acceptable, continue monitoring
            'rollback' - Metrics meet rollback criteria
        """
        # Load configuration
        if not self._load_manifest():
            return "wait"

        self.rollout_config = self.config['ai_config']['candidate'].get('rollout', {})

        # Get metrics for control and candidate
        control_metrics = self._get_metrics_for_variation('control', comparison_window_minutes)
        candidate_metrics = self._get_metrics_for_variation('candidate', comparison_window_minutes)

        if not control_metrics or not candidate_metrics:
            print("⚠️  Insufficient metrics data")
            return "wait"

        # Check for rollback conditions first (critical)
        rollback_decision = self._check_rollback_conditions(control_metrics, candidate_metrics)
        if rollback_decision:
            return "rollback"

        # Check for auto-progress conditions
        progress_decision = self._check_progress_conditions(candidate_metrics)
        if progress_decision:
            return "progress"

        # Default: wait and continue monitoring
        return "wait"

    def get_detailed_report(self, comparison_window_minutes: int = 30) -> Dict[str, Any]:
        """Get detailed metrics report for both variations"""
        if not self._load_manifest():
            return {}

        control_metrics = self._get_metrics_for_variation('control', comparison_window_minutes)
        candidate_metrics = self._get_metrics_for_variation('candidate', comparison_window_minutes)

        return {
            "control": self._summarize_metrics(control_metrics),
            "candidate": self._summarize_metrics(candidate_metrics),
            "comparison": self._compare_metrics(control_metrics, candidate_metrics),
            "window_minutes": comparison_window_minutes
        }

    def _load_manifest(self) -> bool:
        """Load and parse manifest.yaml"""
        try:
            with open(self.manifest_path, 'r') as f:
                self.config = yaml.safe_load(f)
            return True
        except Exception as e:
            print(f"❌ Error loading manifest: {e}")
            return False

    def _get_metrics_for_variation(self, variation_key: str, window_minutes: int) -> Optional[Dict[str, List[float]]]:
        """
        Get metrics for a specific variation

        In a production system, this would:
        1. Query LaunchDarkly Data Export destination (S3, Kinesis, etc.)
        2. Query a metrics database or analytics platform
        3. Read from local metrics storage

        For this demo, we're providing a framework that can be extended.

        Returns:
            Dictionary with metric names as keys and lists of values
        """
        try:
            # TODO: Implement actual metrics querying
            # Options:
            # 1. Query LaunchDarkly Data Export (S3, Kinesis, etc.)
            # 2. Query local metrics database
            # 3. Query analytics platform (DataDog, Prometheus, etc.)

            # For now, return mock data structure
            # In production, replace this with actual queries
            metrics = {
                "latency_ms": [],
                "error_rate": [],
                "sample_count": 0
            }

            # Example: Read from a local metrics file if it exists
            metrics_file = Path(f"metrics_{self.environment}_{variation_key}.json")
            if metrics_file.exists():
                import json
                with open(metrics_file, 'r') as f:
                    stored_metrics = json.load(f)
                    # Filter by time window
                    cutoff_time = datetime.now() - timedelta(minutes=window_minutes)
                    # Process stored metrics...
                    pass

            return metrics if metrics["sample_count"] > 0 else None

        except Exception as e:
            print(f"Error getting metrics for {variation_key}: {e}")
            return None

    def _check_rollback_conditions(self, control: Dict[str, List[float]], candidate: Dict[str, List[float]]) -> bool:
        """
        Check if any rollback conditions are met

        Returns:
            True if rollback is required, False otherwise
        """
        rollback_config = self.rollout_config.get('auto_rollback_if', {})

        # Check error rate threshold
        error_threshold = rollback_config.get('error_rate_threshold', 0.10)
        if candidate.get('error_rate'):
            candidate_error_rate = statistics.mean(candidate['error_rate'])
            if candidate_error_rate > error_threshold:
                print(f"❌ Rollback: Error rate {candidate_error_rate:.2%} exceeds threshold {error_threshold:.2%}")
                return True

        # Check latency increase factor
        latency_factor = rollback_config.get('latency_increase_factor', 2.0)
        if control.get('latency_ms') and candidate.get('latency_ms'):
            control_p95 = self._calculate_p95(control['latency_ms'])
            candidate_p95 = self._calculate_p95(candidate['latency_ms'])

            if candidate_p95 > control_p95 * latency_factor:
                print(f"❌ Rollback: Latency {candidate_p95:.0f}ms is {candidate_p95/control_p95:.1f}x worse than control {control_p95:.0f}ms")
                return True

        # Check error spike (consecutive errors)
        error_spike_threshold = rollback_config.get('error_spike_threshold', 5)
        # This would require tracking consecutive errors in time-series data
        # Implementation depends on metrics storage format

        return False

    def _check_progress_conditions(self, candidate: Dict[str, List[float]]) -> bool:
        """
        Check if all progress conditions are met

        Returns:
            True if can progress to next stage, False otherwise
        """
        progress_config = self.rollout_config.get('auto_progress_if', {})
        min_samples = self.rollout_config.get('min_samples_per_stage', 100)

        # Check minimum sample size
        if candidate.get('sample_count', 0) < min_samples:
            print(f"⏳ Waiting: Only {candidate.get('sample_count', 0)} samples (need {min_samples})")
            return False

        conditions_met = []

        # Check max error rate
        max_error_rate = progress_config.get('max_error_rate', 0.05)
        if candidate.get('error_rate'):
            error_rate = statistics.mean(candidate['error_rate'])
            if error_rate <= max_error_rate:
                conditions_met.append(f"✓ Error rate {error_rate:.2%} <= {max_error_rate:.2%}")
            else:
                print(f"⏳ Error rate {error_rate:.2%} > {max_error_rate:.2%}")
                return False

        # Check max latency p95
        max_latency_p95 = progress_config.get('max_latency_p95_ms', 3000)
        if candidate.get('latency_ms'):
            latency_p95 = self._calculate_p95(candidate['latency_ms'])
            if latency_p95 <= max_latency_p95:
                conditions_met.append(f"✓ Latency p95 {latency_p95:.0f}ms <= {max_latency_p95}ms")
            else:
                print(f"⏳ Latency p95 {latency_p95:.0f}ms > {max_latency_p95}ms")
                return False

        # All conditions met
        if conditions_met:
            print("✅ All auto-progress conditions met:")
            for condition in conditions_met:
                print(f"   {condition}")
            return True

        return False

    def _calculate_p95(self, values: List[float]) -> float:
        """Calculate 95th percentile"""
        if not values:
            return 0.0
        sorted_values = sorted(values)
        index = int(len(sorted_values) * 0.95)
        return sorted_values[min(index, len(sorted_values) - 1)]

    def _summarize_metrics(self, metrics: Optional[Dict[str, List[float]]]) -> Dict[str, Any]:
        """Summarize metrics into key statistics"""
        if not metrics:
            return {}

        summary = {
            "sample_count": metrics.get('sample_count', 0)
        }

        if metrics.get('latency_ms'):
            summary['latency'] = {
                "mean": statistics.mean(metrics['latency_ms']),
                "median": statistics.median(metrics['latency_ms']),
                "p95": self._calculate_p95(metrics['latency_ms']),
                "min": min(metrics['latency_ms']),
                "max": max(metrics['latency_ms'])
            }

        if metrics.get('error_rate'):
            summary['error_rate'] = {
                "mean": statistics.mean(metrics['error_rate']),
                "max": max(metrics['error_rate'])
            }

        return summary

    def _compare_metrics(self, control: Dict[str, List[float]], candidate: Dict[str, List[float]]) -> Dict[str, Any]:
        """Compare control vs candidate metrics"""
        comparison = {}

        # Compare latency
        if control.get('latency_ms') and candidate.get('latency_ms'):
            control_p95 = self._calculate_p95(control['latency_ms'])
            candidate_p95 = self._calculate_p95(candidate['latency_ms'])
            comparison['latency_p95_ratio'] = candidate_p95 / control_p95 if control_p95 > 0 else 0
            comparison['latency_p95_diff_ms'] = candidate_p95 - control_p95

        # Compare error rates
        if control.get('error_rate') and candidate.get('error_rate'):
            control_error = statistics.mean(control['error_rate'])
            candidate_error = statistics.mean(candidate['error_rate'])
            comparison['error_rate_diff'] = candidate_error - control_error

        return comparison


def main():
    parser = argparse.ArgumentParser(description="Monitor AI model metrics")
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
        "--window",
        type=int,
        default=30,
        help="Comparison window in minutes (default: 30)"
    )
    parser.add_argument(
        "--report",
        action="store_true",
        help="Generate detailed report"
    )

    args = parser.parse_args()

    monitor = MetricsMonitor(args.manifest, args.env)

    if args.report:
        # Generate detailed report
        report = monitor.get_detailed_report(args.window)
        import json
        print(json.dumps(report, indent=2))
    else:
        # Get decision
        decision = monitor.analyze(args.window)
        print(f"\nDecision: {decision.upper()}")
        sys.exit(0 if decision != "rollback" else 1)


if __name__ == "__main__":
    main()
