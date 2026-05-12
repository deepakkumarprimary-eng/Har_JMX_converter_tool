"""
Assertion Generation module.

Automatically generates JMeter assertions based on response analysis:
- Response code assertions
- JSON field assertions
- Response time assertions
"""

import json

DEFAULT_RESPONSE_TIME_MS = 2000


def generate_assertions(requests: list, response_time_threshold: int = DEFAULT_RESPONSE_TIME_MS) -> list:
    """
    Generate assertions for each request.

    Args:
        requests: List of request_info dicts (with response data)
        response_time_threshold: Max acceptable response time in ms

    Returns:
        List of assertion configs per request:
        [{
            "request_index": 0,
            "url": "...",
            "assertions": [
                {"type": "response_code", "value": "200"},
                {"type": "json_path", "path": "$.status", "expected": "success"},
                {"type": "duration", "threshold_ms": 2000},
            ]
        }]
    """
    all_assertions = []

    for i, req in enumerate(requests):
        assertions = []

        # 1. Response code assertion
        status = req.get("response_status", 200)
        if status and status > 0:
            assertions.append({
                "id": f"assert_{i}_code",
                "type": "response_code",
                "value": str(status),
                "enabled": True,
            })

        # 2. Response time assertion
        assertions.append({
            "id": f"assert_{i}_duration",
            "type": "duration",
            "threshold_ms": response_time_threshold,
            "enabled": True,
        })

        # 3. JSON response field assertions
        response_body = req.get("response_body", "")
        if response_body:
            try:
                resp_json = json.loads(response_body)
                json_assertions = _extract_json_assertions(resp_json, i)
                assertions.extend(json_assertions)
            except (json.JSONDecodeError, TypeError):
                pass

        all_assertions.append({
            "request_index": i,
            "url": req.get("url", ""),
            "method": req.get("method", ""),
            "assertions": assertions,
        })

    return all_assertions


def _extract_json_assertions(resp_json: dict, request_index: int) -> list:
    """
    Extract meaningful JSON path assertions from a response body.
    Focuses on status fields, success indicators, and key identifiers.
    """
    assertions = []

    if not isinstance(resp_json, dict):
        return assertions

    # Common status/success fields to assert on
    status_fields = ("status", "success", "ok", "error", "code", "result")
    counter = 0

    for key, value in resp_json.items():
        if key.lower() in status_fields and isinstance(value, (str, bool, int)):
            assertions.append({
                "id": f"assert_{request_index}_json_{counter}",
                "type": "json_path",
                "path": f"$.{key}",
                "expected": str(value),
                "enabled": True,
            })
            counter += 1

    # Check nested data object for status fields
    data = resp_json.get("data", resp_json.get("response", {}))
    if isinstance(data, dict):
        for key, value in data.items():
            if key.lower() in status_fields and isinstance(value, (str, bool, int)):
                parent_key = "data" if "data" in resp_json else "response"
                assertions.append({
                    "id": f"assert_{request_index}_json_{counter}",
                    "type": "json_path",
                    "path": f"$.{parent_key}.{key}",
                    "expected": str(value),
                    "enabled": True,
                })
                counter += 1

    return assertions
