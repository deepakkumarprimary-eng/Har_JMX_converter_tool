# HAR to JMX Converter

A tool that converts HTTP Archive (HAR) files into Apache JMeter (JMX) test plans. It provides both a web-based UI and a command-line interface, with smart features like automatic variable extraction, API correlation detection, and assertion generation.

---

## Features

- **HAR Parsing & Filtering** — Parses HAR files and filters out static assets (images, CSS, fonts), keeping only API requests.
- **User Defined Variables (UDV)** — Detects repeated static values across requests (tokens, base URLs, IDs) and extracts them into reusable JMeter variables.
- **API Correlation** — Identifies dynamic values passed between API responses and subsequent requests, generating JSON extractors automatically.
- **Assertion Generation** — Creates response code assertions, JSON path assertions, and duration assertions for each request.
- **JMX Export** — Produces a valid JMeter `.jmx` test plan ready to run.
- **Web UI** — Upload HAR files, review/edit variables, correlations, and assertions visually, then export.
- **CLI** — Convert HAR to JMX directly from the command line.

---

## Prerequisites

- **Python 3.8+**
- **pip** (Python package manager)

---

## Installation

1. **Clone the repository**

   ```bash
   git clone <repository-url>
   cd har-to-jmx-converter
   ```

2. **Create a virtual environment (recommended)**

   ```bash
   python -m venv venv

   # Windows
   venv\Scripts\activate

   # macOS/Linux
   source venv/bin/activate
   ```

3. **Install dependencies**

   ```bash
   pip install -r requirements.txt
   ```

   Dependencies:
   - `flask>=3.0.0`
   - `flask-cors>=4.0.0`

---

## Usage

### Option 1: Web UI (Recommended)

Start the web application:

```bash
python run.py
```

This will:

- Start a Flask server on `http://localhost:5000`
- Automatically open your browser to the UI

**Custom port:**

```bash
python run.py --port 8080
```

**Workflow in the UI:**

1. Upload a `.har` file (drag & drop or click to browse)
2. Review the filtered API requests
3. Edit detected variables, correlations, and assertions as needed
4. Preview the generated JMX
5. Export/download the `.jmx` file

### Option 2: Command Line (CLI)

Convert a HAR file directly without the web UI:

```bash
python har_to_jmx.py input.har output.jmx
```

**With custom response time threshold (in milliseconds):**

```bash
python har_to_jmx.py input.har output.jmx --response-time 3000
```

**CLI output includes:**

- Number of HTTP samplers generated
- Extracted user-defined variables
- Detected correlations
- Generated assertions

**Report files** are saved alongside the output JMX:

- `output_variables.json` — Variable mapping report
- `output_correlations.json` — Correlation mapping report
- `output_assertions.json` — Assertion summary report

---

## Project Structure

```
├── run.py                  # Entry point for the web application
├── har_to_jmx.py          # CLI entry point
├── requirements.txt        # Python dependencies
├── backend/
│   ├── app.py              # Flask API server & routes
│   ├── har_parser.py       # HAR file parsing & request filtering
│   ├── correlation.py      # API correlation detection engine
│   ├── variables.py        # Smart variable extraction (UDV)
│   ├── assertions.py       # Assertion generation
│   └── jmx_generator.py   # JMX XML file generator
├── frontend/
│   ├── index.html          # Web UI (single page)
│   └── app.js              # Frontend JavaScript
└── harfile.har             # Sample HAR file for testing
```

---

## API Endpoints (Web UI Backend)

| Method | Endpoint                         | Description                           |
| ------ | -------------------------------- | ------------------------------------- |
| GET    | `/`                              | Serve the frontend UI                 |
| POST   | `/api/upload`                    | Upload and parse a HAR file           |
| GET    | `/api/variables/<session_id>`    | Get extracted variables               |
| PUT    | `/api/variables/<session_id>`    | Update variables                      |
| GET    | `/api/correlations/<session_id>` | Get detected correlations             |
| PUT    | `/api/correlations/<session_id>` | Update correlations                   |
| GET    | `/api/assertions/<session_id>`   | Get generated assertions              |
| PUT    | `/api/assertions/<session_id>`   | Update assertions                     |
| GET    | `/api/preview/<session_id>`      | Preview generated JMX as text         |
| GET    | `/api/export/<session_id>`       | Download generated JMX file           |
| GET    | `/api/reports/<session_id>`      | Get all reports (vars, corr, asserts) |

---

## How to Get a HAR File

1. Open your browser's Developer Tools (F12)
2. Go to the **Network** tab
3. Perform the user flow you want to convert into a test
4. Right-click in the network panel → **Save all as HAR with content**
5. Use the saved `.har` file with this tool

---

## Example

```bash
# Using the included sample HAR file
python har_to_jmx.py harfile.har out.jmx

# Then open out.jmx in Apache JMeter
```

---

## Troubleshooting

| Issue                                   | Solution                                                                                 |
| --------------------------------------- | ---------------------------------------------------------------------------------------- |
| `No API requests found after filtering` | Your HAR file may only contain static assets. Record a flow with actual API calls.       |
| `ModuleNotFoundError`                   | Make sure you're running from the project root directory and dependencies are installed. |
| Port already in use                     | Use `--port` flag to specify a different port: `python run.py --port 8081`               |
| Browser doesn't open automatically      | Navigate manually to `http://localhost:5000`                                             |

---

## License

See LICENSE file for details.
