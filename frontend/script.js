/* ================= Helpers ================= */
const $ = (id) => document.getElementById(id);

async function api(path, options) {
  const res = await fetch(path, options);
  return res.json();
}
const fmtNum = (n) => Number(n).toLocaleString("en-IN");
const fmtMoney = (n) => "₹" + Math.round(Number(n)).toLocaleString("en-IN");

function el(tag, text, cls) {
  const e = document.createElement(tag);
  if (text !== undefined && text !== null) e.textContent = text;
  if (cls) e.className = cls;
  return e;
}

function renderTable(table, columns, rows, sort) {
  table.innerHTML = "";
  const thead = el("thead");
  const tr = el("tr");
  columns.forEach((c) => {
    const th = el("th", c);
    if (sort) {
      th.classList.add("sortable");
      if (sort.col === c) th.textContent = c + (sort.dir === "desc" ? " ▼" : " ▲");
      th.addEventListener("click", () => sort.onClick(c));
    }
    tr.appendChild(th);
  });
  thead.appendChild(tr);
  table.appendChild(thead);

  const tbody = el("tbody");
  if (rows.length === 0) {
    const r = el("tr");
    const td = el("td", "No records found.");
    td.colSpan = columns.length;
    r.appendChild(td);
    tbody.appendChild(r);
  }
  rows.forEach((row) => {
    const r = el("tr");
    row.forEach((v) => r.appendChild(el("td", v === null ? "NULL" : v)));
    tbody.appendChild(r);
  });
  table.appendChild(tbody);
}

/* ================= Charts ================= */
const charts = {};
const PALETTE = ["#4f46e5", "#06b6d4", "#10b981", "#f59e0b", "#ef4444",
                 "#8b5cf6", "#ec4899", "#14b8a6", "#f97316", "#64748b"];

function drawChart(id, type, labels, values, label, horizontal) {
  if (charts[id]) { charts[id].destroy(); delete charts[id]; }
  const style = getComputedStyle(document.documentElement);
  const textColor = style.getPropertyValue("--text").trim();
  const gridColor = style.getPropertyValue("--border").trim();
  Chart.defaults.color = textColor;

  const circular = type === "pie" || type === "doughnut";
  const colors = labels.map((_, i) => PALETTE[i % PALETTE.length]);

  charts[id] = new Chart($(id), {
    type: type,
    data: {
      labels: labels,
      datasets: [{
        label: label,
        data: values,
        backgroundColor: type === "line" ? "rgba(79,70,229,0.15)" : colors,
        borderColor: type === "line" ? "#4f46e5" : colors,
        borderWidth: type === "line" ? 2 : 1,
        fill: type === "line",
        tension: 0.3,
      }],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      indexAxis: horizontal ? "y" : "x",
      plugins: { legend: { display: circular } },
      scales: circular ? {} : {
        x: { grid: { color: gridColor } },
        y: { grid: { color: gridColor }, beginAtZero: true },
      },
    },
  });
}

/* ================= Router ================= */
const PAGES = ["dashboard", "ask", "records", "history", "schema"];

function showPage() {
  let page = location.hash.replace("#", "") || "dashboard";
  if (!PAGES.includes(page)) page = "dashboard";
  PAGES.forEach((p) => $("page-" + p).classList.toggle("hidden", p !== page));
  document.querySelectorAll(".sidebar a").forEach((a) =>
    a.classList.toggle("active", a.dataset.page === page));

  if (page === "dashboard") loadDashboard();
  if (page === "records") loadRecordsTabs();
  if (page === "history") loadHistoryPage();
  if (page === "schema") loadSchemaPage();
  if (page === "ask") drawAskChart();
  window.scrollTo(0, 0);
}
window.addEventListener("hashchange", showPage);

/* ================= Dashboard ================= */
async function loadDashboard() {
  const errBox = $("dashError");
  try {
    const d = await api("/api/dashboard");
    if (d.error) throw new Error(d.error);
    errBox.classList.add("hidden");

    $("kpiCustomers").textContent = fmtNum(d.kpi.customers);
    $("kpiOrders").textContent = fmtNum(d.kpi.orders);
    $("kpiProducts").textContent = fmtNum(d.kpi.products);
    $("kpiEmployees").textContent = fmtNum(d.kpi.employees);
    $("kpiRevenue").textContent = fmtMoney(d.kpi.revenue);

    const L = (rows) => rows.map((r) => r[0]);
    const V = (rows) => rows.map((r) => r[1]);
    drawChart("chMonthly", "line", L(d.monthly), V(d.monthly), "Revenue (₹)");
    drawChart("chCategory", "bar", L(d.category), V(d.category), "Sales (₹)");
    drawChart("chStatus", "doughnut", L(d.status), V(d.status), "Orders");
    drawChart("chTopCust", "bar", L(d.top_customers), V(d.top_customers), "Spent (₹)", true);
    drawChart("chPay", "pie", L(d.payments), V(d.payments), "Payments");
    drawChart("chSalary", "bar", L(d.salary), V(d.salary), "Average salary (₹)");
  } catch (e) {
    errBox.textContent = "Dashboard needs the business_db database. Run seed_db.py and set DB_NAME=business_db in backend/.env, then restart the server. (" + e.message + ")";
    errBox.classList.remove("hidden");
  }
}

/* ================= Ask AI ================= */
const questionEl = $("question");
const askBtn = $("askBtn");
const statusEl = $("status");
const outputEl = $("output");
const sqlBox = $("sqlBox");
const explanationEl = $("explanation");
const badgesEl = $("badges");
const chartCard = $("chartCard");
const chartTypeEl = $("chartType");
const followUpEl = $("followUp");

let lastResult = null;
let lastQuestion = "";
let lastSql = "";

function showStatus(text, type) {
  statusEl.innerHTML = "";
  if (!text) return;
  statusEl.appendChild(el("div", text, "msg " + type));
}

function addBadge(text) {
  badgesEl.appendChild(el("span", text, "badge"));
}

function findChartColumns(columns, rows, sql) {
  if (columns.length < 2 || rows.length < 2 || rows.length > 30) return null;
  if (!/\b(group\s+by|sum\s*\(|avg\s*\(|count\s*\(|max\s*\(|min\s*\()/i.test(sql || "")) return null;

  const isNumeric = (c) => rows.every((r) => r[c] !== null && r[c] !== "" && !isNaN(Number(r[c])));
  const isIdColumn = (c) => /(^id$|_id$)/i.test(columns[c]);

  let labelIdx = -1;
  for (let c = 0; c < columns.length; c++) {
    if (!isNumeric(c)) { labelIdx = c; break; }
  }
  if (labelIdx === -1) return null;

  for (let c = 0; c < columns.length; c++) {
    if (c !== labelIdx && isNumeric(c) && !isIdColumn(c)) return { labelIdx, valueIdx: c };
  }
  return null;
}

function drawAskChart() {
  if (!lastResult) return;
  const cols = findChartColumns(lastResult.columns, lastResult.rows, lastResult.sql);
  if (!cols) {
    if (charts["chartCanvas"]) { charts["chartCanvas"].destroy(); delete charts["chartCanvas"]; }
    chartCard.classList.add("hidden");
    return;
  }
  chartCard.classList.remove("hidden");
  drawChart("chartCanvas", chartTypeEl.value,
    lastResult.rows.map((r) => String(r[cols.labelIdx])),
    lastResult.rows.map((r) => Number(r[cols.valueIdx])),
    lastResult.columns[cols.valueIdx]);
}
chartTypeEl.addEventListener("change", drawAskChart);

async function ask() {
  const question = questionEl.value.trim();
  if (!question) { showStatus("Please type a question first.", "error"); return; }

  askBtn.disabled = true;
  showStatus("Thinking... generating SQL and running it.", "loading");
  outputEl.classList.add("hidden");

  try {
    const data = await api("/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        question,
        previous_question: followUpEl.checked ? lastQuestion : "",
        previous_sql: followUpEl.checked ? lastSql : "",
      }),
    });

    if (!data.success) {
      lastResult = null;
      showStatus(data.error || "Something went wrong.", "error");
      if (data.sql) {
        sqlBox.textContent = data.sql;
        explanationEl.textContent = "";
        badgesEl.innerHTML = "";
        $("resultTable").innerHTML = "";
        chartCard.classList.add("hidden");
        outputEl.classList.remove("hidden");
      }
    } else {
      lastResult = data;
      lastQuestion = question;
      lastSql = data.sql;
      showStatus("");
      sqlBox.textContent = data.sql;
      explanationEl.textContent = data.explanation;
      badgesEl.innerHTML = "";
      addBadge(data.row_count + (data.row_count === 1 ? " row" : " rows"));
      addBadge(data.time_ms + " ms");
      if (data.auto_fixed) addBadge("Auto-fixed by AI");
      renderTable($("resultTable"), data.columns, data.rows);
      outputEl.classList.remove("hidden");
      drawAskChart();
    }
  } catch (err) {
    showStatus("Could not reach the server. Is uvicorn running?", "error");
  }
  askBtn.disabled = false;
}

function csvCell(v) {
  if (v === null || v === undefined) return "";
  const s = String(v);
  return /[",\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
}

$("csvBtn").addEventListener("click", () => {
  if (!lastResult) return;
  const lines = [lastResult.columns.map(csvCell).join(",")];
  lastResult.rows.forEach((r) => lines.push(r.map(csvCell).join(",")));
  const blob = new Blob([lines.join("\n")], { type: "text/csv;charset=utf-8;" });
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = "query_results.csv";
  link.click();
  URL.revokeObjectURL(link.href);
});

$("copyBtn").addEventListener("click", () => {
  navigator.clipboard.writeText(sqlBox.textContent);
  const btn = $("copyBtn");
  btn.textContent = "Copied!";
  setTimeout(() => (btn.textContent = "Copy"), 1500);
});

document.querySelectorAll(".chip").forEach((chip) => {
  chip.addEventListener("click", () => { questionEl.value = chip.textContent; ask(); });
});
askBtn.addEventListener("click", ask);
questionEl.addEventListener("keydown", (e) => { if (e.ctrlKey && e.key === "Enter") ask(); });

/* Voice input */
const micBtn = $("micBtn");
const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
if (!SpeechRec) {
  micBtn.style.display = "none";
} else {
  const rec = new SpeechRec();
  rec.lang = "en-IN";
  rec.interimResults = false;
  rec.onstart = () => { micBtn.classList.add("listening"); micBtn.textContent = "Listening..."; };
  rec.onend = () => { micBtn.classList.remove("listening"); micBtn.textContent = "Speak"; };
  rec.onresult = (e) => { questionEl.value = e.results[0][0].transcript; };
  rec.onerror = () => showStatus("Voice input failed. Allow the microphone and check your internet.", "error");
  micBtn.addEventListener("click", () => { try { rec.start(); } catch (e) {} });
}

/* ================= Data Explorer ================= */
const rec = { table: "", page: 1, size: 15, search: "", sort: "", order: "asc" };

async function loadRecordsTabs() {
  const tabs = $("tableTabs");
  if (tabs.dataset.ready) return;
  const list = await api("/api/tables");
  tabs.innerHTML = "";
  list.forEach((t) => {
    const btn = el("button", t.name, "tab");
    btn.appendChild(el("small", fmtNum(t.rows)));
    btn.addEventListener("click", () => selectTable(t.name));
    btn.dataset.table = t.name;
    tabs.appendChild(btn);
  });
  tabs.dataset.ready = "1";
  if (list.length) selectTable(list[0].name);
}

function selectTable(name) {
  rec.table = name;
  rec.page = 1;
  rec.search = "";
  rec.sort = "";
  rec.order = "asc";
  $("recSearch").value = "";
  document.querySelectorAll("#tableTabs .tab").forEach((b) =>
    b.classList.toggle("active", b.dataset.table === name));
  loadRecords();
}

async function loadRecords() {
  const params = new URLSearchParams({
    page: rec.page, size: rec.size, search: rec.search, sort: rec.sort, order: rec.order,
  });
  const d = await api("/api/table/" + encodeURIComponent(rec.table) + "?" + params.toString());
  if (d.error) { $("recInfo").textContent = d.error; return; }

  renderTable($("recTable"), d.columns, d.rows, {
    col: rec.sort,
    dir: rec.order,
    onClick: (c) => {
      if (rec.sort === c) rec.order = rec.order === "asc" ? "desc" : "asc";
      else { rec.sort = c; rec.order = "asc"; }
      rec.page = 1;
      loadRecords();
    },
  });

  const start = d.total === 0 ? 0 : (d.page - 1) * d.size + 1;
  const end = Math.min(d.page * d.size, d.total);
  $("recInfo").textContent = "Showing " + start + "-" + end + " of " + fmtNum(d.total) + " records";
  $("recPrev").disabled = d.page <= 1;
  $("recNext").disabled = end >= d.total;
}

let recTimer;
$("recSearch").addEventListener("input", (e) => {
  clearTimeout(recTimer);
  recTimer = setTimeout(() => { rec.search = e.target.value; rec.page = 1; loadRecords(); }, 350);
});
$("recSize").addEventListener("change", (e) => { rec.size = Number(e.target.value); rec.page = 1; loadRecords(); });
$("recPrev").addEventListener("click", () => { if (rec.page > 1) { rec.page--; loadRecords(); } });
$("recNext").addEventListener("click", () => { rec.page++; loadRecords(); });

/* ================= History & Analytics ================= */
async function loadHistoryPage() {
  try {
    const [items, stats] = await Promise.all([api("/history"), api("/api/stats")]);
    $("stTotal").textContent = stats.total;
    $("stOk").textContent = stats.success;
    $("stFail").textContent = stats.failed;
    $("stRate").textContent = stats.total ? Math.round((100 * stats.success) / stats.total) + "%" : "0%";

    const days = stats.daily.slice().reverse();
    drawChart("chDaily", "bar", days.map((d) => d[0]), days.map((d) => d[1]), "Questions");

    const table = $("historyTable");
    table.innerHTML = "";
    const thead = el("thead");
    const hr = el("tr");
    ["Status", "Question", "Generated SQL", "Time", ""].forEach((h) => hr.appendChild(el("th", h)));
    thead.appendChild(hr);
    table.appendChild(thead);

    const tbody = el("tbody");
    if (items.length === 0) {
      const r = el("tr");
      const td = el("td", "No questions yet.");
      td.colSpan = 5;
      r.appendChild(td);
      tbody.appendChild(r);
    }
    items.forEach((item) => {
      const r = el("tr");
      const st = el("td");
      st.appendChild(el("span", item.success ? "Success" : "Failed", "pill " + (item.success ? "ok" : "bad")));
      r.appendChild(st);
      r.appendChild(el("td", item.question, "wrap"));
      const sqlTd = el("td", item.sql, "sqlcell");
      sqlTd.title = item.sql;
      r.appendChild(sqlTd);
      r.appendChild(el("td", item.time));
      const actTd = el("td");
      const useBtn = el("button", "Ask again", "small");
      useBtn.addEventListener("click", () => { questionEl.value = item.question; location.hash = "#ask"; });
      actTd.appendChild(useBtn);
      r.appendChild(actTd);
      tbody.appendChild(r);
    });
    table.appendChild(tbody);
  } catch (e) {
    /* ignore */
  }
}

$("clearBtn").addEventListener("click", async () => {
  await fetch("/history", { method: "DELETE" });
  loadHistoryPage();
});

/* ================= Schema ================= */
async function loadSchemaPage() {
  const grid = $("schemaGrid");
  try {
    const tables = await api("/schema");
    grid.innerHTML = "";
    Object.keys(tables).forEach((name) => {
      const card = el("div", null, "card");
      card.appendChild(el("h2", name + " (" + tables[name].length + " columns)"));
      const ul = el("ul");
      tables[name].forEach((col) => {
        const li = el("li");
        const left = el("div", col.name);
        if (col.key === "PRI" || col.key === "MUL") {
          left.appendChild(el("span", col.key === "PRI" ? "PK" : "FK", "key"));
        }
        li.appendChild(left);
        li.appendChild(el("span", col.type));
        ul.appendChild(li);
      });
      card.appendChild(ul);
      grid.appendChild(card);
    });
  } catch (e) {
    grid.textContent = "Could not load schema.";
  }
}

/* ================= Theme ================= */
const themeBtn = $("themeBtn");
function applyTheme(theme) {
  if (theme === "dark") {
    document.documentElement.setAttribute("data-theme", "dark");
    themeBtn.textContent = "Light mode";
  } else {
    document.documentElement.removeAttribute("data-theme");
    themeBtn.textContent = "Dark mode";
  }
}
themeBtn.addEventListener("click", () => {
  const next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
  applyTheme(next);
  try { localStorage.setItem("theme", next); } catch (e) {}
  showPage(); // redraw charts with the new theme colours
});
try { applyTheme(localStorage.getItem("theme") || "light"); } catch (e) {}

/* ================= Start ================= */
showPage();