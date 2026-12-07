"use strict";

const pageSize = 50;
const labelKeys = Object.keys(labels);
let selectedFile = null;
let cachedFile = null;
let inspectedOptions = null;
let results = [];
let filtered = [];
let page = 0;
let activeJob = 0;
let currentAnalysis = {hasGold: false, hasGroup: false};

const importOptions = () => ({
  encoding: el("encoding").value,
  separator: el("separator").value,
  header: el("header").value === "" ? -1 : Number(el("header").value),
  sheet: el("sheet").value,
});

function tableInto(target, headings, rows) {
  const table = make("table", "");
  const header = table.createTHead().insertRow();
  for (const label of headings) {
    const title = make("th", label);
    title.scope = "col";
    header.append(title);
  }
  const body = table.createTBody();
  for (const row of rows) {
    const line = body.insertRow();
    for (const value of row) line.append(make("td", value));
  }
  target.replaceChildren(table);
}

function finalLabel(row) {
  return row.corrected || row.label;
}

function choices(target, columns, picked, emptyLabel) {
  target.replaceChildren();
  if (emptyLabel) target.add(new Option(emptyLabel, ""));
  columns.forEach((name, i) => target.add(new Option(`${i + 1}. ${name}`, i)));
  target.value = picked === null ? "" : String(picked);
}

function readBinary(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result.split(",", 2)[1]);
    reader.onerror = () => reject(new Error("Không đọc được tệp đã chọn."));
    reader.readAsDataURL(file);
  });
}

async function inspectFile() {
  const file = selectedFile;
  if (!file) return;
  const job = ++activeJob;
  inspectedOptions = null;
  el("batch-error").textContent = "";
  el("batch-results").hidden = true;
  el("inspect").hidden = true;
  el("import-status").textContent = `Đang đọc ${file.name}…`;
  try {
    if (file.size > 8 * 1024 * 1024) throw new Error("Tệp vượt quá 8 MiB.");
    const bytes = cachedFile ?? await readBinary(file);
    if (job !== activeJob) return;
    cachedFile = bytes;
    const options = importOptions();
    const result = await request("/api/import/inspect", {name: file.name, file: bytes, options});
    if (job !== activeJob) return;
    const sheet = el("sheet");
    sheet.replaceChildren(...result.sheets.map((name) => new Option(name, name)));
    sheet.value = result.sheet;
    el("sheet-label").hidden = result.sheets.length === 0;
    choices(el("column"), result.columns, result.suggested, "Chọn cột bình luận");
    choices(el("gold"), result.columns, null, "Không so sánh nhãn");
    choices(el("group"), result.columns, null, "Không phân nhóm");
    const sep = {",": "dấu phẩy", ";": "dấu chấm phẩy", "\t": "tab", "|": "dấu |"};
    el("import-status").textContent = [file.name, `${int(result.total)} dòng`, `${result.columns.length} cột`, result.encoding, sep[result.separator]].filter(Boolean).join(" · ");
    if (result.warning) {
      el("input-preview").replaceChildren();
      el("preview-note").textContent = result.warning;
      el("run-batch").disabled = true;
      el("inspect").hidden = false;
      return;
    }
    const suggested = result.suggested === null ? "Hãy chọn cột bình luận." : `Đề xuất cột “${result.columns[result.suggested]}”.`;
    const reference = result.suggested_label === null ? "" : ` Có thể chọn “${result.columns[result.suggested_label]}” làm nhãn tham chiếu nếu đã kiểm chứng.`;
    el("preview-note").textContent = suggested + reference + " Đang xem tối đa 5 dòng đầu.";
    tableInto(el("input-preview"), ["Dòng", ...result.columns, "Ghi chú"],
      result.preview.map((r) => [r.row, ...r.values, r.issue]));
    inspectedOptions = {...options, sheet: result.sheet};
    el("run-batch").disabled = false;
    el("inspect").hidden = false;
  } catch (error) {
    if (job !== activeJob) return;
    el("import-status").textContent = file.name;
    el("batch-error").textContent = error.message;
  }
}

function selectFile(file) {
  selectedFile = file;
  cachedFile = null;
  el("sheet").replaceChildren();
  el("reload").disabled = !file;
  if (file) inspectFile();
}

el("filename").addEventListener("change", () => selectFile(el("filename").files[0]));
el("reload").addEventListener("click", inspectFile);
el("sheet").addEventListener("change", inspectFile);
for (const id of ["encoding", "separator", "header"]) {
  el(id).addEventListener("change", inspectFile);
}
el("drop-zone").addEventListener("dragover", (event) => {
  event.preventDefault();
  el("drop-zone").classList.add("drag");
});
el("drop-zone").addEventListener("dragleave", () => el("drop-zone").classList.remove("drag"));
el("drop-zone").addEventListener("drop", (event) => {
  event.preventDefault();
  el("drop-zone").classList.remove("drag");
  if (event.dataTransfer.files.length) selectFile(event.dataTransfer.files[0]);
});

el("batch-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!selectedFile || !inspectedOptions) return;
  el("batch-error").textContent = "";
  el("batch-results").hidden = true;
  if (el("column").value === "") {
    el("batch-error").textContent = "Hãy chọn cột chứa bình luận.";
    return;
  }
  const job = ++activeJob;
  const button = el("run-batch");
  const idleLabel = button.textContent;
  button.disabled = true;
  button.textContent = "Đang phân tích…";
  try {
    const gold = el("gold").value;
    const group = el("group").value;
    const result = await request("/api/import/analyze", {
      name: selectedFile.name, file: cachedFile, options: inspectedOptions,
      column: Number(el("column").value), gold: gold === "" ? null : Number(gold),
      group: group === "" ? null : Number(group),
    });
    if (job !== activeJob) return;
    results = result.rows;
    currentAnalysis = {hasGold: gold !== "", hasGroup: group !== ""};
    const title = [selectedFile.name, result.sheet, el("column").selectedOptions[0].textContent].filter(Boolean).join(" · ");
    showResults(title, results, currentAnalysis);
    recordHistory("batch", title, results, currentAnalysis);
  } catch (error) {
    if (job === activeJob) el("batch-error").textContent = error.message;
  } finally {
    if (job === activeJob) button.disabled = false;
    button.textContent = idleLabel;
  }
});

function showResults(title, rows, options) {
  results = rows;
  currentAnalysis = options;
  el("result-file").textContent = title;
  drawOverview(options.hasGold);
  drawGroups(options.hasGroup);
  for (const id of ["search", "label-filter", "status-filter"]) el(id).value = "";
  applyFilters();
  el("batch-results").hidden = false;
}

window.restoreBatchHistory = (entry, rows) => {
  showResults(entry.title, rows, entry.metadata || {hasGold: rows.some((row) => row.actual), hasGroup: rows.some((row) => row.group)});
};

function bars(target, data, total) {
  target.replaceChildren(...data.map(([name, count, color]) => {
    const bar = make("div", "", "bar");
    const header = make("div", "", "bar-title");
    header.append(make("span", name), make("strong", `${int(count)} · ${pct(total ? count / total : 0)}`));
    const meter = make("div", "", "bar-track");
    const fill = make("div", "", "bar-fill " + color);
    fill.style.width = `${total ? count / total * 100 : 0}%`;
    meter.append(fill);
    bar.append(header, meter);
    return bar;
  }));
}

function drawOverview(hasGold) {
  const valid = results.filter((row) => row.label);
  const counts = Object.fromEntries(labelKeys.map((key) => [key, 0]));
  const lengths = [0, 0, 0, 0];
  for (const row of valid) {
    counts[finalLabel(row)]++;
    const n = row.normalized.split(" ").length;
    lengths[n <= 5 ? 0 : n <= 15 ? 1 : n <= 30 ? 2 : 3]++;
  }
  const review = valid.filter((row) => row.review && !row.corrected).length;
  const corrected = results.filter((row) => row.corrected).length;
  el("batch-summary").replaceChildren(metric("Dòng trong tệp", int(results.length)),
    metric("Đã phân tích", int(valid.length)), metric("Cần xem lại", int(review)), metric("Đã hiệu chỉnh", int(corrected)),
    metric("Bỏ qua", int(results.length - valid.length)));
  bars(el("distribution"), labelKeys.map((key) => [labels[key], counts[key], key]), valid.length);
  bars(el("length-chart"), ["1–5 từ", "6–15 từ", "16–30 từ", "Trên 30 từ"].map((name, i) =>
    [name, lengths[i], "length"]), valid.length);
  el("reference").hidden = !hasGold;
  if (!hasGold) return;
  const comparable = valid.filter((row) => row.actual);
  const matches = comparable.filter((row) => row.actual === finalLabel(row)).length;
  el("reference-note").textContent = comparable.length
    ? `Dùng ${int(comparable.length)} dòng có nhãn tham chiếu hợp lệ và dự đoán. Accuracy ${pct(matches / comparable.length)}.`
    : "Chưa có cặp nhãn để đối chiếu. Hệ thống đọc nhãn tích cực, trung tính, tiêu cực và các tên tiếng Anh tương ứng.";
  el("reference-metrics").replaceChildren();
  el("reference-table").replaceChildren();
  el("confusion-table").replaceChildren();
  if (!comparable.length) return;
  const perLabel = labelKeys.map((id) => {
    const truePositive = comparable.filter((row) => row.actual === id && finalLabel(row) === id).length;
    const support = comparable.filter((row) => row.actual === id).length;
    const predicted = comparable.filter((row) => finalLabel(row) === id).length;
    const precision = predicted ? truePositive / predicted : 0;
    const recall = support ? truePositive / support : 0;
    return {id, support, precision, recall, f1: precision + recall ? 2 * precision * recall / (precision + recall) : 0};
  });
  const macroF1 = perLabel.reduce((sum, item) => sum + item.f1, 0) / labelKeys.length;
  el("reference-metrics").replaceChildren(
    metric("Accuracy", pct(matches / comparable.length)),
    metric("Macro-F1", pct(macroF1)),
    metric("Mẫu đối chiếu", int(comparable.length)),
  );
  tableInto(el("reference-table"), ["Nhãn", "Precision", "Recall", "F1", "Số mẫu"],
    [...perLabel.map((item) => [labels[item.id], pct(item.precision), pct(item.recall), pct(item.f1), int(item.support)]),
      ["Macro-F1", "—", "—", pct(macroF1), ""]]);
  const confusion = labelKeys.map((actual) => [labels[actual], ...labelKeys.map((predicted) =>
    int(comparable.filter((row) => row.actual === actual && finalLabel(row) === predicted).length))]);
  tableInto(el("confusion-table"), ["Nhãn thực tế ↓ / Nhãn cuối cùng →", ...labelKeys.map((key) => labels[key])], confusion);
}

function drawGroups(hasGroup) {
  el("group-results").hidden = !hasGroup;
  if (!hasGroup) return;
  const groups = new Map();
  for (const row of results) {
    if (!row.label) continue;
    const name = row.group;
    if (!groups.has(name)) groups.set(name, {positive: 0, neutral: 0, negative: 0, total: 0});
    const counts = groups.get(name);
    counts[finalLabel(row)]++;
    counts.total++;
  }
  el("group-note").textContent = groups.size > 15
    ? "Hiển thị 15 nhóm có nhiều bình luận đã phân tích nhất. CSV giữ giá trị nhóm từng dòng."
    : "Tỷ lệ mỗi nhãn tính trên số bình luận đã phân tích trong nhóm.";
  const ordered = [...groups].sort((a, b) => b[1].total - a[1].total).slice(0, 15);
  tableInto(el("group-table"), ["Nhóm", "Đã phân tích", ...labelKeys.map((key) => labels[key])],
    ordered.map(([name, counts]) => [name || "(Trống)", int(counts.total),
      ...labelKeys.map((key) => `${int(counts[key])} · ${pct(counts[key] / counts.total)}`)]));
}

function applyFilters() {
  const term = el("search").value.trim().toLocaleLowerCase("vi");
  const label = el("label-filter").value;
  const status = el("status-filter").value;
  filtered = results.filter((row) => (!label || finalLabel(row) === label) &&
    (!term || row.text.toLocaleLowerCase("vi").includes(term)) &&
    (!status || (status === "review" && row.review && !row.corrected) || (status === "skip" && !row.label) ||
     (status === "mismatch" && row.actual && row.label && row.actual !== finalLabel(row))));
  page = 0;
  showPage();
  updateBulkControls();
}

function updateBulkControls() {
  const eligible = filtered.filter((row) => row.label).length;
  const choice = el("bulk-label").value;
  el("apply-bulk").textContent = `Áp dụng cho ${int(eligible)} dòng đang lọc`;
  el("apply-bulk").disabled = !choice || eligible === 0;
}

el("bulk-label").addEventListener("change", updateBulkControls);
el("apply-bulk").addEventListener("click", () => {
  const label = el("bulk-label").value;
  if (!label) return;
  for (const row of filtered) {
    if (!row.label) continue;
    row.corrected = label === "__model__" ? "" : label;
  }
  drawOverview(currentAnalysis.hasGold);
  drawGroups(currentAnalysis.hasGroup);
  saveActiveHistory(results);
  applyFilters();
});

function showPage() {
  const start = page * pageSize;
  const end = Math.min(start + pageSize, filtered.length);
  el("preview-info").textContent = filtered.length
    ? `Hiển thị ${int(start + 1)}–${int(end)} / ${int(filtered.length)} dòng phù hợp.`
    : "Không có dòng phù hợp.";
  const table = make("table", "");
  const header = table.createTHead().insertRow();
  for (const name of ["Dòng", "Bình luận", "Dự đoán", "Nhãn cuối cùng", "Nhãn tham chiếu", "Trạng thái"]) {
    const th = make("th", name);
    th.scope = "col";
    header.append(th);
  }
  const body = table.createTBody();
  for (const row of filtered.slice(start, end)) {
    const line = body.insertRow();
    for (const value of [row.row, row.text, labels[row.label] || "—"]) line.append(make("td", String(value)));
    const correctedCell = line.insertCell();
    const select = make("select", "");
    select.setAttribute("aria-label", `Nhãn cuối cùng cho dòng ${row.row}`);
    select.disabled = !row.label;
    select.add(new Option("Theo dự đoán", ""));
    for (const id of labelKeys) select.add(new Option(labels[id], id));
    select.value = row.corrected || "";
    select.addEventListener("change", () => {
      row.corrected = select.value;
      drawOverview(currentAnalysis.hasGold);
      drawGroups(currentAnalysis.hasGroup);
      saveActiveHistory(results);
      applyFilters();
    });
    correctedCell.append(select);
    line.append(make("td", labels[row.actual] || "—"));
    const status = row.corrected ? "Đã hiệu chỉnh" : row.review ? "Cần xem lại" :
      row.status === "ok" ? "Đã phân tích" : row.status;
    line.append(make("td", status));
  }
  el("output-table").replaceChildren(table);
  el("previous").disabled = page === 0;
  el("next").disabled = end >= filtered.length;
  el("download-filtered").disabled = filtered.length === 0;
  el("download-corrected").disabled = !results.some((row) => row.corrected);
}

el("search").addEventListener("input", applyFilters);
for (const id of ["label-filter", "status-filter"]) el(id).addEventListener("change", applyFilters);
el("previous").addEventListener("click", () => { page--; showPage(); });
el("next").addEventListener("click", () => { page++; showPage(); });

function csvField(raw) {
  const value = String(raw ?? "");
  const safe = /^[\t\r\n]|^\s*[=+@-]/.test(value) ? "'" + value : value;
  return '"' + safe.replaceAll('"', '""') + '"';
}

function downloadRows(rows, filename) {
  const lines = ["row,text,text_normalized,predicted,label_vi,corrected_label,final_label,reference,group,decision_gap,review,status"];
  for (const row of rows) {
    lines.push([row.row, row.text, row.normalized, row.label, labels[row.label], row.corrected || "",
      finalLabel(row), row.actual, row.group,
      row.gap, row.review, row.status].map(csvField).join(","));
  }
  const url = URL.createObjectURL(new Blob(["\ufeff", lines.join("\r\n")], {type: "text/csv;charset=utf-8"}));
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

el("download").addEventListener("click", () => downloadRows(results, "ket_qua_cam_xuc.csv"));
el("download-filtered").addEventListener("click", () => downloadRows(filtered, "ket_qua_cam_xuc_da_loc.csv"));
el("download-corrected").addEventListener("click", () =>
  downloadRows(results, "ket_qua_cam_xuc_da_hieu_chinh.csv"));
el("print-report").addEventListener("click", () => window.print());
