import os
import json
from typing import Any, Dict, Optional

import requests


class LaunchDarklyApiClient:

    def __init__(self, access_token_env: str = "LD_ACCESS_TOKEN", base_url_env: str = "LD_API_BASE") -> None:
        access_token = os.getenv(access_token_env)
        if not access_token:
            raise ValueError(f"Missing env var {access_token_env}")
        self.access_token = access_token
        self.base_url = os.getenv(base_url_env, "https://app.launchdarkly.com").rstrip("/")

    def _headers(self, beta: bool = True, extra: Optional[Dict[str, str]] = None) -> Dict[str, str]:
        headers = {
            "Authorization": self.access_token,
            "Content-Type": "application/json",
        }
        if beta:
            headers["LD-API-Version"] = "beta"
        if extra:
            headers.update(extra)
        return headers

    def post(self, path: str, payload: Dict[str, Any], beta: bool = True, headers: Optional[Dict[str, str]] = None) -> requests.Response:
        url = f"{self.base_url}{path}"
        response = requests.post(url, headers=self._headers(beta=beta, extra=headers), data=json.dumps(payload))
        self._raise_for_status(response)
        return response

    def patch(self, path: str, payload: Any, beta: bool = True, headers: Optional[Dict[str, str]] = None) -> requests.Response:
        url = f"{self.base_url}{path}"
        # Some endpoints require semantic patch content types and accept raw list/object bodies
        body = payload if isinstance(payload, str) else json.dumps(payload)
        response = requests.patch(url, headers=self._headers(beta=beta, extra=headers), data=body)
        self._raise_for_status(response)
        return response

    def get(self, path: str, beta: bool = True, headers: Optional[Dict[str, str]] = None) -> requests.Response:
        url = f"{self.base_url}{path}"
        response = requests.get(url, headers=self._headers(beta=beta, extra=headers))
        self._raise_for_status(response)
        return response

    @staticmethod
    def _raise_for_status(response: requests.Response) -> None:
        try:
            response.raise_for_status()
        except requests.HTTPError as exc:
            # Surface LaunchDarkly error body to make CI logs useful
            detail = None
            try:
                detail = response.json()
            except Exception:  # noqa: BLE001
                detail = response.text
            raise RuntimeError(f"LD API error: {response.status_code} {detail}") from exc


