#!/usr/bin/env python3
"""
har_to_jmx.py - CLI tool to convert HAR files to Apache JMeter JMX files.

Features:
- Smart filtering of API-only traffic
- User Defined Variables (static repeated values)
- API Correlation (dynamic runtime values from responses)
- Assertion generation (response code, JSON path, duration)

Usage:
    python har_to_jmx.py input.har output.jmx [--response-time 2000]

Reports are saved alongside the JMX file as JSON.
"""

import json
import sys
import os

# Add project root to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from backend.har_parser import parse_har, filter_requests, extract_request_info
from backend.correlation import detect_correlations, apply_correlations
from backend.variables import extract_variables, apply_variables
from backend.assertions import generate_assertions
from backend.jmx_generator import generate_jmx


def main():
    if len(sys.argv) < 3:
        print("Usage: python har_to_jmx.py <input.har> <output.jmx> [--response-time MS]")
        print("\nConverts a HAR file to a JMeter JMX test plan with:")
        print("  - Smart variable extraction (UDV)")
        print("  - API correlation (JSON extractors)")
        print("  - Assertion generation")
        sys.exit(1)

    input_file = sys.argv[1]
    output_file = sys.argv[2]

    # Parse optional response time threshold
    response_time = 2000
    if "--response-time" in sys.argv:
        idx = sys.argv.index("--response-time")
        if idx + 1 < len(sys.argv):
            response_time = int(sys.argv[idx + 1])

    print(f"[*] Parsing HAR file: {input_file}")
    har_data = parse_har(input_file)

    total_entries = len(har_data.get("log", {}).get("entries", []))
    print(f"[*] Total entries in HAR: {total_entries}")

    print("[*] Filtering API requests...")
    api_entries = filter_requests(har_data)
    print(f"[*] API requests after filtering: {len(api_entries)}")

    if not api_entries:
        print("[!] No API requests found after filtering. Check your HAR file.")
        sys.exit(1)

    # Extract structured request info
    requests_info = [extract_request_info(entry) for entry in api_entries]

    # Detect correlations
    print("[*] Detecting API correlations...")
    correlations = detect_correlations(requests_info)
    print(f"[*] Correlations found: {len(correlations)}")
    for c in correlations:
        print(f"    ${{{c['variable_name']}}} : {c['source_method']} {_short_path(c['source_url'])} "
              f"-> {c['target_method']} {_short_path(c['target_url'])} ($.{c['json_path']})")

    # Extract static variables (excluding correlated values)
    print("[*] Extracting reusable variables...")
    correlated_values = {c["extracted_value"] for c in correlations}
    variables = extract_variables(requests_info, correlated_values)
    print(f"[*] Static variables extracted: {len(variables)}")
    for name, value in variables.items():
        display_val = value if len(value) <= 60 else value[:57] + "..."
        print(f"    ${{{name}}} = {display_val}")

    # Generate assertions
    print("[*] Generating assertions...")
    assertions = generate_assertions(requests_info, response_time)
    total_assertions = sum(len(a["assertions"]) for a in assertions)
    print(f"[*] Assertions generated: {total_assertions}")

    # Apply correlations then variables
    print("[*] Applying correlations and variable replacements...")
    processed = apply_correlations(requests_info, correlations)
    processed = apply_variables(processed, variables)

    # Generate JMX
    print("[*] Generating JMX file...")
    jmx_content = generate_jmx(processed, variables, correlations, assertions)

    with open(output_file, "w", encoding="utf-8") as f:
        f.write(jmx_content)

    print(f"\n[OK] JMX file written to: {output_file}")
    print(f"    - {len(requests_info)} HTTP samplers")
    print(f"    - {len(variables)} user-defined variables (static)")
    print(f"    - {len(correlations)} correlations (dynamic)")
    print(f"    - {total_assertions} assertions")

    # Save reports
    base_path = os.path.splitext(output_file)[0]

    var_report = base_path + "_variables.json"
    with open(var_report, "w", encoding="utf-8") as f:
        json.dump(variables, f, indent=2)
    print(f"    - Variable report: {var_report}")

    corr_report = base_path + "_correlations.json"
    with open(corr_report, "w", encoding="utf-8") as f:
        json.dump(correlations, f, indent=2, default=str)
    print(f"    - Correlation report: {corr_report}")

    assert_report = base_path + "_assertions.json"
    with open(assert_report, "w", encoding="utf-8") as f:
        json.dump(assertions, f, indent=2)
    print(f"    - Assertion report: {assert_report}")


def _short_path(url: str) -> str:
    """Get just the path portion of a URL for display."""
    from urllib.parse import urlparse
    return urlparse(url).path or "/"


if __name__ == "__main__":
    main()
