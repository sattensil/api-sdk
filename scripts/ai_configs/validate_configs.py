#!/usr/bin/env python3
"""
AI Config Validation Script
Validates manifest.yaml structure, required fields, and rollout parameters
"""
import sys
import yaml
from pathlib import Path
from typing import Dict, Any, List, Tuple


class ConfigValidator:
    def __init__(self, config_path: str):
        self.config_path = Path(config_path)
        self.errors: List[str] = []
        self.warnings: List[str] = []
        self.config: Dict[str, Any] = {}

    def validate(self) -> bool:
        """Run all validations and return True if config is valid"""
        print(f"🔍 Validating config: {self.config_path}")

        # Load YAML
        if not self._load_yaml():
            return False

        # Run validations
        self._validate_project()
        self._validate_ai_config()
        self._validate_control()
        self._validate_candidate()
        self._validate_rollout()
        self._validate_environments()
        self._validate_metrics()

        # Report results
        self._print_results()

        return len(self.errors) == 0

    def _load_yaml(self) -> bool:
        """Load and parse YAML file"""
        try:
            if not self.config_path.exists():
                self.errors.append(f"Config file not found: {self.config_path}")
                return False

            with open(self.config_path, 'r') as f:
                self.config = yaml.safe_load(f)

            if not isinstance(self.config, dict):
                self.errors.append("Config must be a dictionary")
                return False

            print("✓ YAML syntax valid")
            return True

        except yaml.YAMLError as e:
            self.errors.append(f"YAML parsing error: {e}")
            return False
        except Exception as e:
            self.errors.append(f"Error loading config: {e}")
            return False

    def _validate_project(self):
        """Validate project section"""
        if 'project' not in self.config:
            self.errors.append("Missing 'project' section")
            return

        project = self.config['project']

        # Required fields
        required_fields = ['key', 'name']
        for field in required_fields:
            if field not in project:
                self.errors.append(f"Missing project.{field}")

        # Validate project key format
        if 'key' in project:
            key = project['key']
            if not isinstance(key, str) or not key:
                self.errors.append("project.key must be a non-empty string")
            elif not all(c.isalnum() or c in '-_' for c in key):
                self.errors.append("project.key can only contain alphanumeric, hyphens, and underscores")

        print("✓ Project section valid")

    def _validate_ai_config(self):
        """Validate ai_config section"""
        if 'ai_config' not in self.config:
            self.errors.append("Missing 'ai_config' section")
            return

        ai_config = self.config['ai_config']

        # Required fields
        required_fields = ['key', 'name']
        for field in required_fields:
            if field not in ai_config:
                self.errors.append(f"Missing ai_config.{field}")

        # Validate mode
        if 'mode' in ai_config:
            if ai_config['mode'] not in ['agent', 'completion']:
                self.errors.append(f"ai_config.mode must be 'agent' or 'completion', got '{ai_config['mode']}'")

        print("✓ AI config section valid")

    def _validate_control(self):
        """Validate control variation"""
        if 'ai_config' not in self.config or 'control' not in self.config['ai_config']:
            self.errors.append("Missing ai_config.control section")
            return

        control = self.config['ai_config']['control']
        self._validate_variation(control, "control")

        print("✓ Control variation valid")

    def _validate_candidate(self):
        """Validate candidate variation"""
        if 'ai_config' not in self.config or 'candidate' not in self.config['ai_config']:
            self.errors.append("Missing ai_config.candidate section")
            return

        candidate = self.config['ai_config']['candidate']
        self._validate_variation(candidate, "candidate")

        # Candidate should have rollout config
        if 'rollout' not in candidate:
            self.warnings.append("candidate.rollout not specified - will not auto-rollout")

        print("✓ Candidate variation valid")

    def _validate_variation(self, variation: Dict[str, Any], name: str):
        """Validate a variation's structure"""
        # Required fields
        required_fields = ['key', 'name', 'provider', 'model', 'instructions']
        for field in required_fields:
            if field not in variation:
                self.errors.append(f"Missing {name}.{field}")

        # Validate provider
        if 'provider' in variation:
            valid_providers = ['OpenAI', 'Anthropic', 'Mistral']
            if variation['provider'] not in valid_providers:
                self.errors.append(f"{name}.provider must be one of {valid_providers}, got '{variation['provider']}'")

        # Validate model
        if 'model' in variation:
            if not isinstance(variation['model'], str) or not variation['model']:
                self.errors.append(f"{name}.model must be a non-empty string")

        # Validate instructions
        if 'instructions' in variation:
            if not isinstance(variation['instructions'], str) or not variation['instructions'].strip():
                self.errors.append(f"{name}.instructions must be a non-empty string")

        # Validate parameters
        if 'parameters' in variation:
            params = variation['parameters']
            if not isinstance(params, dict):
                self.errors.append(f"{name}.parameters must be a dictionary")
            else:
                # Validate temperature
                if 'temperature' in params:
                    temp = params['temperature']
                    if not isinstance(temp, (int, float)) or temp < 0 or temp > 2:
                        self.errors.append(f"{name}.parameters.temperature must be between 0 and 2")

                # Validate max_tokens
                if 'max_tokens' in params:
                    tokens = params['max_tokens']
                    if not isinstance(tokens, int) or tokens < 1:
                        self.errors.append(f"{name}.parameters.max_tokens must be a positive integer")

    def _validate_rollout(self):
        """Validate rollout configuration"""
        if 'ai_config' not in self.config or 'candidate' not in self.config['ai_config']:
            return

        candidate = self.config['ai_config']['candidate']
        if 'rollout' not in candidate:
            return  # Optional

        rollout = candidate['rollout']

        # Validate stages
        if 'stages' in rollout:
            stages = rollout['stages']
            if not isinstance(stages, list):
                self.errors.append("rollout.stages must be a list")
            elif not stages:
                self.errors.append("rollout.stages cannot be empty")
            else:
                # Check all stages are valid percentages
                for stage in stages:
                    if not isinstance(stage, int) or stage < 1 or stage > 100:
                        self.errors.append(f"rollout.stages must contain integers between 1-100, got {stage}")

                # Check stages are in ascending order
                if stages != sorted(stages):
                    self.errors.append(f"rollout.stages must be in ascending order, got {stages}")

                # Last stage should be 100
                if stages[-1] != 100:
                    self.warnings.append(f"rollout.stages should end with 100 for full rollout, got {stages[-1]}")

        # Validate wait_time_minutes
        if 'wait_time_minutes' in rollout:
            wait_time = rollout['wait_time_minutes']
            if not isinstance(wait_time, int) or wait_time < 1:
                self.errors.append("rollout.wait_time_minutes must be a positive integer")

        # Validate auto_progress_if conditions
        if 'auto_progress_if' in rollout:
            conditions = rollout['auto_progress_if']
            if not isinstance(conditions, dict):
                self.errors.append("rollout.auto_progress_if must be a dictionary")
            else:
                # Validate error rate
                if 'max_error_rate' in conditions:
                    rate = conditions['max_error_rate']
                    if not isinstance(rate, (int, float)) or rate < 0 or rate > 1:
                        self.errors.append("rollout.auto_progress_if.max_error_rate must be between 0 and 1")

                # Validate latency
                if 'max_latency_p95_ms' in conditions:
                    latency = conditions['max_latency_p95_ms']
                    if not isinstance(latency, int) or latency < 1:
                        self.errors.append("rollout.auto_progress_if.max_latency_p95_ms must be a positive integer")

        # Validate auto_rollback_if triggers
        if 'auto_rollback_if' in rollout:
            triggers = rollout['auto_rollback_if']
            if not isinstance(triggers, dict):
                self.errors.append("rollout.auto_rollback_if must be a dictionary")
            else:
                # Validate error rate threshold
                if 'error_rate_threshold' in triggers:
                    rate = triggers['error_rate_threshold']
                    if not isinstance(rate, (int, float)) or rate < 0 or rate > 1:
                        self.errors.append("rollout.auto_rollback_if.error_rate_threshold must be between 0 and 1")

                # Validate latency increase factor
                if 'latency_increase_factor' in triggers:
                    factor = triggers['latency_increase_factor']
                    if not isinstance(factor, (int, float)) or factor < 1:
                        self.errors.append("rollout.auto_rollback_if.latency_increase_factor must be >= 1")

        print("✓ Rollout configuration valid")

    def _validate_environments(self):
        """Validate environments section"""
        if 'environments' not in self.config:
            self.warnings.append("No environments section defined")
            return

        environments = self.config['environments']

        # Check for production (required)
        if 'production' not in environments:
            self.errors.append("production environment is required")
        else:
            prod = environments['production']

            # Production should require approval
            if not prod.get('require_approval', False):
                self.warnings.append("production.require_approval is not set - deployments won't require approval")

        print("✓ Environments section valid")

    def _validate_metrics(self):
        """Validate metrics configuration"""
        if 'metrics' not in self.config:
            self.warnings.append("No metrics section defined - monitoring will be limited")
            return

        metrics = self.config['metrics']

        # Validate track section
        if 'track' in metrics:
            if not isinstance(metrics['track'], list):
                self.errors.append("metrics.track must be a list")
            else:
                for i, metric in enumerate(metrics['track']):
                    if not isinstance(metric, dict):
                        self.errors.append(f"metrics.track[{i}] must be a dictionary")
                        continue

                    if 'name' not in metric:
                        self.errors.append(f"metrics.track[{i}] missing 'name' field")
                    if 'type' not in metric:
                        self.errors.append(f"metrics.track[{i}] missing 'type' field")

        print("✓ Metrics section valid")

    def _print_results(self):
        """Print validation results"""
        print("\n" + "=" * 60)
        print("Validation Results")
        print("=" * 60)

        if self.warnings:
            print(f"\n⚠️  {len(self.warnings)} Warning(s):")
            for warning in self.warnings:
                print(f"  - {warning}")

        if self.errors:
            print(f"\n❌ {len(self.errors)} Error(s):")
            for error in self.errors:
                print(f"  - {error}")
            print("\n❌ Validation FAILED")
        else:
            print("\n✅ Validation PASSED")

        print("=" * 60)


def main():
    """Main entry point"""
    if len(sys.argv) < 2:
        config_path = "ai/configs/manifest.yaml"
    else:
        config_path = sys.argv[1]

    validator = ConfigValidator(config_path)
    success = validator.validate()

    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
