"""
API Correlation Engine.

Detects dependencies between API requests:
- If API 1 response contains a value that API 2 uses in its request,
  create a JSON extractor on API 1 and replace the value in API 2 with ${VAR}.
"""

import json
import re
from typing import Any


def _flatten_json(obj: Any, prefix: str = "") -> dict:
    """
    Flatten a JSON object into dot-notation paths with their values.
    Example: {"data": {"user": {"id": 123}}} -> {"data.user.id": 123}
    """
    items = {}
    if isinstance(obj, dict):
        for key, value in obj.items():
            new_key = f"{prefix}.{key}" if prefix else key
            if isinstance(value, (dict, list)):
                items.update(_flatten_json(value, new_key))
            else:
                items[new_key] = value
    elif isinstance(obj, list):
        for i, value in enumerate(obj):
            new_key = f"{prefix}[{i}]"
            if isinstance(value, (dict, list)):
                items.update(_flatten_json(value, new_key))
            else:
                items[new_key] = value
    return items


def _generate_correlation_var_name(json_path: str, existing: set) -> str:
    """Generate UPPER_SNAKE_CASE variable name from a JSON path."""
    # Clean up the path
    cleaned = json_path.replace(".", "_").replace("[", "_").replace("]", "")
    cleaned = re.sub(r"[^a-zA-Z0-9_]", "", cleaned)
    cleaned = re.sub(r"_+", "_", cleaned).strip("_").upper()

    if not cleaned:
        cleaned = "CORRELATED_VAR"

    name = cleaned
    suffix = 1
    while name in existing:
        suffix += 1
        name = f"{cleaned}_{suffix}"
    return name


def _find_value_in_request(request_info: dict, value: str) -> list:
    """
    Find where a value is used in a request.
    Returns list of locations: [{"location": "header|body|url|query", "detail": ...}]
    """
    locations = []
    str_value = str(value)

    if len(str_value) < 4:
        return locations

    # Check URL path
    if str_value in request_info.get("path", ""):
        locations.append({"location": "url", "detail": f"path contains '{str_value}'"})

    # Check headers
    for h in request_info.get("headers", []):
        if str_value in h.get("value", ""):
            locations.append({"location": "header", "detail": f"header '{h['name']}'"})

    # Check query params
    for p in request_info.get("query_params", []):
        if str_value in p.get("value", ""):
            locations.append({"location": "query", "detail": f"param '{p['name']}'"})

    # Check body
    body = request_info.get("body", "")
    if body and str_value in body:
        locations.append({"location": "body", "detail": "request body"})

    return locations


def detect_correlations(requests: list) -> list:
    """
    Detect correlations between sequential API requests.

    For each response, extract JSON values and check if they appear
    in subsequent requests. If found, create a correlation mapping.

    Args:
        requests: List of request_info dicts (from extract_request_info)

    Returns:
        List of correlation dicts:
        [{
            "variable_name": "USER_ID",
            "source_index": 0,
            "source_url": "...",
            "source_method": "POST",
            "json_path": "data.user.id",
            "extracted_value": "abc123",
            "target_index": 1,
            "target_url": "...",
            "target_method": "GET",
            "target_locations": [{"location": "url", "detail": "..."}],
        }]
    """
    correlations = []
    existing_names = set()

    # For each request, parse its response and check subsequent requests
    for i, source_req in enumerate(requests):
        response_body = source_req.get("response_body", "")
        if not response_body:
            continue

        # Try to parse response as JSON
        try:
            response_json = json.loads(response_body)
        except (json.JSONDecodeError, TypeError):
            continue

        # Flatten the response JSON
        flat_values = _flatten_json(response_json)

        # Check each value against subsequent requests
        for json_path, value in flat_values.items():
            str_value = str(value)

            # Skip trivial values
            if len(str_value) < 4:
                continue
            # Skip common non-unique values
            if str_value.lower() in ("true", "false", "null", "none", "0", "1"):
                continue

            # Check subsequent requests
            for j in range(i + 1, len(requests)):
                target_req = requests[j]
                locations = _find_value_in_request(target_req, str_value)

                if locations:
                    var_name = _generate_correlation_var_name(json_path, existing_names)
                    existing_names.add(var_name)

                    correlations.append({
                        "id": f"corr_{i}_{j}_{json_path}",
                        "variable_name": var_name,
                        "source_index": i,
                        "source_url": source_req.get("url", ""),
                        "source_method": source_req.get("method", ""),
                        "json_path": json_path,
                        "extracted_value": str_value,
                        "target_index": j,
                        "target_url": target_req.get("url", ""),
                        "target_method": target_req.get("method", ""),
                        "target_locations": locations,
                    })
                    # Only correlate first usage to avoid duplicates
                    break

    return correlations


def apply_correlations(requests: list, correlations: list) -> list:
    """
    Apply correlation replacements to requests.
    Replaces correlated values with ${VARIABLE_NAME} in target requests.

    Returns modified copy of requests list.
    """
    import copy
    modified = copy.deepcopy(requests)

    for corr in correlations:
        target_idx = corr["target_index"]
        value = corr["extracted_value"]
        var_ref = f"${{{corr['variable_name']}}}"

        target = modified[target_idx]

        # Replace in path
        if value in target.get("path", ""):
            target["path"] = target["path"].replace(value, var_ref)

        # Replace in headers
        for h in target.get("headers", []):
            if value in h.get("value", ""):
                h["value"] = h["value"].replace(value, var_ref)

        # Replace in query params
        for p in target.get("query_params", []):
            if value in p.get("value", ""):
                p["value"] = p["value"].replace(value, var_ref)

        # Replace in body
        if target.get("body") and value in target["body"]:
            target["body"] = target["body"].replace(value, var_ref)

    return modified
