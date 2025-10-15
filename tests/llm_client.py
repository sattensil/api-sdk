#!/usr/bin/env python3
"""
HTTP Client for Testing
Makes HTTP requests to the Flask demo app API
"""
import requests


def make_llm_call(user_id: str, message: str, expect_error: bool = False, app_url: str = "http://localhost:5001") -> dict:
    """
    Make an LLM API call via the Flask demo app

    Args:
        user_id: User ID for context
        message: User message/prompt
        expect_error: Whether this call is expected to fail
        app_url: URL of the Flask demo app

    Returns:
        dict with response, variation, model, latency_ms
    """
    try:
        response = requests.post(
            f"{app_url}/chat",
            json={
                "user_id": user_id,
                "message": message
            },
            timeout=30
        )

        if response.status_code == 200:
            data = response.json()
            return {
                "response": data.get("response", ""),
                "variation": data.get("variation", "unknown"),
                "model": data.get("model", "unknown"),
                "latency_ms": data.get("latency_ms", 0),
                "user_id": user_id,
                "error": False
            }
        else:
            # Request failed
            if expect_error:
                return {
                    "response": f"Error: {response.status_code}",
                    "variation": "unknown",
                    "model": "unknown",
                    "latency_ms": 0,
                    "user_id": user_id,
                    "error": True
                }
            else:
                raise Exception(f"API request failed: {response.status_code} - {response.text}")

    except requests.exceptions.RequestException as e:
        if expect_error:
            return {
                "response": f"Error: {str(e)}",
                "variation": "unknown",
                "model": "unknown",
                "latency_ms": 0,
                "user_id": user_id,
                "error": True
            }
        else:
            raise Exception(f"Failed to connect to Flask app at {app_url}: {str(e)}")
