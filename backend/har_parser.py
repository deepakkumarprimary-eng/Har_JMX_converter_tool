"""
HAR file parsing and request filtering module.
"""

import json
from urllib.parse import urlparse


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

EXCLUDED_EXTENSIONS = (
    ".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".ico",
    ".css", ".js", ".woff", ".woff2", ".ttf", ".eot", ".otf",
    ".map",
)

EXCLUDED_DOMAINS = (
    "google-analytics.com", "analytics.google.com", "googletagmanager.com",
    "segment.io", "segment.com", "cdn.segment.com",
    "hotjar.com", "fullstory.com", "mixpanel.com",
    "facebook.net", "doubleclick.net", "adservice.google.com",
    "newrelic.com", "nr-data.net", "sentry.io",
)

EXCLUDED_RESOURCE_TYPES = ("image", "stylesheet", "script", "font", "other")

SKIP_HEADERS = {
    "accept-encoding", "connection", "host", "content-length",
    "sec-ch-ua", "sec-ch-ua-mobile", "sec-ch-ua-platform",
    "sec-fetch-dest", "sec-fetch-mode", "sec-fetch-site",
    "upgrade-insecure-requests", "cookie", ":method", ":authority",
    ":scheme", ":path",
}


def parse_har(filepath: str) -> dict:
    """Parse a HAR JSON file and return the parsed dictionary."""
    with open(filepath, "r", encoding="utf-8") as f:
        return json.load(f)


def parse_har_content(content: bytes) -> dict:
    """Parse HAR content from bytes (for file upload)."""
    return json.loads(content.decode("utf-8"))


def _is_api_request(entry: dict) -> bool:
    """Determine if a HAR entry is an API-related request worth including."""
    request = entry.get("request", {})
    response = entry.get("response", {})
    url = request.get("url", "")
    method = request.get("method", "").upper()

    if method == "OPTIONS":
        return False

    parsed = urlparse(url)
    path_lower = parsed.path.lower()

    if any(path_lower.endswith(ext) for ext in EXCLUDED_EXTENSIONS):
        return False

    domain = parsed.hostname or ""
    if any(excluded in domain for excluded in EXCLUDED_DOMAINS):
        return False

    resource_type = entry.get("_resourceType", "").lower()
    if resource_type in EXCLUDED_RESOURCE_TYPES:
        return False

    response_content_type = ""
    for header in response.get("headers", []):
        if header.get("name", "").lower() == "content-type":
            response_content_type = header.get("value", "").lower()
            break

    if any(t in response_content_type for t in ("json", "graphql", "xml", "protobuf")):
        return True

    if resource_type in ("fetch", "xhr"):
        return True

    request_content_type = ""
    for header in request.get("headers", []):
        if header.get("name", "").lower() == "content-type":
            request_content_type = header.get("value", "").lower()
            break

    if any(t in request_content_type for t in ("json", "graphql", "x-www-form-urlencoded")):
        return True

    if "/api/" in path_lower or "/graphql" in path_lower or "/rest/" in path_lower:
        return True

    return False


def filter_requests(har_data: dict) -> list:
    """Filter HAR entries to only API-related traffic."""
    entries = har_data.get("log", {}).get("entries", [])
    return [e for e in entries if _is_api_request(e)]


def extract_request_info(entry: dict) -> dict:
    """Extract structured request info from a HAR entry."""
    request = entry.get("request", {})
    response = entry.get("response", {})
    url = request.get("url", "")
    parsed = urlparse(url)

    # Request headers (filtered)
    headers = []
    for h in request.get("headers", []):
        if h.get("name", "").lower() not in SKIP_HEADERS:
            headers.append({"name": h["name"], "value": h.get("value", "")})

    # Query params
    query_params = []
    for p in request.get("queryString", []):
        query_params.append({"name": p.get("name", ""), "value": p.get("value", "")})

    # Request body
    post_data = request.get("postData", {})
    body = post_data.get("text", "") if post_data else ""
    content_type = post_data.get("mimeType", "") if post_data else ""

    # Response body
    response_body = ""
    resp_content = response.get("content", {})
    if resp_content:
        response_body = resp_content.get("text", "") or ""

    # Response headers
    resp_headers = []
    for h in response.get("headers", []):
        resp_headers.append({"name": h.get("name", ""), "value": h.get("value", "")})

    return {
        "url": url,
        "method": request.get("method", "GET").upper(),
        "protocol": parsed.scheme or "https",
        "domain": parsed.hostname or "",
        "port": str(parsed.port) if parsed.port else "",
        "path": parsed.path or "/",
        "headers": headers,
        "query_params": query_params,
        "body": body,
        "content_type": content_type,
        "response_status": response.get("status", 0),
        "response_body": response_body,
        "response_headers": resp_headers,
    }
