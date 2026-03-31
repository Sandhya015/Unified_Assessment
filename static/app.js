/**
 * EV Analytics dashboard — calls same-origin FastAPI routes under /api/v1
 */
const api = (path, opts = {}) =>
  fetch(path, {
    headers: { Accept: "application/json", ...(opts.body ? { "Content-Type": "application/json" } : {}) },
    ...opts,
  });

function showStatus(el, text, isError) {
  if (!el) return;
  el.textContent = text;
  el.classList.add("show", isError ? "err" : "ok");
  el.classList.remove(isError ? "ok" : "err");
}

function hideStatus(el) {
  if (!el) return;
  el.classList.remove("show", "err", "ok");
}

const chartTheme = {
  color: "#8b9cb3",
  grid: "rgba(45, 58, 79, 0.6)",
};

let chartType = null;
let chartMakes = null;
let chartTrendsCount = null;
let chartTrendsRange = null;

function destroyChart(c) {
  if (c) {
    c.destroy();
  }
  return null;
}

async function loadSummary() {
  const box = document.getElementById("summary-status");
  hideStatus(box);
  try {
    const r = await api("/api/v1/vehicles/summary");
    if (!r.ok) throw new Error(await r.text());
    const d = await r.json();

    const stats = document.getElementById("summary-stats");
    stats.innerHTML = `
      <div class="stat"><div class="label">Total vehicles</div><div class="value">${d.total_vehicles.toLocaleString()}</div></div>
      <div class="stat"><div class="label">Avg range (mi)</div><div class="value">${d.average_electric_range}</div></div>
      <div class="stat"><div class="label">CAFV eligible</div><div class="value">${d.cafv_eligible_count.toLocaleString()}</div></div>
      <div class="stat"><div class="label">CAFV ineligible</div><div class="value">${d.cafv_ineligible_count.toLocaleString()}</div></div>
    `;

    chartType = destroyChart(chartType);
    chartType = new Chart(document.getElementById("chart-type"), {
      type: "doughnut",
      data: {
        labels: Object.keys(d.by_vehicle_type),
        datasets: [
          {
            data: Object.values(d.by_vehicle_type),
            backgroundColor: ["#3d9cf0", "#3ecf8e", "#f0b429"],
            borderWidth: 0,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { labels: { color: chartTheme.color } } },
      },
    });

    chartMakes = destroyChart(chartMakes);
    chartMakes = new Chart(document.getElementById("chart-makes"), {
      type: "bar",
      data: {
        labels: d.top_makes.map((x) => x.make),
        datasets: [
          {
            label: "Count",
            data: d.top_makes.map((x) => x.count),
            backgroundColor: "#3d9cf0aa",
            borderColor: "#3d9cf0",
            borderWidth: 1,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        indexAxis: "y",
        scales: {
          x: { ticks: { color: chartTheme.color }, grid: { color: chartTheme.grid } },
          y: { ticks: { color: chartTheme.color }, grid: { display: false } },
        },
        plugins: { legend: { display: false } },
      },
    });

    showStatus(box, "Summary loaded.", false);
  } catch (e) {
    showStatus(box, e.message || String(e), true);
  }
}

async function loadCounty() {
  const box = document.getElementById("county-status");
  hideStatus(box);
  const name = document.getElementById("county-name").value.trim();
  if (!name) {
    showStatus(box, "Enter a county name.", true);
    return;
  }
  const params = new URLSearchParams();
  params.set("page", document.getElementById("county-page").value || "1");
  params.set("page_size", document.getElementById("county-size").value || "20");
  const y = document.getElementById("county-year").value;
  if (y) params.set("model_year", y);
  params.set("sort_by", document.getElementById("county-sort").value);
  params.set("sort_order", "desc");

  try {
    const r = await api(`/api/v1/vehicles/county/${encodeURIComponent(name)}?${params}`);
    if (!r.ok) throw new Error(await r.text());
    const d = await r.json();
    const head = document.getElementById("county-head");
    const body = document.getElementById("county-body");
    head.innerHTML =
      "<tr><th>Make</th><th>Model</th><th>Year</th><th>Type</th><th>Range</th><th>City</th></tr>";
    body.innerHTML = d.items
      .map((v) => {
        const et = v.electric_vehicle_type || "";
        const etShort = et.length > 32 ? et.slice(0, 32) + "…" : et;
        return `<tr><td>${esc(v.make)}</td><td>${esc(v.model)}</td><td>${v.model_year ?? ""}</td><td>${esc(etShort)}</td><td>${v.electric_range ?? ""}</td><td>${esc(v.city)}</td></tr>`;
      })
      .join("");
    document.getElementById("county-meta").textContent = `Total in county (with filters): ${d.total} · page ${d.page} of ${Math.max(1, Math.ceil(d.total / d.page_size))}`;
    showStatus(box, `Loaded ${d.items.length} rows.`, false);
  } catch (e) {
    showStatus(box, e.message || String(e), true);
  }
}

async function loadMake() {
  const box = document.getElementById("make-status");
  hideStatus(box);
  const make = document.getElementById("make-name").value.trim();
  if (!make) {
    showStatus(box, "Enter a make.", true);
    return;
  }
  try {
    const r = await api(`/api/v1/vehicles/make/${encodeURIComponent(make)}/models`);
    if (!r.ok) throw new Error(await r.text());
    const d = await r.json();
    document.getElementById("make-popular").textContent = `Most popular: ${d.most_popular_model} (${d.most_popular_count.toLocaleString()} vehicles)`;
    document.getElementById("make-body").innerHTML = d.models
      .map(
        (m) =>
          `<tr><td>${esc(m.model)}</td><td>${m.count.toLocaleString()}</td><td>${m.average_electric_range}</td></tr>`
      )
      .join("");
    showStatus(box, "Loaded model breakdown.", false);
  } catch (e) {
    document.getElementById("make-body").innerHTML = "";
    document.getElementById("make-popular").textContent = "";
    showStatus(box, e.message || String(e), true);
  }
}

async function runAnalyze() {
  const box = document.getElementById("analyze-status");
  hideStatus(box);
  let body;
  try {
    body = JSON.parse(document.getElementById("analyze-json").value);
  } catch (e) {
    showStatus(box, "Invalid JSON: " + e.message, true);
    return;
  }
  try {
    const r = await api("/api/v1/vehicles/analyze", { method: "POST", body: JSON.stringify(body) });
    if (!r.ok) throw new Error(await r.text());
    const d = await r.json();
    document.getElementById("analyze-body").innerHTML = d.results
      .map(
        (row) =>
          `<tr><td>${esc(String(row.group_key))}</td><td>${row.count.toLocaleString()}</td><td>${row.average_electric_range}</td><td>${esc(row.most_common_make)} / ${esc(row.most_common_model)}</td><td>${row.most_common_count.toLocaleString()}</td></tr>`
      )
      .join("");
    showStatus(box, `Grouped by ${d.group_by}: ${d.results.length} groups.`, false);
  } catch (e) {
    showStatus(box, e.message || String(e), true);
  }
}

async function loadTrends() {
  const box = document.getElementById("trends-status");
  hideStatus(box);
  try {
    const r = await api("/api/v1/vehicles/trends");
    if (!r.ok) throw new Error(await r.text());
    const d = await r.json();
    const years = d.by_model_year.map((x) => x.model_year);
    const counts = d.by_model_year.map((x) => x.vehicle_count);
    const ranges = d.by_model_year.map((x) => x.average_electric_range);

    chartTrendsCount = destroyChart(chartTrendsCount);
    chartTrendsCount = new Chart(document.getElementById("chart-trends-count"), {
      type: "line",
      data: {
        labels: years,
        datasets: [
          {
            label: "Vehicles",
            data: counts,
            borderColor: "#3d9cf0",
            backgroundColor: "rgba(61, 156, 240, 0.15)",
            fill: true,
            tension: 0.2,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: {
          x: { ticks: { color: chartTheme.color }, grid: { color: chartTheme.grid } },
          y: { ticks: { color: chartTheme.color }, grid: { color: chartTheme.grid } },
        },
        plugins: { legend: { labels: { color: chartTheme.color } } },
      },
    });

    chartTrendsRange = destroyChart(chartTrendsRange);
    chartTrendsRange = new Chart(document.getElementById("chart-trends-range"), {
      type: "bar",
      data: {
        labels: years,
        datasets: [
          {
            label: "Avg range",
            data: ranges,
            backgroundColor: "#3ecf8e88",
            borderColor: "#3ecf8e",
            borderWidth: 1,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: {
          x: { ticks: { color: chartTheme.color, maxRotation: 60 }, grid: { color: chartTheme.grid } },
          y: { ticks: { color: chartTheme.color }, grid: { color: chartTheme.grid } },
        },
        plugins: { legend: { labels: { color: chartTheme.color } } },
      },
    });

    showStatus(box, `Loaded ${d.by_model_year.length} model years.`, false);
  } catch (e) {
    showStatus(box, e.message || String(e), true);
  }
}

function esc(s) {
  if (s == null) return "";
  const t = String(s);
  return t.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

const DEFAULT_ANALYZE = `{
  "filters": {
    "makes": ["TESLA", "CHEVROLET"],
    "model_years": { "start": 2020, "end": 2024 },
    "min_electric_range": 100
  },
  "group_by": "county"
}`;

document.addEventListener("DOMContentLoaded", () => {
  loadSummary();

  document.getElementById("btn-county").addEventListener("click", loadCounty);
  document.getElementById("btn-make").addEventListener("click", loadMake);
  document.getElementById("btn-analyze").addEventListener("click", runAnalyze);
  document.getElementById("btn-trends").addEventListener("click", loadTrends);
  document.getElementById("btn-analyze-reset").addEventListener("click", () => {
    document.getElementById("analyze-json").value = DEFAULT_ANALYZE.trim();
  });
});
