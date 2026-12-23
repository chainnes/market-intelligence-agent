const API_BASE = window.MIA_API_BASE || "";

const state = {
  competitors: [],
  briefs: [],
};

function api(path, options) {
  return fetch(`${API_BASE}${path}`, options).then(async (response) => {
    if (!response.ok) {
      const detail = await response.text();
      throw new Error(detail || `Request failed: ${response.status}`);
    }
    return response.json();
  });
}

function setStatus(message) {
  document.getElementById("status-line").textContent = message;
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function competitorName(id) {
  const match = state.competitors.find((item) => item.id === id);
  return match ? match.name : id || "Market";
}

function showView(name) {
  document.querySelectorAll(".tab").forEach((tab) => {
    tab.classList.toggle("is-active", tab.dataset.view === name);
  });
  document.querySelectorAll(".view").forEach((view) => {
    view.classList.toggle("is-active", view.id === `view-${name}`);
  });
}

async function loadOverview() {
  const [stats, competitors] = await Promise.all([
    api("/api/stats"),
    api("/api/competitors"),
  ]);
  state.competitors = competitors.items || [];
  document.getElementById("mode-pill").textContent = `Mode: ${stats.analysis_mode}`;

  const counts = stats.counts || {};
  document.getElementById("stat-grid").innerHTML = [
    ["Signals", counts.signals],
    ["Briefs", counts.briefs],
    ["Alerts", counts.alerts],
    ["High priority", counts.high_priority_alerts],
    ["Competitors", counts.competitors],
  ]
    .map(
      ([label, value]) =>
        `<article class="stat"><span>${escapeHtml(label)}</span><strong>${escapeHtml(value ?? 0)}</strong></article>`
    )
    .join("");

  const run = stats.latest_run;
  document.getElementById("latest-run").innerHTML = run
    ? `<p><strong>${escapeHtml(run.status)}</strong> · ${escapeHtml(run.analysis_mode)}</p>
       <p class="muted">${escapeHtml(run.started_at || "")}</p>
       <p>${escapeHtml(run.notes || "Sample pipeline run.")}</p>`
    : `<p class="muted">No pipeline run yet.</p>`;

  document.getElementById("competitor-list").innerHTML = state.competitors
    .map(
      (item) =>
        `<li><strong>${escapeHtml(item.name)}</strong><br><span class="muted">${escapeHtml(item.sector)}</span></li>`
    )
    .join("");

  fillCompetitorSelects();
}

function fillCompetitorSelects() {
  const options = ['<option value="">All competitors</option>']
    .concat(
      state.competitors.map(
        (item) => `<option value="${escapeHtml(item.id)}">${escapeHtml(item.name)}</option>`
      )
    )
    .join("");
  document.getElementById("brief-filter").innerHTML =
    '<option value="">All briefs</option>' +
    state.competitors
      .map((item) => `<option value="${escapeHtml(item.id)}">${escapeHtml(item.name)}</option>`)
      .join("");
  document.getElementById("signal-competitor").innerHTML = options;
}

async function loadBriefs() {
  const competitorId = document.getElementById("brief-filter").value;
  const query = competitorId ? `?competitor_id=${encodeURIComponent(competitorId)}` : "";
  const payload = await api(`/api/briefs${query}`);
  state.briefs = payload.items || [];
  const list = document.getElementById("brief-list");
  if (!state.briefs.length) {
    list.innerHTML = `<p class="muted">No briefs yet. Run the pipeline to generate sample briefs.</p>`;
    return;
  }
  list.innerHTML = state.briefs
    .map(
      (brief) => `
        <button class="card" type="button" data-brief-id="${escapeHtml(brief.id)}">
          <strong>${escapeHtml(brief.title)}</strong>
          <p class="muted">${escapeHtml(brief.headline || "")}</p>
        </button>`
    )
    .join("");
}

async function openBrief(briefId) {
  const payload = await api(`/api/briefs/${encodeURIComponent(briefId)}`);
  const brief = payload.brief;
  document.querySelectorAll("#brief-list .card").forEach((card) => {
    card.classList.toggle("is-active", card.dataset.briefId === briefId);
  });
  const signals = (payload.signals || [])
    .map(
      (signal) =>
        `<li><strong>${escapeHtml(signal.title)}</strong><br><span class="muted">${escapeHtml(signal.signal_type)} · ${escapeHtml(signal.sentiment)} · ${escapeHtml(signal.importance)}</span></li>`
    )
    .join("");
  const actions = String(brief.recommended_actions || "")
    .split(/(?=\d+\.\s)/)
    .map((item) => item.replace(/^\d+\.\s*/, "").trim())
    .filter(Boolean)
    .map((item) => `<li>${escapeHtml(item)}</li>`)
    .join("");
  document.getElementById("brief-detail").innerHTML = `
    <p class="eyebrow">${escapeHtml(competitorName(brief.competitor_id))}</p>
    <h2>${escapeHtml(brief.title)}</h2>
    <p>${escapeHtml(brief.headline || "")}</p>
    <p>${escapeHtml(brief.summary || "")}</p>
    <h3>Implications</h3>
    <p>${escapeHtml(brief.implications || "")}</p>
    <h3>Recommended actions</h3>
    <ol class="action-list">${actions}</ol>
    <h3>Supporting signals</h3>
    <ul class="plain-list">${signals}</ul>
  `;
}

async function loadSignals() {
  const params = new URLSearchParams();
  const q = document.getElementById("signal-search").value.trim();
  const competitorId = document.getElementById("signal-competitor").value;
  const signalType = document.getElementById("signal-type").value;
  if (q) params.set("q", q);
  if (competitorId) params.set("competitor_id", competitorId);
  if (signalType) params.set("signal_type", signalType);
  const payload = await api(`/api/signals?${params.toString()}`);
  const rows = payload.items || [];
  document.getElementById("signal-table").innerHTML = rows
    .map(
      (signal) => `
        <tr>
          <td data-label="Importance">${escapeHtml(signal.importance)}</td>
          <td data-label="Type">${escapeHtml(signal.signal_type)}</td>
          <td data-label="Sentiment">${escapeHtml(signal.sentiment)}</td>
          <td data-label="Headline">${escapeHtml(signal.title)}</td>
          <td data-label="Competitor">${escapeHtml(competitorName(signal.competitor_id))}</td>
        </tr>`
    )
    .join("");
}

async function loadAlerts() {
  const severity = document.getElementById("alert-severity").value;
  const query = severity ? `?severity=${encodeURIComponent(severity)}` : "";
  const payload = await api(`/api/alerts${query}`);
  const items = payload.items || [];
  document.getElementById("alert-list").innerHTML = items.length
    ? items
        .map(
          (alert) => `
            <article class="panel">
              <span class="severity ${escapeHtml(alert.severity)}">${escapeHtml(alert.severity)}</span>
              <h3>${escapeHtml(alert.title)}</h3>
              <p>${escapeHtml(alert.body || "")}</p>
            </article>`
        )
        .join("")
    : `<p class="muted">No alerts for this filter.</p>`;
}

async function refreshAll() {
  await loadOverview();
  await Promise.all([loadBriefs(), loadSignals(), loadAlerts()]);
}

document.querySelectorAll(".tab").forEach((tab) => {
  tab.addEventListener("click", () => showView(tab.dataset.view));
});

document.getElementById("brief-list").addEventListener("click", (event) => {
  const card = event.target.closest("[data-brief-id]");
  if (card) {
    openBrief(card.dataset.briefId).catch((error) => setStatus(error.message));
  }
});

document.getElementById("brief-filter").addEventListener("change", () => {
  loadBriefs().catch((error) => setStatus(error.message));
});
document.getElementById("signal-search").addEventListener("input", () => {
  loadSignals().catch((error) => setStatus(error.message));
});
document.getElementById("signal-competitor").addEventListener("change", () => {
  loadSignals().catch((error) => setStatus(error.message));
});
document.getElementById("signal-type").addEventListener("change", () => {
  loadSignals().catch((error) => setStatus(error.message));
});
document.getElementById("alert-severity").addEventListener("change", () => {
  loadAlerts().catch((error) => setStatus(error.message));
});

document.getElementById("run-pipeline").addEventListener("click", async () => {
  const button = document.getElementById("run-pipeline");
  button.disabled = true;
  setStatus("Running sample pipeline…");
  try {
    const result = await api("/api/pipeline/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ mode: "offline" }),
    });
    const run = result.run || {};
    setStatus(
      `Pipeline ${run.status}: ${run.signals_collected} signals, ${run.briefs_created} briefs, ${run.alerts_created} alerts.`
    );
    await refreshAll();
  } catch (error) {
    setStatus(error.message);
  } finally {
    button.disabled = false;
  }
});

refreshAll().catch((error) => setStatus(error.message));
