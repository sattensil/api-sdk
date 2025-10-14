import argparse
import os
from typing import Any, Dict, List

from scripts.utils.ld_api import LaunchDarklyApiClient


def build_fallthrough_rollout(candidate_key: str, control_key: str, percent_candidate: float, context_kind: str, bucket_by: str) -> Dict[str, Any]:
    # LaunchDarkly weights are 0..100000
    cand_weight = int(round(percent_candidate * 1000))
    ctrl_weight = 100000 - cand_weight
    return {
        "updateFallthrough": {
            "rollout": {
                "rolloutContextKind": context_kind,
                "bucketBy": bucket_by,
                "variations": [
                    {"variation": candidate_key, "weight": cand_weight},
                    {"variation": control_key, "weight": ctrl_weight},
                ],
            }
        }
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Update AI Config targeting using semantic patch (beta)")
    parser.add_argument("--project", default=os.getenv("LD_PROJECT_KEY"), help="LaunchDarkly project key")
    parser.add_argument("--config", dest="config_key", default=os.getenv("LD_CONFIG_KEY"), help="AI Config key")
    parser.add_argument("--env", dest="env_key", default=os.getenv("LD_ENV_KEY"), help="Environment key")
    parser.add_argument("--candidate", required=True, help="Candidate variation key")
    parser.add_argument("--control", required=True, help="Control variation key")
    parser.add_argument("--percent", type=float, required=True, help="Percent of traffic to candidate (0-100)")
    parser.add_argument("--context-kind", default="user", help="Context kind for bucketing")
    parser.add_argument("--bucket-by", default="key", help="Bucket by attribute")
    args = parser.parse_args()

    if not args.project or not args.config_key or not args.env_key:
        raise ValueError("LD_PROJECT_KEY, LD_CONFIG_KEY, LD_ENV_KEY must be set (or passed explicitly)")

    percent_candidate = max(0.0, min(100.0, args.percent))
    patch = build_fallthrough_rollout(
        candidate_key=args.candidate,
        control_key=args.control,
        percent_candidate=percent_candidate,
        context_kind=args.context_kind,
        bucket_by=args.bucket_by,
    )

    client = LaunchDarklyApiClient()
    path = f"/api/v2/projects/{args.project}/environments/{args.env_key}/ai-configs/{args.config_key}/targeting"
    headers = {
        "Content-Type": "application/json; domain-model=launchdarkly.semanticpatch",
    }
    client.patch(path, patch, headers=headers)
    print(f"Updated targeting for {args.project}/{args.env_key}/{args.config_key} to {percent_candidate}% candidate")


if __name__ == "__main__":
    main()


