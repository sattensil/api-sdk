import os
import time
import uuid
from typing import Any, Dict

import requests


def import_metric_event(metric_key: str, value: float, user_key: str) -> None:
    # LaunchDarkly metric import endpoint (events). Provide an appropriate auth header.
    events_base = os.getenv("LD_EVENTS_BASE", "https://events.launchdarkly.com").rstrip("/")
    env_key = os.getenv("LD_EVENTS_ENV_KEY", os.getenv("LD_ENV_KEY"))
    if not env_key:
        raise ValueError("LD_EVENTS_ENV_KEY or LD_ENV_KEY must be set for events path")
    url = f"{events_base}/api/v2/metric/{env_key}"
    headers = {
        "Content-Type": "application/json",
        # For server-side import, LaunchDarkly typically expects the "Authorization" header to contain your SDK key or events key
        "Authorization": os.getenv("LD_EVENTS_API_KEY", ""),
    }
    event = {
        "kind": "metric",
        "creationDate": int(time.time() * 1000),
        "metricKey": metric_key,
        "value": value,
        "contextKeys": {"user": user_key},
    }
    resp = requests.post(url, headers=headers, json=[event], timeout=10)
    resp.raise_for_status()
    print(f"Imported metric {metric_key} value={value} user={user_key}")


if __name__ == "__main__":
    # Example usage: import a latency value for testing
    import_metric_event(metric_key="support_assistant_latency_ms", value=350.0, user_key=f"tester-{uuid.uuid4()}" )


