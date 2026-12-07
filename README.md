# Phân tích cảm xúc tiếng Việt

Ứng dụng cục bộ để phân tích bình luận tiếng Việt, khám phá kết quả, rà soát nhãn và xuất CSV. Pipeline mô hình đã huấn luyện được đóng gói sẵn.

## Mở bằng VS Code trên Windows

1. Bấm **Extract All / Giải nén tất cả**. Mở thư mục giải nén có trực tiếp `app.py` và `requirements.txt` bằng **File → Open Folder**. Bản ZIP này đặt hai tệp đó ngay ở thư mục gốc.
2. Cài **Python 3.12 64-bit**. Mở **Terminal → New Terminal** trong VS Code, dùng PowerShell và chạy từng lệnh sau.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

3. Mở [http://127.0.0.1:8000](http://127.0.0.1:8000). Dừng chương trình bằng **Ctrl+C**. Nếu cổng 8000 đang dùng, thêm `--port 8001` vào lệnh cuối và mở cổng 8001. Sau khi cài đủ thư viện, ứng dụng có thể chạy ngoại tuyến.

## Phân tích tệp bên ngoài

1. Mở **Phân tích tệp**, rồi chọn hoặc kéo thả một tệp. Hệ thống hiển thị tên cột, bản xem trước và cột bình luận đề xuất. Với tệp Shopee có `review` và `review_clean`, chọn `review` để giữ văn bản gốc. Với Excel, kiểm tra cả trang tính đang chọn.
2. Kiểm tra bản xem trước. Mở **Tùy chọn đọc tệp** nếu cần đổi dấu phân cách, mã hóa hoặc dòng tiêu đề. Nhập `0` nếu CSV hoặc Excel không có hàng tiêu đề. Với tệp chứa trang bìa hoặc tiêu đề nhiều dòng, nhập số dòng chứa tên cột.
3. Chọn cột phân nhóm tùy ý, chẳng hạn `rating` để xem tỷ lệ cảm xúc theo số sao. Chọn cột nhãn tham chiếu nếu đã có nhãn cảm xúc đáng tin cậy. Tính năng này nhận nhãn positive/neutral/negative, pos/neu/neg và các tên tiếng Việt tương ứng. Điểm sao và mã số không được dùng làm nhãn tham chiếu.
4. Bấm **Phân tích dữ liệu**. Dùng ô tìm kiếm và bộ lọc để xem các lỗi, dòng cần xem lại hoặc dòng khác nhãn tham chiếu.
5. Trong bảng kết quả, chọn nhãn cuối cùng cho từng dòng cần sửa; hoặc dùng **Sửa nhãn cho kết quả đang lọc** để áp dụng/khôi phục nhãn cho nhiều dòng một lúc. Bản xuất CSV giữ riêng nhãn dự đoán ban đầu, nhãn đã hiệu chỉnh và nhãn cuối cùng. Chọn **Tải CSV nhãn đã hiệu chỉnh** để xuất toàn bộ bảng có thay đổi, hoặc tải toàn bộ/kết quả theo bộ lọc.
6. Chọn **In / Lưu PDF** để in phần tổng quan, biểu đồ và đánh giá. Trong hộp thoại in của trình duyệt, chọn **Save as PDF / Lưu dưới dạng PDF**.

Với tệp có nhãn tham chiếu hợp lệ, phần đánh giá tính Accuracy, Precision, Recall, F1 theo nhãn, Macro-F1 và ma trận nhầm lẫn. Các dòng không có nhãn nhận diện được hoặc không có dự đoán sẽ không được tính.

## Giao diện và lịch sử phiên

Trang **Tổng quan** hiển thị nhanh chỉ số kiểm thử và lối tắt tới các luồng phân tích. Dùng **Bình luận lẻ** để thử một câu; dùng **Phân tích tệp** để xem phân bố, thống kê theo nhóm và đối chiếu nhãn. Trang **Hiệu năng mô hình** trình bày kết quả theo nhãn, nguồn dữ liệu và ma trận nhầm lẫn.

Trang **Lịch sử phiên** giữ tối đa 5 lần phân tích gần nhất trong bộ nhớ của trang. Có thể mở lại kết quả để tiếp tục rà soát. Lịch sử và nhãn hiệu chỉnh không được lưu vào đĩa hay máy chủ; tải lại hoặc đóng trang sẽ xóa chúng.

| Định dạng | Cấu trúc |
|---|---|
| CSV, TSV | Tự nhận diện dấu phẩy, chấm phẩy, tab hoặc `\|`. Cho phép chọn thủ công. |
| XLSX | Chọn một trang tính mỗi lần. Dùng giá trị ô đã lưu, kể cả giá trị công thức có trong bộ nhớ đệm của Excel. |
| TXT | Một bình luận mỗi dòng. |
| JSON | Mảng chuỗi hoặc mảng đối tượng phẳng. |
| JSONL, NDJSON | Một chuỗi JSON hoặc một đối tượng JSON mỗi dòng. |

Tệp giới hạn 8 MiB, 20.000 dòng, 80 cột và 600.000 ô. Mỗi bình luận tối đa 10.000 ký tự. Ứng dụng phát hiện UTF-8 hoặc UTF-16 có BOM. Với CSV cũ, có thể chọn Windows-1258 hoặc Windows-1252. Nếu Excel là `.xls` hoặc PDF/Word, cần chuyển bình luận thành bảng XLSX/CSV hoặc văn bản TXT trước khi tải. Kết quả giữ vị trí bản ghi trong bảng đọc được. Với CSV có bình luận xuống dòng trong dấu ngoặc kép, vị trí bản ghi có thể khác số dòng vật lý trong trình soạn thảo.

## Hiểu kết quả

- **Tổng quan** hiển thị số dòng, tỷ lệ ba nhãn, phân bố độ dài và nhóm theo cột đã chọn. Khi hiệu chỉnh nhãn, thống kê và bộ lọc dùng nhãn cuối cùng. Dòng lỗi và dòng trống được đánh dấu riêng.
- **Cần xem lại** đánh dấu dự đoán có hai điểm quyết định sát nhau theo ngưỡng xây dựng trên validation, hoặc văn bản không tạo được đặc trưng. Điểm này không phải xác suất và không chứng minh dự đoán đúng. Tiếng lóng, câu mỉa mai, ý kiến trái chiều và chủ đề mới có thể gây nhầm.
- **Vì sao mô hình chọn nhãn này?** ở phần bình luận lẻ liệt kê các từ/cụm từ có trọng số ủng hộ hoặc kéo về nhãn đối chiếu. Đây là giải thích gần đúng cho mô hình tuyến tính, không phải nguyên nhân khách quan hay xác suất.
- **So sánh nhãn tham chiếu** tính trên những dòng có cả nhãn tham chiếu nhận diện được và dự đoán. Tệp chưa gán nhãn chỉ có thống kê dự đoán. Nếu tệp nằm ngoài lĩnh vực huấn luyện, độ chính xác cần được đo với mẫu đã gán nhãn từ chính tệp đó.

## Huấn luyện và thư mục

Dừng ứng dụng rồi dùng `.\.venv\Scripts\python.exe train.py` để huấn luyện và xuất lại kết quả. Bước tiền xử lý dùng PyVi để tách từ tiếng Việt (từ ghép được nối bằng `_`) cho cả huấn luyện và dự đoán. Cài thư viện theo `requirements.txt` trước khi chạy. Chỉ nạp mô hình đã đóng gói hoặc do chính mình huấn luyện.

| Vị trí | Nội dung |
|---|---|
| `app.py`, `static/` | Máy chủ cục bộ, giao diện, biểu đồ và xuất CSV |
| `sentiment/importers.py`, `sentiment/batch.py` | Đọc tệp, nhận diện cột và xử lý dự đoán theo lô |
| `train.py`, `models/` | Huấn luyện và pipeline đã lưu |
| `data/`, `code/btl.ipynb` | Dữ liệu và notebook nguồn của nhóm |
| `reports/` | Báo cáo, chỉ số, dự đoán test và phiếu rà soát |

Xem [báo cáo thực nghiệm](reports/THUC_NGHIEM.md) để biết kết quả mô hình và hạn chế của dữ liệu.
