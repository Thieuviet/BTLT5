"use strict";

const el = (id) => document.getElementById(id);
const labels = {positive: "Tích cực", neutral: "Trung tính", negative: "Tiêu cực"};
const examples = [
  "Giảng viên giải thích rất dễ hiểu và nhiệt tình.",
  "Giao hàng chậm, chất lượng không giống mô tả.",
  "Tôi đã đặt một chiếc áo màu xanh.",
];
const analysisHistory = [];
const HISTORY_LIMIT = 5;
let nextExample = 0;
let activeHistoryId = null;

function switchPanel(panelId) {
  for (const panel of document.querySelectorAll(".panel")) panel.hidden = panel.id !== panelId;
  for (const button of document.querySelectorAll(".nav-item[data-panel]")) {
    button.setAttribute("aria-pressed", String(button.dataset.panel === panelId));
  }
  window.scrollTo({top: 0, behavior: "smooth"});
}

for (const button of document.querySelectorAll("[data-panel]")) {
  button.addEventListener("click", () => switchPanel(button.dataset.panel));
}
el("go-batch").addEventListener("click", () => switchPanel("batch"));
el("overview-batch").addEventListener("click", () => switchPanel("batch"));
el("overview-review").addEventListener("click", () => switchPanel("batch"));
el("go-single").addEventListener("click", () => switchPanel("single"));

async function request(path, payload) {
  const options = payload === undefined ? {} : {
    method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(payload),
  };
  const response = await fetch(path, options);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "Không xử lý được yêu cầu.");
  return data;
}

function make(tag, text, className = "") {
  const node = document.createElement(tag);
  node.textContent = text;
  if (className) node.className = className;
  return node;
}

function metric(name, value) {
  const node = make("div", "", "metric");
  node.append(make("span", name), make("strong", value));
  return node;
}

const pct = (number) => number.toLocaleString("vi-VN", {style: "percent", minimumFractionDigits: 2, maximumFractionDigits: 2});
const int = (number) => number.toLocaleString("vi-VN");

function addTable(title, columns, rows) {
  const container = make("div", "", "scroll");
  const table = make("table", "");
  const thead = table.createTHead();
  const heading = thead.insertRow();
  for (const column of columns) {
    const th = make("th", column);
    th.scope = "col";
    heading.append(th);
  }
  const body = table.createTBody();
  for (const values of rows) {
    const tr = body.insertRow();
    for (const value of values) tr.append(make("td", value));
  }
  container.append(table);
  el("evaluation-tables").append(make("h3", title), container);
}

function copyRows(rows) {
  return rows.map((row) => ({...row}));
}

function renderHistory() {
  const list = el("history-list");
  list.replaceChildren();
  el("history-empty").hidden = analysisHistory.length > 0;
  el("clear-history").disabled = analysisHistory.length === 0;
  for (const entry of analysisHistory) {
    const item = make("article", "", "history-item");
    const details = make("div");
    const title = make("h3", entry.title);
    const corrections = entry.rows.filter((row) => row.corrected).length;
    const timestamp = new Date(entry.createdAt).toLocaleString("vi-VN", {dateStyle: "short", timeStyle: "short"});
    details.append(title, make("p", `${timestamp} · ${int(entry.rows.length)} dòng${corrections ? ` · ${int(corrections)} nhãn đã hiệu chỉnh` : ""}`));
    const open = make("button", "Mở kết quả", "secondary");
    open.type = "button";
    open.addEventListener("click", () => restoreHistory(entry.id));
    item.append(details, open);
    list.append(item);
  }
}

function recordHistory(type, title, rows, metadata = {}) {
  const entry = {
    id: `${Date.now()}-${Math.random().toString(36).slice(2)}`,
    type, title, metadata: {...metadata}, createdAt: new Date().toISOString(), rows: copyRows(rows),
  };
  analysisHistory.unshift(entry);
  if (analysisHistory.length > HISTORY_LIMIT) analysisHistory.length = HISTORY_LIMIT;
  activeHistoryId = entry.id;
  renderHistory();
  return entry.id;
}

function saveActiveHistory(rows) {
  const entry = analysisHistory.find((item) => item.id === activeHistoryId);
  if (!entry) return;
  entry.rows = copyRows(rows);
  renderHistory();
}

function restoreHistory(id) {
  const entry = analysisHistory.find((item) => item.id === id);
  if (!entry) return;
  activeHistoryId = entry.id;
  const rows = copyRows(entry.rows);
  if (entry.type === "batch") {
    if (typeof window.restoreBatchHistory !== "function") return;
    window.restoreBatchHistory(entry, rows);
    switchPanel("batch");
    return;
  }
  const row = rows[0];
  if (!row) return;
  el("text").value = row.text;
  updateCharCount();
  el("single-result").replaceChildren(make("span", labels[row.label] || "Chưa có nhãn", "pill " + (row.label || "")));
  if (row.review) el("single-result").append(" · Cần xem lại");
  el("explain-button").hidden = false;
  el("explanation").hidden = true;
  el("normalized").textContent = row.normalized || "";
  el("normalized-box").hidden = !row.normalized;
  el("single-error").textContent = "";
  switchPanel("single");
}

el("clear-history").addEventListener("click", () => {
  analysisHistory.length = 0;
  activeHistoryId = null;
  renderHistory();
});

el("example").addEventListener("click", () => {
  el("text").value = examples[nextExample++ % examples.length];
  updateCharCount();
  el("text").focus();
});

function updateCharCount() {
  el("char-count").textContent = `${int(el("text").value.length)} / 10.000 ký tự`;
}
el("text").addEventListener("input", () => {
  updateCharCount();
  el("explain-button").hidden = true;
  el("explanation").hidden = true;
  el("normalized-box").hidden = true;
  el("single-result").textContent = "Phân tích lại để cập nhật kết quả.";
});

function evidenceGroup(title, items, className) {
  const section = make("section", "", "evidence-group " + className);
  section.append(make("h3", title));
  if (!items.length) {
    section.append(make("p", "Không có từ/cụm từ nổi bật."));
    return section;
  }
  const list = make("ul");
  for (const item of items) {
    const row = make("li");
    row.append(make("span", item.term), make("strong", Math.abs(item.weight).toLocaleString("vi-VN", {maximumFractionDigits: 3})));
    list.append(row);
  }
  section.append(list);
  return section;
}

el("explain-button").addEventListener("click", async () => {
  const button = el("explain-button");
  const text = el("text").value;
  button.disabled = true;
  button.textContent = "Đang phân tích dấu hiệu…";
  el("single-error").textContent = "";
  try {
    const data = await request("/api/explain", {text});
    if (text !== el("text").value) return;
    const explanation = el("explanation");
    explanation.replaceChildren(
      make("p", `Các dấu hiệu dưới đây so sánh nhãn ${labels[data.label]} với ${labels[data.alternative]}.`),
      evidenceGroup("Ủng hộ nhãn dự đoán", data.supporting, "supporting"),
      evidenceGroup("Kéo về nhãn đối chiếu", data.opposing, "opposing"),
      make("p", "Trọng số từ/cụm từ chỉ giúp giải thích hành vi của mô hình, không phải bằng chứng hay xác suất."),
    );
    explanation.hidden = false;
  } catch (error) {
    el("single-error").textContent = error.message;
  } finally {
    button.disabled = false;
    button.textContent = "Vì sao mô hình chọn nhãn này?";
  }
});

el("single-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const button = event.currentTarget.querySelector("[type=submit]");
  const textarea = el("text");
  button.disabled = true;
  textarea.disabled = true;
  el("single-error").textContent = "";
  el("single-result").textContent = "Đang phân tích…";
  el("explain-button").hidden = true;
  el("explanation").hidden = true;
  el("normalized-box").hidden = true;
  try {
    const data = await request("/api/predict", {text: el("text").value});
    el("single-result").replaceChildren(make("span", labels[data.label], "pill " + data.label));
    if (data.review) el("single-result").append(" · Cần xem lại");
    el("normalized").textContent = data.normalized;
    el("normalized-box").hidden = false;
    el("explain-button").hidden = false;
    recordHistory("single", "Bình luận lẻ", [{
      row: 1, text: el("text").value, normalized: data.normalized, label: data.label,
      actual: "", review: Boolean(data.review), status: "ok",
    }]);
  } catch (error) {
    el("single-error").textContent = error.message;
    el("single-result").textContent = "Chưa có kết quả.";
  } finally {
    button.disabled = false;
    textarea.disabled = false;
  }
});

request("/api/metrics").then((data) => {
  const testSize = Object.values(data.splits.test).reduce((sum, count) => sum + count, 0);
  el("overview-metrics").replaceChildren(
    metric("Accuracy kiểm thử", pct(data.test.accuracy)),
    metric("Macro-F1", pct(data.test.macro_f1)),
    metric("Mẫu kiểm thử", int(testSize)),
    metric("Số nhãn", int(data.labels.length)),
  );
  el("model-name").textContent = `Mô hình hiện tại: ${data.model}`;
  el("test-metrics").append(metric("Accuracy", pct(data.test.accuracy)), metric("Macro-F1", pct(data.test.macro_f1)),
    metric("Mẫu kiểm thử", int(testSize)));
  addTable("Kết quả theo nhãn trên tập kiểm thử", ["Nhãn", "Precision", "Recall", "F1", "Số mẫu"],
    data.labels.map((id) => {
      const row = data.per_label[id];
      return [labels[id], pct(row.precision), pct(row.recall), pct(row["f1-score"]), int(row.support)];
    }));
  addTable("Ma trận nhầm lẫn", ["Nhãn thực tế ↓ / Dự đoán →", ...data.labels.map((id) => labels[id])],
    data.confusion_matrix.map((row, index) => [labels[data.labels[index]], ...row.map(int)]));
  addTable("Kết quả theo nguồn dữ liệu", ["Nguồn", "Mẫu kiểm thử", "Accuracy", "Macro-F1"],
    Object.entries(data.by_source).map(([name, row]) => [name, int(row.samples), pct(row.accuracy), pct(row.macro_f1)]));
  addTable("So sánh cấu hình trên tập xác thực", ["Cấu hình", "Accuracy", "Macro-F1"],
    [...data.validation].sort((a, b) => b.macro_f1 - a.macro_f1).map((row) =>
      [row.name + (row.name === data.model ? " (đã chọn)" : ""), pct(row.accuracy), pct(row.macro_f1)]));
}).catch((error) => {
  el("model-name").textContent = error.message;
  el("overview-metrics").replaceChildren(metric("Trạng thái", "Không đọc được chỉ số"));
});

renderHistory();
