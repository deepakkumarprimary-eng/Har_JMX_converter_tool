"""
Flask API backend for HAR to JMX converter.

Provides REST endpoints for:
- HAR file upload and parsing
- Variable extraction
- Correlation detection
- Assertion generation
- JMX export
"""

import os
import json
import uuid
from flask import Flask, request, jsonify, send_file, send_from_directory
from flask_cors import CORS

from .har_parser import parse_har_content, filter_requests, extract_request_info
from .correlation import detect_correlations, apply_correlations
from .variables import extract_variables, apply_variables
from .assertions import generate_assertions
from .jmx_generator import generate_jmx

app = Flask(__name__, static_folder="../frontend", static_url_path="")
CORS(app)

# In-memory session storage (for simplicity; production would use Redis/DB)
sessions = {}


@app.route("/")
def index():
    """Serve the frontend."""
    return send_from_directory(app.static_folder, "index.html")


@app.route("/api/upload", methods=["POST"])
def upload_har():
    """Upload and parse a HAR file. Returns session ID and parsed data."""
    if "file" not in request.files:
        return jsonify({"error": "No file provided"}), 400

    file = request.files["file"]
    if not file.filename.endswith(".har"):
        return jsonify({"error": "File must be a .har file"}), 400

    try:
        content = file.read()
        har_data = parse_har_content(content)
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        return jsonify({"error": f"Invalid HAR file: {str(e)}"}), 400

    # Filter and extract
    filtered = filter_requests(har_data)
    if not filtered:
        return jsonify({"error": "No API requests found after filtering"}), 400

    requests_info = [extract_request_info(entry) for entry in filtered]

    # Detect correlations
    correlations = detect_correlations(requests_info)

    # Extract variables (excluding correlated values)
    correlated_values = {c["extracted_value"] for c in correlations}
    variables = extract_variables(requests_info, correlated_values)

    # Generate assertions
    assertions = generate_assertions(requests_info)

    # Create session
    session_id = str(uuid.uuid4())
    sessions[session_id] = {
        "requests": requests_info,
        "correlations": correlations,
        "variables": variables,
        "assertions": assertions,
    }

    # Build response summary
    api_list = []
    for i, req in enumerate(requests_info):
        api_list.append({
            "index": i,
            "method": req["method"],
            "url": req["url"],
            "path": req["path"],
            "domain": req["domain"],
            "headers": req["headers"],
            "query_params": req["query_params"],
            "body": req["body"][:500] if req["body"] else "",
            "content_type": req["content_type"],
            "response_status": req["response_status"],
        })

    return jsonify({
        "session_id": session_id,
        "total_entries": len(har_data.get("log", {}).get("entries", [])),
        "filtered_count": len(requests_info),
        "apis": api_list,
        "variables": variables,
        "correlations": correlations,
        "assertions": assertions,
    })


@app.route("/api/variables/<session_id>", methods=["GET"])
def get_variables(session_id):
    """Get current variables for a session."""
    session = sessions.get(session_id)
    if not session:
        return jsonify({"error": "Session not found"}), 404
    return jsonify({"variables": session["variables"]})


@app.route("/api/variables/<session_id>", methods=["PUT"])
def update_variables(session_id):
    """Update variables (rename, add, remove)."""
    session = sessions.get(session_id)
    if not session:
        return jsonify({"error": "Session not found"}), 404

    data = request.get_json()
    if not data or "variables" not in data:
        return jsonify({"error": "Missing 'variables' in request body"}), 400

    session["variables"] = data["variables"]
    return jsonify({"variables": session["variables"]})


@app.route("/api/correlations/<session_id>", methods=["GET"])
def get_correlations(session_id):
    """Get current correlations for a session."""
    session = sessions.get(session_id)
    if not session:
        return jsonify({"error": "Session not found"}), 404
    return jsonify({"correlations": session["correlations"]})


@app.route("/api/correlations/<session_id>", methods=["PUT"])
def update_correlations(session_id):
    """Update correlations (rename, enable/disable, remove)."""
    session = sessions.get(session_id)
    if not session:
        return jsonify({"error": "Session not found"}), 404

    data = request.get_json()
    if not data or "correlations" not in data:
        return jsonify({"error": "Missing 'correlations' in request body"}), 400

    session["correlations"] = data["correlations"]
    return jsonify({"correlations": session["correlations"]})


@app.route("/api/assertions/<session_id>", methods=["GET"])
def get_assertions(session_id):
    """Get current assertions for a session."""
    session = sessions.get(session_id)
    if not session:
        return jsonify({"error": "Session not found"}), 404
    return jsonify({"assertions": session["assertions"]})


@app.route("/api/assertions/<session_id>", methods=["PUT"])
def update_assertions(session_id):
    """Update assertions (add, remove, modify)."""
    session = sessions.get(session_id)
    if not session:
        return jsonify({"error": "Session not found"}), 404

    data = request.get_json()
    if not data or "assertions" not in data:
        return jsonify({"error": "Missing 'assertions' in request body"}), 400

    session["assertions"] = data["assertions"]
    return jsonify({"assertions": session["assertions"]})


@app.route("/api/preview/<session_id>", methods=["GET"])
def preview_jmx(session_id):
    """Generate and return JMX preview as text."""
    session = sessions.get(session_id)
    if not session:
        return jsonify({"error": "Session not found"}), 404

    jmx_content = _generate_session_jmx(session)
    return jsonify({"jmx": jmx_content})


@app.route("/api/export/<session_id>", methods=["GET"])
def export_jmx(session_id):
    """Generate and download JMX file."""
    session = sessions.get(session_id)
    if not session:
        return jsonify({"error": "Session not found"}), 404

    jmx_content = _generate_session_jmx(session)

    # Write to temp file and send
    import tempfile
    tmp = tempfile.NamedTemporaryFile(mode="w", suffix=".jmx", delete=False, encoding="utf-8")
    tmp.write(jmx_content)
    tmp.close()

    return send_file(
        tmp.name,
        as_attachment=True,
        download_name="test_plan.jmx",
        mimetype="application/xml",
    )


@app.route("/api/reports/<session_id>", methods=["GET"])
def get_reports(session_id):
    """Get all reports (variable mapping, correlation mapping, assertion summary)."""
    session = sessions.get(session_id)
    if not session:
        return jsonify({"error": "Session not found"}), 404

    return jsonify({
        "variable_mapping": session["variables"],
        "correlation_mapping": session["correlations"],
        "assertion_summary": session["assertions"],
    })


def _generate_session_jmx(session: dict) -> str:
    """Generate JMX from session data."""
    requests_info = session["requests"]
    variables = session["variables"]
    correlations = session["correlations"]
    assertions = session["assertions"]

    # Apply correlations first (dynamic values)
    processed = apply_correlations(requests_info, correlations)

    # Then apply static variables
    processed = apply_variables(processed, variables)

    return generate_jmx(processed, variables, correlations, assertions)


if __name__ == "__main__":
    app.run(debug=True, port=5000)
