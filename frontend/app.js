/**
 * HAR to JMX Converter - Frontend Application
 */

const API_BASE = window.location.origin;
let state = {
  sessionId: null,
  apis: [],
  variables: {},
  correlations: [],
  assertions: [],
  activeTab: "apis",
};

// ---------------------------------------------------------------------------
// Initialization
// ---------------------------------------------------------------------------

document.addEventListener("DOMContentLoaded", () => {
  renderUpload();
});

// ---------------------------------------------------------------------------
// Upload View
// ---------------------------------------------------------------------------

function renderUpload() {
  const app = document.getElementById("app");
  app.innerHTML = `
    <div class="upload-zone" id="dropzone" onclick="document.getElementById('fileInput').click()">
      <h2>Upload HAR File</h2>
      <p>Drag & drop a .har file here, or click to browse</p>
      <input type="file" id="fileInput" accept=".har" style="display:none" onchange="handleFile(this.files[0])">
    </div>
  `;

  const dropzone = document.getElementById("dropzone");
  dropzone.addEventListener("dragover", (e) => {
    e.preventDefault();
    dropzone.classList.add("dragover");
  });
  dropzone.addEventListener("dragleave", () => {
    dropzone.classList.remove("dragover");
  });
  dropzone.addEventListener("drop", (e) => {
    e.preventDefault();
    dropzone.classList.remove("dragover");
    const file = e.dataTransfer.files[0];
    if (file) handleFile(file);
  });
}

async function handleFile(file) {
  if (!file || !file.name.endsWith(".har")) {
    alert("Please select a valid .har file");
    return;
  }

  const app = document.getElementById("app");
  app.innerHTML = `<div class="loading">Processing HAR file...</div>`;

  const formData = new FormData();
  formData.append("file", file);

  try {
    const res = await fetch(`${API_BASE}/api/upload`, { method: "POST", body: formData });
    const data = await res.json();

    if (!res.ok) {
      app.innerHTML = `<div class="card"><p style="color:var(--accent)">${data.error}</p></div>`;
      return;
    }

    state.sessionId = data.session_id;
    state.apis = data.apis;
    state.variables = data.variables;
    state.correlations = data.correlations;
    state.assertions = data.assertions;

    document.getElementById("header-actions").style.display = "block";
    renderDashboard();
  } catch (err) {
    app.innerHTML = `<div class="card"><p style="color:var(--accent)">Error: ${err.message}</p></div>`;
  }
}


// ---------------------------------------------------------------------------
// Dashboard View
// ---------------------------------------------------------------------------

function renderDashboard() {
  const app = document.getElementById("app");
  app.innerHTML = `
    <div class="stats">
      <div class="stat-card"><div class="number">${state.apis.length}</div><div class="label">API Requests</div></div>
      <div class="stat-card"><div class="number">${Object.keys(state.variables).length}</div><div class="label">Variables (UDV)</div></div>
      <div class="stat-card"><div class="number">${state.correlations.length}</div><div class="label">Correlations</div></div>
      <div class="stat-card"><div class="number">${state.assertions.reduce((s, a) => s + a.assertions.length, 0)}</div><div class="label">Assertions</div></div>
    </div>
    <div class="tabs">
      <div class="tab ${state.activeTab === 'apis' ? 'active' : ''}" onclick="switchTab('apis')">API Requests</div>
      <div class="tab ${state.activeTab === 'variables' ? 'active' : ''}" onclick="switchTab('variables')">Variables</div>
      <div class="tab ${state.activeTab === 'correlations' ? 'active' : ''}" onclick="switchTab('correlations')">Correlations</div>
      <div class="tab ${state.activeTab === 'assertions' ? 'active' : ''}" onclick="switchTab('assertions')">Assertions</div>
      <div class="tab ${state.activeTab === 'preview' ? 'active' : ''}" onclick="switchTab('preview')">JMX Preview</div>
    </div>
    <div id="panel-content"></div>
  `;
  renderPanel();
}

function switchTab(tab) {
  state.activeTab = tab;
  document.querySelectorAll(".tab").forEach((t) => t.classList.remove("active"));
  document.querySelector(`.tab:nth-child(${["apis", "variables", "correlations", "assertions", "preview"].indexOf(tab) + 1})`).classList.add("active");
  renderPanel();
}

function renderPanel() {
  const panel = document.getElementById("panel-content");
  switch (state.activeTab) {
    case "apis": renderApisPanel(panel); break;
    case "variables": renderVariablesPanel(panel); break;
    case "correlations": renderCorrelationsPanel(panel); break;
    case "assertions": renderAssertionsPanel(panel); break;
    case "preview": renderPreviewPanel(panel); break;
  }
}

// ---------------------------------------------------------------------------
// API Requests Panel
// ---------------------------------------------------------------------------

function renderApisPanel(container) {
  let html = "";
  for (const api of state.apis) {
    const badgeClass = `badge-${api.method.toLowerCase()}`;
    html += `
      <div class="card">
        <div class="card-header">
          <div>
            <span class="badge ${badgeClass}">${api.method}</span>
            <span class="card-title" style="margin-left:8px">${api.path}</span>
          </div>
          <span class="mono" style="color:var(--text-dim)">${api.domain}</span>
        </div>
        <div style="font-size:.8rem;color:var(--text-dim);margin-bottom:4px">${api.url}</div>
        ${api.headers.length ? `<details><summary style="cursor:pointer;font-size:.8rem;color:var(--text-dim)">Headers (${api.headers.length})</summary><table>${api.headers.map(h => `<tr><td class="mono">${h.name}</td><td class="truncate">${escHtml(h.value)}</td></tr>`).join("")}</table></details>` : ""}
        ${api.query_params.length ? `<details><summary style="cursor:pointer;font-size:.8rem;color:var(--text-dim)">Query Params (${api.query_params.length})</summary><table>${api.query_params.map(p => `<tr><td class="mono">${p.name}</td><td>${escHtml(p.value)}</td></tr>`).join("")}</table></details>` : ""}
        ${api.body ? `<details><summary style="cursor:pointer;font-size:.8rem;color:var(--text-dim)">Body</summary><pre class="mono" style="margin-top:4px;white-space:pre-wrap;max-height:150px;overflow:auto">${escHtml(api.body)}</pre></details>` : ""}
      </div>
    `;
  }
  container.innerHTML = html || `<p style="color:var(--text-dim)">No API requests found.</p>`;
}

// ---------------------------------------------------------------------------
// Variables Panel
// ---------------------------------------------------------------------------

function renderVariablesPanel(container) {
  const vars = Object.entries(state.variables);
  let html = `
    <div class="card">
      <div class="card-header">
        <span class="card-title">User Defined Variables (Static)</span>
        <button class="btn btn-sm btn-secondary" onclick="addVariable()">+ Add Variable</button>
      </div>
      <table>
        <thead><tr><th>Variable Name</th><th>Value</th><th>Actions</th></tr></thead>
        <tbody>
  `;
  for (const [name, value] of vars) {
    html += `
      <tr>
        <td><input type="text" value="${escAttr(name)}" onchange="renameVariable('${escAttr(name)}', this.value)"></td>
        <td><input type="text" value="${escAttr(value)}" onchange="updateVariableValue('${escAttr(name)}', this.value)"></td>
        <td><button class="btn btn-sm btn-danger" onclick="deleteVariable('${escAttr(name)}')">Remove</button></td>
      </tr>
    `;
  }
  html += `</tbody></table></div>`;
  container.innerHTML = html;
}

function addVariable() {
  const name = prompt("Variable name (UPPER_SNAKE_CASE):");
  if (!name) return;
  const value = prompt("Variable value:");
  if (value === null) return;
  state.variables[name.toUpperCase().replace(/[^A-Z0-9]+/g, "_")] = value;
  saveVariables();
}

function renameVariable(oldName, newName) {
  newName = newName.toUpperCase().replace(/[^A-Z0-9]+/g, "_");
  if (newName === oldName) return;
  const value = state.variables[oldName];
  delete state.variables[oldName];
  state.variables[newName] = value;
  saveVariables();
}

function updateVariableValue(name, value) {
  state.variables[name] = value;
  saveVariables();
}

function deleteVariable(name) {
  delete state.variables[name];
  saveVariables();
}

async function saveVariables() {
  await fetch(`${API_BASE}/api/variables/${state.sessionId}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ variables: state.variables }),
  });
  renderPanel();
}


// ---------------------------------------------------------------------------
// Correlations Panel
// ---------------------------------------------------------------------------

function renderCorrelationsPanel(container) {
  if (!state.correlations.length) {
    container.innerHTML = `<div class="card"><p style="color:var(--text-dim)">No correlations detected. Correlations require response bodies in the HAR file.</p></div>`;
    return;
  }

  let html = `
    <div class="card">
      <div class="card-header">
        <span class="card-title">API Correlations (Dynamic Runtime Values)</span>
      </div>
      <p style="font-size:.8rem;color:var(--text-dim);margin-bottom:12px">
        These values are extracted from API responses and injected into subsequent requests at runtime.
      </p>
      <table>
        <thead><tr><th>Variable</th><th>Source API</th><th>JSON Path</th><th>Target API</th><th>Used In</th><th>Actions</th></tr></thead>
        <tbody>
  `;

  for (let i = 0; i < state.correlations.length; i++) {
    const c = state.correlations[i];
    const srcBadge = `badge-${c.source_method.toLowerCase()}`;
    const tgtBadge = `badge-${c.target_method.toLowerCase()}`;
    html += `
      <tr>
        <td><input type="text" value="${escAttr(c.variable_name)}" onchange="renameCorrelation(${i}, this.value)" style="width:140px"></td>
        <td><span class="badge ${srcBadge}">${c.source_method}</span> <span class="mono truncate" style="display:inline-block;max-width:150px">${getPathFromUrl(c.source_url)}</span></td>
        <td class="mono">${escHtml(c.json_path)}</td>
        <td><span class="badge ${tgtBadge}">${c.target_method}</span> <span class="mono truncate" style="display:inline-block;max-width:150px">${getPathFromUrl(c.target_url)}</span></td>
        <td class="mono">${c.target_locations.map(l => l.location).join(", ")}</td>
        <td><button class="btn btn-sm btn-danger" onclick="deleteCorrelation(${i})">Remove</button></td>
      </tr>
    `;
  }
  html += `</tbody></table></div>`;
  container.innerHTML = html;
}

function renameCorrelation(index, newName) {
  newName = newName.toUpperCase().replace(/[^A-Z0-9]+/g, "_");
  state.correlations[index].variable_name = newName;
  saveCorrelations();
}

function deleteCorrelation(index) {
  state.correlations.splice(index, 1);
  saveCorrelations();
}

async function saveCorrelations() {
  await fetch(`${API_BASE}/api/correlations/${state.sessionId}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ correlations: state.correlations }),
  });
  renderPanel();
}

// ---------------------------------------------------------------------------
// Assertions Panel
// ---------------------------------------------------------------------------

function renderAssertionsPanel(container) {
  let html = "";
  for (const group of state.assertions) {
    const api = state.apis[group.request_index];
    if (!api) continue;
    const badgeClass = `badge-${api.method.toLowerCase()}`;

    html += `
      <div class="card">
        <div class="card-header">
          <div><span class="badge ${badgeClass}">${api.method}</span> <span class="card-title" style="margin-left:8px">${api.path}</span></div>
          <button class="btn btn-sm btn-secondary" onclick="addAssertion(${group.request_index})">+ Add</button>
        </div>
        <table>
          <thead><tr><th>Type</th><th>Config</th><th>Enabled</th><th>Actions</th></tr></thead>
          <tbody>
    `;

    for (let j = 0; j < group.assertions.length; j++) {
      const a = group.assertions[j];
      let config = "";
      if (a.type === "response_code") config = `Status = ${a.value}`;
      else if (a.type === "json_path") config = `${a.path} = ${a.expected}`;
      else if (a.type === "duration") config = `<= ${a.threshold_ms}ms`;

      html += `
        <tr>
          <td>${a.type.replace("_", " ")}</td>
          <td class="mono">${escHtml(config)}</td>
          <td>
            <label class="toggle">
              <input type="checkbox" ${a.enabled ? "checked" : ""} onchange="toggleAssertion(${group.request_index}, ${j}, this.checked)">
              <span class="slider"></span>
            </label>
          </td>
          <td><button class="btn btn-sm btn-danger" onclick="deleteAssertion(${group.request_index}, ${j})">Remove</button></td>
        </tr>
      `;
    }
    html += `</tbody></table></div>`;
  }
  container.innerHTML = html || `<p style="color:var(--text-dim)">No assertions generated.</p>`;
}

function addAssertion(requestIndex) {
  const type = prompt("Assertion type (response_code, json_path, duration):");
  if (!type) return;

  let assertion = { id: `custom_${Date.now()}`, type, enabled: true };
  if (type === "response_code") {
    assertion.value = prompt("Expected status code:", "200") || "200";
  } else if (type === "json_path") {
    assertion.path = prompt("JSON path (e.g. $.status):", "$.status") || "$.status";
    assertion.expected = prompt("Expected value:", "success") || "success";
  } else if (type === "duration") {
    assertion.threshold_ms = parseInt(prompt("Max duration (ms):", "2000") || "2000", 10);
  } else {
    alert("Unknown assertion type");
    return;
  }

  const group = state.assertions.find((g) => g.request_index === requestIndex);
  if (group) {
    group.assertions.push(assertion);
    saveAssertions();
  }
}

function toggleAssertion(requestIndex, assertionIndex, enabled) {
  const group = state.assertions.find((g) => g.request_index === requestIndex);
  if (group) {
    group.assertions[assertionIndex].enabled = enabled;
    saveAssertions();
  }
}

function deleteAssertion(requestIndex, assertionIndex) {
  const group = state.assertions.find((g) => g.request_index === requestIndex);
  if (group) {
    group.assertions.splice(assertionIndex, 1);
    saveAssertions();
  }
}

async function saveAssertions() {
  await fetch(`${API_BASE}/api/assertions/${state.sessionId}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ assertions: state.assertions }),
  });
  renderPanel();
}


// ---------------------------------------------------------------------------
// Preview Panel
// ---------------------------------------------------------------------------

async function renderPreviewPanel(container) {
  container.innerHTML = `<div class="loading">Generating JMX preview...</div>`;

  try {
    const res = await fetch(`${API_BASE}/api/preview/${state.sessionId}`);
    const data = await res.json();
    if (!res.ok) {
      container.innerHTML = `<div class="card"><p style="color:var(--accent)">${data.error}</p></div>`;
      return;
    }
    container.innerHTML = `
      <div class="card">
        <div class="card-header">
          <span class="card-title">Generated JMX (Preview)</span>
          <button class="btn btn-sm btn-secondary" onclick="copyPreview()">Copy to Clipboard</button>
        </div>
      </div>
      <div class="preview-box" id="jmx-preview">${escHtml(data.jmx)}</div>
    `;
  } catch (err) {
    container.innerHTML = `<div class="card"><p style="color:var(--accent)">Error: ${err.message}</p></div>`;
  }
}

function copyPreview() {
  const text = document.getElementById("jmx-preview").textContent;
  navigator.clipboard.writeText(text).then(() => alert("Copied to clipboard!"));
}

// ---------------------------------------------------------------------------
// Export
// ---------------------------------------------------------------------------

async function exportJmx() {
  if (!state.sessionId) return;
  window.location.href = `${API_BASE}/api/export/${state.sessionId}`;
}

// ---------------------------------------------------------------------------
// Utilities
// ---------------------------------------------------------------------------

function escHtml(str) {
  if (!str) return "";
  return str.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

function escAttr(str) {
  if (!str) return "";
  return str.replace(/&/g, "&amp;").replace(/"/g, "&quot;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

function getPathFromUrl(url) {
  try {
    return new URL(url).pathname;
  } catch {
    return url;
  }
}
