"""Đọc bảng bình luận từ tệp bên ngoài."""
import csv
import io
import json
import re
import unicodedata
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

MAX_BYTES = 8 * 1024 * 1024
MAX_ROWS = 20_000
MAX_COLUMNS = 80
MAX_CELLS = 600_000


def decode(data, encoding):
    if encoding != "auto":
        return data.decode(encoding), encoding
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16"), "UTF-16"
    return data.decode("utf-8-sig"), "UTF-8"


def check_size(rows):
    if len(rows) > MAX_ROWS + 30:
        raise ValueError("Tệp vượt giới hạn 20.000 dòng dữ liệu.")
    if any(len(row) > MAX_COLUMNS for row in rows) or sum(map(len, rows)) > MAX_CELLS:
        raise ValueError("Bảng vượt giới hạn 80 cột hoặc 600.000 ô.")


def read_excel(data, sheet):
    try:
        with ZipFile(io.BytesIO(data)) as archive:
            if sum(item.file_size for item in archive.infolist()) > 64 * 1024 * 1024:
                raise ValueError("Nội dung Excel sau giải nén vượt 64 MiB.")
        workbook = load_workbook(io.BytesIO(data), read_only=True, data_only=True, keep_links=False)
        try:
            sheets = workbook.sheetnames
            selected = sheet or sheets[0]
            if selected not in sheets:
                raise ValueError("Không tìm thấy sheet đã chọn.")
            worksheet = workbook[selected]
            worksheet.reset_dimensions()
            rows = []
            cells = 0
            for row in worksheet.values:
                rows.append(list(row))
                cells += len(row)
                if len(rows) > MAX_ROWS + 30 or len(row) > MAX_COLUMNS or cells > MAX_CELLS:
                    raise ValueError("Bảng Excel vượt giới hạn số dòng, cột hoặc ô.")
            return rows, sheets, selected
        finally:
            workbook.close()
    except (BadZipFile, InvalidFileException, KeyError, SyntaxError, OSError) as error:
        raise ValueError("Không đọc được Excel. Hãy lưu lại dưới dạng .xlsx.") from error


def read_delimited(text, extension, separator, header):
    if separator == "auto":
        if extension == ".tsv":
            separator = "\t"
        else:
            lead = text.splitlines(keepends=True)[max(0, header - 1):max(0, header - 1) + 30]
            sample = "".join(lead)[:8192]
            sample = sample.rsplit("\n", 1)[0] or sample
            try:
                separator = csv.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
            except csv.Error:
                heading = lead[0] if lead else ""
                separator = max(",;\t|", key=heading.count)
    reader = csv.reader(io.StringIO(text, newline=""), delimiter=separator, strict=True)
    rows = []
    cells = 0
    for row in reader:
        rows.append(row)
        cells += len(row)
        if len(rows) > MAX_ROWS + 30 or len(row) > MAX_COLUMNS or cells > MAX_CELLS:
            raise ValueError("Bảng vượt giới hạn số dòng, cột hoặc ô.")
    return rows, separator


def read_json(text, extension):
    if extension == ".json":
        records = json.loads(text)
    else:
        records = [json.loads(line) for line in text.splitlines() if line.strip()]
    if not isinstance(records, list) or not records:
        raise ValueError("JSON cần là một mảng bình luận hoặc mảng đối tượng. JSONL dùng một đối tượng hoặc chuỗi mỗi dòng.")
    if len(records) > MAX_ROWS:
        raise ValueError("Tệp vượt giới hạn 20.000 dòng dữ liệu.")
    if all(isinstance(item, str) for item in records):
        return [[item] for item in records], ["text"]
    if not all(isinstance(item, dict) for item in records):
        raise ValueError("Các phần tử JSON phải đồng nhất: toàn chuỗi hoặc toàn đối tượng.")
    columns = list(dict.fromkeys(key for item in records for key in item))
    if not columns or len(columns) > MAX_COLUMNS or len(columns) * len(records) > MAX_CELLS:
        raise ValueError("Bảng JSON không có cột hoặc vượt giới hạn kích thước.")
    return [[item.get(key) for key in columns] for item in records], columns


def key(name):
    text = unicodedata.normalize("NFD", name.casefold()).replace("đ", "d")
    text = "".join(c for c in text if not unicodedata.combining(c))
    return " ".join(re.findall(r"[a-z0-9]+", text))


TEXT_NAMES = {
    "review", "review text", "review clean", "text", "text processed", "comment", "comments",
    "content", "message", "feedback", "sentence", "body", "description", "binh luan",
    "noi dung binh luan", "noi dung", "nhan xet", "phan hoi", "danh gia",
}
LABEL_NAMES = {"label", "sentiment", "actual", "ground truth", "gold", "cam xuc", "nhan", "nhan cam xuc"}
METADATA = {"id", "rating", "stars", "score", "diem", "date", "time", "timestamp", "user", *LABEL_NAMES}


def suggest(columns, rows):
    ranked = []
    for index, name in enumerate(columns):
        normalized = key(name)
        values = [row["values"][index] for row in rows[:200] if not row["issue"]]
        texts = [value for value in values if isinstance(value, str) and re.search(r"[^\W\d_]", value)]
        sentences = sum(len(value.split()) > 1 for value in texts)
        if normalized in METADATA or not texts:
            continue
        if normalized in TEXT_NAMES:
            weight = 100 + (0 if "clean" in normalized or "processed" in normalized else 5)
        else:
            weight = 20 * sentences / max(1, len(values))
        if weight:
            ranked.append((weight, sentences, -index, index))
    return max(ranked)[-1] if ranked else None


def read_table(filename, data, options, inspecting=False):
    if not data or len(data) > MAX_BYTES:
        raise ValueError("Tệp phải có nội dung và dung lượng tối đa 8 MiB.")
    extension = Path(filename).suffix.lower()
    separators = {"auto": "auto", "comma": ",", "semicolon": ";", "tab": "\t", "pipe": "|"}
    encodings = {"auto", "utf-8-sig", "utf-16", "cp1258", "cp1252"}
    encoding = options.get("encoding", "auto")
    separator = options.get("separator", "auto")
    if encoding not in encodings or separator not in separators:
        raise ValueError("Bảng mã hoặc dấu phân cách không hợp lệ.")
    header = options.get("header", 1)
    if type(header) is not int or not 0 <= header <= 30:
        raise ValueError("Dòng tiêu đề phải nằm trong khoảng 0–30.")
    sheets, selected, detected = [], "", ""
    columns = None
    if extension == ".xlsx":
        raw, sheets, selected = read_excel(data, options.get("sheet"))
        encoding = "Excel"
    elif extension in {".csv", ".tsv", ".txt", ".json", ".jsonl", ".ndjson"}:
        try:
            text, encoding = decode(data, encoding)
        except UnicodeError as error:
            raise ValueError("Không giải mã được tệp. Thử chọn Windows-1258, Windows-1252 hoặc lưu lại UTF-8.") from error
        if "\x00" in text:
            raise ValueError("Tệp có ký tự nhị phân. Nếu là văn bản UTF-16, hãy chọn đúng bảng mã.")
        if extension in {".csv", ".tsv"}:
            raw, detected = read_delimited(text, extension, separators[separator], header)
        elif extension == ".txt":
            raw, columns = [[line] for line in text.splitlines()], ["text"]
        else:
            raw, columns = read_json(text, extension)
    else:
        raise ValueError("Định dạng hỗ trợ: CSV, TSV, XLSX, TXT, JSON và JSONL.")
    check_size(raw)
    def empty_sheet(message):
        if not inspecting or not sheets:
            raise ValueError(message)
        return {"columns": [], "rows": [], "sheets": sheets, "sheet": selected, "encoding": encoding,
                "separator": detected, "suggested": None, "suggested_label": None, "warning": message}

    start = 0
    if columns is None:
        start = header
        if not raw or header > len(raw):
            return empty_sheet("Không tìm thấy dòng tiêu đề. Hãy chọn trang tính hoặc dòng tiêu đề khác.")
        width = len(raw[header - 1]) if header else max(map(len, raw))
        if extension == ".xlsx":
            width = max(map(len, raw[header - 1 if header else 0:]))
        if not width:
            return empty_sheet("Dòng tiêu đề đang trống. Hãy chọn đúng dòng.")
        headings = raw[header - 1] if header else []
        columns = [str(headings[i]).strip() if i < len(headings) and headings[i] is not None
                   and str(headings[i]).strip() else f"Cột {i + 1}" for i in range(width)]
    rows = []
    for index, values in enumerate(raw[start:], start + 1):
        issue = ""
        if len(values) > len(columns) and any(value not in (None, "") for value in values[len(columns):]):
            issue = "Dòng thừa cột"
        if extension in {".csv", ".tsv"} and 0 < len(values) < len(columns):
            issue = "Dòng thiếu cột"
        padded = (values + [None] * len(columns))[:len(columns)]
        rows.append({"row": index, "values": padded, "issue": issue})
    if len(rows) > MAX_ROWS:
        raise ValueError("Bảng vượt giới hạn 20.000 dòng dữ liệu.")
    if not rows:
        return empty_sheet("Không có dữ liệu dưới dòng tiêu đề. Hãy chọn trang tính hoặc dòng tiêu đề khác.")
    return {
        "columns": columns, "rows": rows, "sheets": sheets, "sheet": selected,
        "encoding": encoding, "separator": detected, "suggested": suggest(columns, rows),
        "suggested_label": next((i for i, c in enumerate(columns) if key(c) in LABEL_NAMES), None),
    }
