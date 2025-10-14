import argparse
import os
from datetime import datetime
from typing import Any, Dict

import yaml

from scripts.utils.ld_api import LaunchDarklyApiClient


def load_config(path: str) -> Dict[str, Any]:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def derive_variation_key(config: Dict[str, Any]) -> str:
    if "variationKey" in config and config["variationKey"]:
        return config["variationKey"]
    # Fallback: name__modelConfigKey__YYYYMMDD
    name = config.get("name", "ai_config")
    model_key = config.get("modelConfigKey", "model")
    today = datetime.utcnow().strftime("%Y%m%d")
    return f"{name}__{model_key}__{today}"


def build_variation_payload(config: Dict[str, Any]) -> Dict[str, Any]:
    parameters = config.get("parameters", {})
    value: Dict[str, Any] = {
        "modelConfigKey": config["modelConfigKey"],
        "parameters": parameters,
        "messages": config.get("messages", []),
    }
    tools = config.get("tools")
    if tools is not None:
        value["tools"] = tools

    variation_key = derive_variation_key(config)
    return {
        "key": variation_key,
        "name": variation_key,
        "value": value,
        "includeInSnippet": False,
        "archived": False,
        "published": True,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Create or patch an AI Config variation via LaunchDarkly beta API")
    parser.add_argument("--project", default=os.getenv("LD_PROJECT_KEY"), help="LaunchDarkly project key")
    parser.add_argument("--config", dest="config_key", default=os.getenv("LD_CONFIG_KEY"), help="AI Config key")
    parser.add_argument("--spec", default="ai/configs/support_assistant.yaml", help="Path to declarative spec YAML")
    parser.add_argument("--update", action="store_true", help="Patch existing variation instead of creating")
    parser.add_argument("--dry-run", action="store_true", help="Print payload without calling API")
    args = parser.parse_args()

    if not args.project or not args.config_key:
        raise ValueError("LD_PROJECT_KEY and LD_CONFIG_KEY must be set (or passed via --project/--config)")

    spec = load_config(args.spec)
    payload = build_variation_payload(spec)

    if args.dry_run:
        print(payload)
        return

    client = LaunchDarklyApiClient()
    project = args.project
    config_key = args.config_key
    variation_key = payload["key"]

    if args.update:
        path = f"/api/v2/projects/{project}/ai-configs/{config_key}/variations/{variation_key}"
        client.patch(path, payload)
        print(f"Patched variation {variation_key} in {project}/{config_key}")
    else:
        path = f"/api/v2/projects/{project}/ai-configs/{config_key}/variations"
        client.post(path, payload)
        print(f"Created variation {variation_key} in {project}/{config_key}")


if __name__ == "__main__":
    main()


