"""Chạy ứng dụng cục bộ bằng python app.py."""
import argparse
import base64
import binascii
import csv
import io
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import joblib
from sklearn import __version__ as sklearn_version

from sentiment.preprocessing import preprocess
from sentiment.importers import MAX_BYTES, read_table
from sentiment.batch import analyze as analyze_table, explain, predict

ROOT = Path(__file__).resolve().parent
LIMIT = 12 * 1024 * 1024
ROW_LIMIT = 5000
TEXT_LIMIT = 10000


def analyze(model, texts):
    clean = [preprocess(text) if 0 < len(text) <= TEXT_LIMIT else "" for text in texts]
    usable = [text for text in clean if text]
    predictions = iter(model.predict(usable) if usable else [])
    return [
        {"label": str(next(predictions)), "normalized": normalized, "status": "ok"}
        if normalized else
        {"label": "", "normalized": "", "status": "Quá 10.000 ký tự" if len(text) > TEXT_LIMIT
         else "Văn bản rỗng sau chuẩn hóa"}
        for text, normalized in zip(texts, clean)
    ]


def parse_csv(content, column):
    reader = csv.DictReader(io.StringIO(content, newline=""), strict=True)
    fields = reader.fieldnames
    if not fields or len(set(fields)) != len(fields) or any(not field.strip() for field in fields):
        raise ValueError("CSV cần có tiêu đề và tên cột riêng biệt.")
    if column not in fields:
        raise ValueError("Không tìm thấy cột đã chọn. Các cột hiện có: " + ", ".join(fields[:20]))
    rows = []
    for row in reader:
        if None in row or any(value is None for value in row.values()):
            raise ValueError(f"Dòng CSV {reader.line_num} có số cột sai.")
        rows.append(row[column])
        if len(rows) > ROW_LIMIT:
            raise ValueError("Hãy chia file CSV thành các phần tối đa 5.000 dòng.")
    if not rows:
        raise ValueError("CSV chưa có dòng dữ liệu.")
    return rows


def make_handler(model, metrics):
    threshold = metrics.get("review_threshold", 0.35)

    class Handler(BaseHTTPRequestHandler):
        def send_bytes(self, status, body, mime):
            self.send_response(status)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def send_json(self, status, data):
            self.send_bytes(status, json.dumps(data, ensure_ascii=False).encode(), "application/json; charset=utf-8")

        def do_GET(self):
            static = {
                "/": ("index.html", "text/html; charset=utf-8"),
                "/style.css": ("style.css", "text/css; charset=utf-8"),
                "/ui.js": ("ui.js", "text/javascript; charset=utf-8"),
                "/batch.js": ("batch.js", "text/javascript; charset=utf-8"),
                "/mau.csv": ("mau.csv", "text/csv; charset=utf-8"),
            }
            if self.path in static:
                name, mime = static[self.path]
                self.send_bytes(200, (ROOT / "static" / name).read_bytes(), mime)
            elif self.path == "/api/metrics":
                self.send_json(200, metrics)
            else:
                self.send_json(404, {"error": "Không tìm thấy trang."})

        def do_POST(self):
            if self.path not in {"/api/predict", "/api/explain", "/api/batch",
                                 "/api/import/inspect", "/api/import/analyze"}:
                self.send_json(404, {"error": "Không tìm thấy chức năng."})
                return
            if self.headers.get_content_type() != "application/json":
                self.send_json(415, {"error": "Yêu cầu phải có định dạng JSON."})
                return
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= LIMIT:
                    self.send_json(413, {"error": "Dung lượng yêu cầu tối đa 12 MiB."})
                    return
                payload = json.loads(self.rfile.read(size))
                if not isinstance(payload, dict):
                    raise ValueError("Yêu cầu không hợp lệ.")
                if self.path == "/api/predict":
                    text = payload.get("text")
                    if not isinstance(text, str):
                        raise ValueError("Hãy nhập một bình luận.")
                    result = analyze(model, [text])[0]
                    if not result["label"]:
                        raise ValueError(result["status"])
                    result.update(predict(model, [result["normalized"]], threshold)[0])
                    self.send_json(200, result)
                elif self.path == "/api/explain":
                    text = payload.get("text")
                    if not isinstance(text, str):
                        raise ValueError("Hãy nhập một bình luận.")
                    result = analyze(model, [text])[0]
                    if not result["label"]:
                        raise ValueError(result["status"])
                    result.update(explain(model, result["normalized"], result["label"]))
                    self.send_json(200, result)
                elif self.path.startswith("/api/import/"):
                    filename, encoded, options = payload.get("name"), payload.get("file"), payload.get("options", {})
                    if not isinstance(filename, str) or not isinstance(encoded, str) or not isinstance(options, dict):
                        raise ValueError("Tệp hoặc tùy chọn nhập không hợp lệ.")
                    if len(encoded) > ((MAX_BYTES + 2) // 3) * 4:
                        raise ValueError("Tệp vượt quá 8 MiB.")
                    try:
                        raw = base64.b64decode(encoded, validate=True)
                    except binascii.Error as error:
                        raise ValueError("Không đọc được dữ liệu tệp.") from error
                    table = read_table(filename, raw, options, inspecting=self.path.endswith("/inspect"))
                    if self.path.endswith("/inspect"):
                        # Bản xem trước chỉ gửi chuỗi đã cắt ngắn và số dòng.
                        preview = [{"row": row["row"], "issue": row["issue"],
                                    "values": [str(value)[:180] if value is not None else ""
                                               for value in row["values"]]}
                                   for row in table["rows"][:5]]
                        summary = {key: value for key, value in table.items() if key != "rows"}
                        self.send_json(200, dict(summary, total=len(table["rows"]), preview=preview))
                    else:
                        rows = analyze_table(model, table, payload.get("column"), payload.get("gold"), threshold,
                                             payload.get("group"))
                        self.send_json(200, {"rows": rows, "sheet": table["sheet"]})
                else:
                    content, column = payload.get("csv"), payload.get("column")
                    if not isinstance(content, str) or not isinstance(column, str) or not column.strip():
                        raise ValueError("Hãy chọn CSV và nhập tên cột văn bản.")
                    texts = parse_csv(content.removeprefix("\ufeff"), column.strip())
                    results = analyze(model, texts)
                    self.send_json(200, {"rows": [dict(text=text, **result)
                                                  for text, result in zip(texts, results)]})
            except (UnicodeDecodeError, json.JSONDecodeError):
                self.send_json(400, {"error": "Dữ liệu gửi lên không đọc được."})
            except (ValueError, csv.Error, TypeError, RecursionError) as error:
                self.send_json(400, {"error": str(error)})

    return Handler


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    try:
        metrics = json.loads((ROOT / "reports" / "metrics.json").read_text(encoding="utf-8"))
        if metrics["sklearn"] != sklearn_version:
            parser.exit(1, "Sai phiên bản scikit-learn. Cài requirements.txt hoặc chạy lại python train.py.\n")
        model = joblib.load(ROOT / "models" / "sentiment.joblib")
    except FileNotFoundError:
        parser.exit(1, "Thiếu mô hình hoặc báo cáo. Chạy python train.py trước.\n")

    try:
        with ThreadingHTTPServer(("127.0.0.1", args.port), make_handler(model, metrics)) as server:
            print(f"Mở http://127.0.0.1:{args.port} trong trình duyệt.", flush=True)
            server.serve_forever()
    except KeyboardInterrupt:
        pass
    except OSError as error:
        parser.exit(1, f"Không mở được cổng {args.port}. Thử python app.py --port 8001. ({error})\n")


if __name__ == "__main__":
    main()
