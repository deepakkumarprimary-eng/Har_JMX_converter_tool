"""
Smart Variable Extraction module.

Identifies repeated static values across requests and converts them
into JMeter User Defined Variables (UDV).
"""

import json
import re
from collections import Counter
from urllib.parse import urlparse

MIN_OCCURRENCES = 3  # Value must appear >= 3 times


def _extract_json_values(obj, counter: Counter):
    """Recursively extract string values from a JSON structure."""
    if isinstance(obj, dict):
        for v in obj.values():
            _extract_json_values(v, counter)
    elif isinstance(obj, list):
        for item in obj:
            _extract_json_values(item, counter)
    elif isinstance(obj, str) and len(obj) > 3:
        counter[obj] += 1


def _collect_values(requests: list) -> Counter:
    """Collect all string values from requests that could become variables."""
    values = Counter()

    for req in requests:
        url = req.get("url", "")
        parsed = urlparse(url)

        # Base URL
        base_url = f"{parsed.scheme}://{parsed.netloc}"
        if base_url and parsed.netloc:
            values[base_url] += 1

        # Headers
        for header in req.get("headers", []):
            value = header.get("value", "")
            if value and len(value) > 5:
                values[value] += 1

        # Query parameters
        for param in req.get("query_params", []):
            val = param.get("value", "")
            if val and len(val) > 3:
                values[val] += 1

        # Request body values
        body = req.get("body", "")
        content_type = req.get("content_type", "")
        if body and "json" in content_type:
            try:
                parsed_body = json.loads(body)
                _extract_json_values(parsed_body, values)
            except (json.JSONDecodeError, TypeError):
                pass

    return values


def _generate_variable_name(value: str, existing_names: set) -> str:
    """Generate a meaningful UPPER_SNAKE_CASE variable name for a value."""
    parsed = urlparse(value)

    if parsed.scheme in ("http", "https") and parsed.netloc and not parsed.path.strip("/"):
        domain_parts = parsed.netloc.replace(".", "_").replace("-", "_").upper()
        name = f"BASE_URL_{domain_parts}"
    elif parsed.scheme in ("http", "https") and parsed.netloc:
        name = "BASE_URL"
    elif value.lower().startswith("bearer "):
        name = "AUTH_TOKEN"
    elif re.match(r"^[A-Za-z0-9\-_]+\.[A-Za-z0-9\-_]+\.[A-Za-z0-9\-_]+$", value):
        name = "AUTH_TOKEN"
    elif value.lower() in ("application/json", "application/json; charset=utf-8"):
        name = "CONTENT_TYPE"
    elif "text/html" in value.lower():
        name = "CONTENT_TYPE_HTML"
    elif "xml" in value.lower() and "/" in value:
        name = "CONTENT_TYPE_XML"
    elif re.match(r"^Mozilla/", value):
        name = "USER_AGENT"
    elif re.match(r"^\d{4}-\d{2}-\d{2}", value):
        name = "DATE_VALUE"
    elif re.match(r"^\d{10,13}$", value):
        name = "TIMESTAMP"
    else:
        cleaned = re.sub(r"[^a-zA-Z0-9]+", "_", value[:40]).strip("_").upper()
        name = cleaned if cleaned else "VARIABLE"

    base_name = name
    suffix = 1
    while name in existing_names:
        suffix += 1
        name = f"{base_name}_{suffix}"

    return name


def extract_variables(requests: list, correlated_values: set = None) -> dict:
    """
    Analyze requests and extract repeated values into a variable dictionary.

    Args:
        requests: List of request_info dicts
        correlated_values: Set of values already handled by correlation
                          (these will be excluded from UDV)

    Returns: {variable_name: original_value}
    """
    if correlated_values is None:
        correlated_values = set()

    value_counts = _collect_values(requests)
    variables = {}
    existing_names = set()

    sorted_values = sorted(
        value_counts.items(),
        key=lambda x: (-x[1], -len(x[0]))
    )

    for value, count in sorted_values:
        if count < MIN_OCCURRENCES:
            continue
        if len(value) <= 5:
            continue
        # Skip values that are handled by correlation
        if value in correlated_values:
            continue

        var_name = _generate_variable_name(value, existing_names)
        existing_names.add(var_name)
        variables[var_name] = value

    return variables


def apply_variables(requests: list, variables: dict) -> list:
    """
    Replace all occurrences of variable values in requests with ${VAR_NAME}.
    Returns a modified copy of the requests list.
    """
    import copy
    modified = copy.deepcopy(requests)

    # Sort by value length descending to replace longer matches first
    sorted_vars = sorted(variables.items(), key=lambda x: -len(x[1]))

    # Build base URL lookup for proper domain handling
    base_url_vars = {}
    for var_name, value in variables.items():
        parsed = urlparse(value)
        if parsed.scheme in ("http", "https") and parsed.netloc:
            base_url_vars[value] = var_name

    for req in modified:
        original_url = req.get("url", "")
        parsed_url = urlparse(original_url)
        original_base = f"{parsed_url.scheme}://{parsed_url.netloc}"

        # Handle base URL variable for domain field
        if original_base in base_url_vars:
            var_name = base_url_vars[original_base]
            req["domain"] = f"${{{var_name}}}"
            req["protocol"] = ""
            req["port"] = ""

        # Replace in path
        for var_name, value in sorted_vars:
            if value in req.get("path", ""):
                req["path"] = req["path"].replace(value, f"${{{var_name}}}")

        # Replace in headers
        for h in req.get("headers", []):
            for var_name, value in sorted_vars:
                if value in h.get("value", ""):
                    h["value"] = h["value"].replace(value, f"${{{var_name}}}")

        # Replace in query params
        for p in req.get("query_params", []):
            for var_name, value in sorted_vars:
                if value in p.get("value", ""):
                    p["value"] = p["value"].replace(value, f"${{{var_name}}}")

        # Replace in body
        if req.get("body"):
            for var_name, value in sorted_vars:
                if value in req["body"]:
                    req["body"] = req["body"].replace(value, f"${{{var_name}}}")

    return modified
