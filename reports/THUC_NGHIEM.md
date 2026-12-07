# Báo cáo thực nghiệm phân tích cảm xúc tiếng Việt

## 1. Dữ liệu

Nhóm sử dụng phản hồi sinh viên từ UIT-VSFC và bình luận từ Vietnamese-SA-dataset. Notebook đọc 40.527 dòng, loại 36 dòng thiếu hoặc không hợp lệ, 617 dòng trùng và 430 dòng có nội dung chuẩn hóa giống nhau nhưng nhãn khác nhau. Có 39.444 dòng sau làm sạch. Ba tập không trùng chính xác theo văn bản chuẩn hóa.

| Tập | Tiêu cực | Trung tính | Tích cực | Tổng |
|---|---:|---:|---:|---:|
| Train | 12.368 | 5.854 | 11.805 | 30.027 |
| Validation | 1.587 | 745 | 1.581 | 3.913 |
| Test | 2.291 | 841 | 2.372 | 5.504 |

Mã huấn luyện kiểm tra cột văn bản chuẩn hóa bằng cùng hàm dùng khi dự đoán. Dự án dùng chuẩn hóa Unicode, loại HTML và URL, xử lý chữ lặp và một số từ viết tắt. TF-IDF theo từ dùng unigram và bigram trên chuỗi phân tách khoảng trắng. TF-IDF ký tự dùng n-gram dài 3–5 ký tự. Các phép chuẩn hóa có thể làm mất biểu cảm từ emoji và dấu câu.

## 2. Huấn luyện và chọn mô hình

So sánh 12 cấu hình TF-IDF và mô hình tuyến tính với mốc dự đoán nhãn phổ biến nhất. Chỉ học TF-IDF trên train và chọn cấu hình có Macro-F1 cao nhất trên validation. Bản nâng cấp dùng lại tập test của bản trước để so sánh; cần tập gán nhãn độc lập để đánh giá trên một nguồn mới.

| Cấu hình | Accuracy validation | Macro-F1 validation |
|---|---:|---:|
| TF-IDF từ · Logistic Regression cân bằng (đã chọn) | 80,09% | 75,87% |
| TF-IDF từ + ký tự · Logistic Regression cân bằng | 79,76% | 75,51% |
| TF-IDF từ + ký tự · Linear SVM cân bằng C=0.25 | 80,58% | 75,50% |
| TF-IDF từ · Linear SVM cân bằng C=0.25 | 80,50% | 75,04% |
| TF-IDF từ + ký tự · Linear SVM cân bằng | 79,68% | 74,65% |
| TF-IDF từ · Logistic Regression | 80,48% | 74,19% |
| TF-IDF từ + ký tự · Linear SVM cân bằng C=2 | 79,10% | 74,17% |
| TF-IDF từ + ký tự · Logistic Regression | 79,94% | 74,11% |
| TF-IDF từ · Linear SVM cân bằng | 79,27% | 74,03% |
| TF-IDF từ + ký tự · Linear SVM | 79,86% | 73,97% |
| TF-IDF từ · Linear SVM cân bằng C=2 | 78,97% | 73,84% |
| TF-IDF từ · Linear SVM | 79,53% | 73,05% |
| Dự đoán nhãn phổ biến nhất | 40,56% | 19,24% |

## 3. Kết quả kiểm thử

Accuracy **81,41%** và Macro-F1 **75,50%** trên 5.504 mẫu.

| Nhãn | Precision | Recall | F1 | Số mẫu |
|---|---:|---:|---:|---:|
| Tiêu cực | 85,17% | 88,00% | 86,56% | 2.291 |
| Trung tính | 51,57% | 54,70% | 53,09% | 841 |
| Tích cực | 89,31% | 84,53% | 86,85% | 2.372 |

| Nhãn thực tế ↓ / Dự đoán → | Tiêu cực | Trung tính | Tích cực |
|---|---:|---:|---:|
| Tiêu cực | 2.016 | 216 | 59 |
| Trung tính | 200 | 460 | 181 |
| Tích cực | 151 | 216 | 2.005 |

| Nguồn kiểm thử | Số mẫu | Accuracy | Macro-F1 |
|---|---:|---:|---:|
| UIT-VSFC | 3.157 | 87,74% | 69,37% |
| Vietnamese-SA-dataset | 2.347 | 72,90% | 72,29% |

Ngưỡng xem lại được lấy tại phân vị 20% khoảng cách giữa hai điểm quyết định cao nhất trên validation. Trên test, 997 dòng được đánh dấu theo ngưỡng. Tỷ lệ sai ở nhóm này là 47,04%, so với 12,29% ở các dòng còn lại. Ngưỡng hỗ trợ ưu tiên đọc lại, không cung cấp xác suất đúng cho từng dòng.

## 4. Rà soát nhãn và nguồn

- `label_review.csv` chứa rà soát sơ bộ 90 mẫu theo nội dung câu. Một số câu cần ngữ cảnh hoặc hướng dẫn gán nhãn gốc. Mọi nhãn đề xuất trong phiếu được giữ riêng và các số liệu thực nghiệm dùng nhãn gốc.
- `test_predictions.csv` lưu dự đoán từng mẫu test và cột `correct` để lọc lỗi. `metrics.json` chứa các chỉ số đầy đủ.
- Notebook nguồn ghi tình trạng giấy phép UIT-VSFC là chưa xác minh và ghi giấy phép Vietnamese-SA-dataset theo thông tin khai báo của nguồn. Đối chiếu điều khoản nguồn trước khi đăng bộ dữ liệu công khai.
- [UIT-VSFC](https://huggingface.co/datasets/uitnlp/vietnamese_students_feedback)
- [Vietnamese-SA-dataset](https://huggingface.co/datasets/h-i-e-u/vietnamese-SA-dataset)

## 5. Ví dụ dự đoán sai trên tập kiểm thử

| Văn bản sau chuẩn hóa | Nhãn dữ liệu | Dự đoán |
|---|---|---|
| cách mà cô tiếp cận với sinh viên | Trung tính | Tích cực |
| như vậy tụi em sẽ định hướng tốt hơn và tập trung vào những thứ cần thiết | Trung tính | Tiêu cực |
| chương trình giảng dạy cần được phân bố hợp lý và được cập nhật | Tiêu cực | Trung tính |
| tính điểm thi đua các nhóm | Tích cực | Trung tính |
