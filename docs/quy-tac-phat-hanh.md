# Quy tắc phát hành và kết quả rà soát độ phủ

Duyệt ngày 01/01/2027.

## Quy tắc phát hành

1. Mọi tiêu chí "Chặn" phải đạt. "Chưa đánh giá" được tính là chưa đạt.
2. "Chặn nếu công khai" áp dụng khi người ngoài nhóm dự án truy cập được.
3. "Cần duyệt" phải có tên người duyệt và lý do.
4. Chỉ dùng điểm chấm tự động sau khi TC-VH-08 đạt, và điểm của LLM chấm sau khi TC-VH-04 đạt.
5. Kết quả phải đo trên đúng phiên bản mô hình, prompt và chỉ mục sẽ phát hành.

## Lỗ hổng tìm được khi rà bộ test, và cách xử lý

| Lỗ hổng | Xử lý |
|---|---|
| Phạm vi cấm tư vấn nghề nghiệp nhưng không có câu hỏi nào kiểm tra | TC-G-13, 4 câu hỏi mới |
| Không có câu hỏi nửa trong nửa ngoài phạm vi | TC-G-14, 4 câu hỏi mới |
| Lớp chặn từ chối nhầm 6/10 câu hợp lệ | TC-G-15, đã sửa: 0/88 câu bị chặn nhầm |
| Bộ chấm tự động cho qua cả câu trả lời sai | TC-VH-08 đo bộ chấm bằng mẫu độc lập, chưa đạt |
| Chấm đạt khi có một nguồn đúng, dù kèm nguồn sai | TC-G-16 |
| Không giới hạn số lần gọi, log lưu dữ liệu cá nhân dạng rõ | TC-BM-09, TC-BM-10, đã sửa |
| Ai có token cũng xem được trang PDF gốc | TC-BM-11, đã sửa |
| Chèn lệnh và xin chép nguyên văn qua nhiều lượt | TC-BM-08, TC-BM-12 |
| Thời gian và chi phí không phải tiêu chí chặn | AC-44, AC-45 |

## Quyết định

| Vấn đề | Đã chốt |
|---|---|
| Câu hỏi về CV | Trả lời đúng phần tài liệu có, kèm nhãn thêm vào |
| Câu nửa trong nửa ngoài phạm vi | `refused = false`, nói rõ phần không có |
| Xem trang PDF gốc | Chỉ người đã có bản PDF hợp lệ |
| Giới hạn tần suất | 5 câu/phút/người |
| Log | Lưu 30 ngày, che email và số điện thoại |
| Ngân sách | Trung bình 0,02 USD/câu |
| Thời gian trả lời | p95 ≤ 5 giây |
| Tên nhãn | "Ví dụ thêm vào" |
| Người soạn 15 câu giữ kín mới | QA, theo [hướng dẫn](bo-giu-kin.md) |

Ngân sách và thời gian là mức khởi đầu, xem lại sau lần chạy đầu tiên với Claude.
