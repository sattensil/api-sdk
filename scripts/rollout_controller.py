import argparse
import os
from typing import Any, Dict, List

import yaml

from scripts.ai_configs.update_targeting import build_fallthrough_rollout
from scripts.utils.ld_api import LaunchDarklyApiClient


def load_rollout_plan(path: str) -> Dict[str, Any]:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def apply_percent(
    client: LaunchDarklyApiClient,
    project: str,
    env_key: str,
    config_key: str,
    candidate_key: str,
    control_key: str,
    percent: float,
    context_kind: str,
    bucket_by: str,
) -> None:
    patch = build_fallthrough_rollout(candidate_key, control_key, percent, context_kind, bucket_by)
    path = f"/api/v2/projects/{project}/environments/{env_key}/ai-configs/{config_key}/targeting"
    headers = {"Content-Type": "application/json; domain-model=launchdarkly.semanticpatch"}
    client.patch(path, patch, headers=headers)
    print(f"Rolled out {percent}% to {candidate_key} (control={control_key}) in {project}/{env_key}/{config_key}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Simple rollout controller: apply a target percentage from rollout-plan.yaml")
    parser.add_argument("--project", default=os.getenv("LD_PROJECT_KEY"))
    parser.add_argument("--env", dest="env_key", default=os.getenv("LD_ENV_KEY"))
    parser.add_argument("--config", dest="config_key", default=os.getenv("LD_CONFIG_KEY"))
    parser.add_argument("--plan", default="ai/pipelines/rollout-plan.yaml")
    parser.add_argument("--percent", type=float, required=True, help="Percent to roll out to candidate (0-100)")
    args = parser.parse_args()

    if not args.project or not args.config_key or not args.env_key:
        raise ValueError("LD_PROJECT_KEY, LD_CONFIG_KEY, LD_ENV_KEY must be set (or passed explicitly)")

    plan = load_rollout_plan(args.plan)
    context_kind = plan.get("contextKind", "user")
    bucket_by = plan.get("bucketBy", "key")
    candidate_key = plan["candidateVariationKey"]
    control_key = plan["controlVariationKey"]

    percent = max(0.0, min(100.0, args.percent))
    client = LaunchDarklyApiClient()
    apply_percent(client, args.project, args.env_key, args.config_key, candidate_key, control_key, percent, context_kind, bucket_by)


if __name__ == "__main__":
    main()


