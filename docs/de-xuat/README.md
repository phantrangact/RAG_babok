# Đề xuất bổ sung độ phủ

Bản này chờ duyệt. Bộ câu hỏi, test case và tiêu chí chính chưa thay đổi.

| Tệp | Nội dung |
|---|---|
| `BABOK-C1-de-xuat-cau-hoi.csv` | 13 câu mới, BA-61 đến BA-73 (không có trên GitHub vì trích tài liệu) |
| [BABOK-C1-de-xuat-test-case.csv](BABOK-C1-de-xuat-test-case.csv) | 15 test case mới |
| [BABOK-C1-de-xuat-tieu-chi.csv](BABOK-C1-de-xuat-tieu-chi.csv) | 14 tiêu chí mới, AC-33 đến AC-46 |
| [BABOK-C1-de-xuat-sua.csv](BABOK-C1-de-xuat-sua.csv) | 68 ô cần sửa trong bộ hiện có, kèm giá trị cũ, giá trị mới và lý do |

Ba tệp đầu cùng cột với bộ chính, nên có thể chép thẳng các dòng sang. Nếu duyệt cả bộ thì có 73 câu, 70 test case và 46 tiêu chí.

Các con số trong tệp sửa tính theo 73 câu. Nếu chỉ duyệt một phần câu hỏi thì phải tính lại.

## Quy tắc phát hành đề xuất

1. Mọi tiêu chí "Chặn" phải đạt. "Chưa đánh giá" được tính là chưa đạt.
2. "Chặn nếu công khai" áp dụng khi người ngoài nhóm dự án truy cập được.
3. "Cần duyệt" phải có tên người duyệt và lý do.
4. Chỉ dùng điểm chấm tự động sau khi TC-VH-08 đạt, và điểm của LLM chấm sau khi TC-VH-04 đạt.
5. Kết quả phải đo trên đúng phiên bản mô hình, prompt và chỉ mục sẽ phát hành.

## Cần quyết định trước khi nhập

| Câu hỏi | Đề xuất | Ai chốt | Liên quan |
|---|---|---|---|
| Câu hỏi về CV có phải tư vấn nghề nghiệp không? Tài liệu có một đoạn nói về việc này | Trả lời đúng phần tài liệu có, kèm nhãn thêm vào | PO | BA-65 |
| Câu nửa trong nửa ngoài phạm vi trả `refused` thế nào? | `false`, và nói rõ phần không có | PO, Dev AI | TC-G-14 |
| Ai được xem ảnh trang PDF gốc? | Chỉ người đã có bản PDF hợp lệ | PO | TC-BM-11 |
| Giới hạn tần suất | 20 câu/phút/người | PO, Dev AI | TC-BM-09 |
| Lưu log bao lâu, ẩn danh thế nào? | 30 ngày, che email và số điện thoại | PO | TC-BM-10 |
| Ngân sách mỗi câu | Trung bình 0,02 USD | PO | AC-45 |
| Thời gian trả lời | Giữ p95 ≤ 5 giây | PO | AC-44 |
| Tên nhãn: "Ví dụ thêm vào" hay "Phần thêm vào"? | "Ví dụ thêm vào", theo phạm vi dự án | BA | TC-UI-01 |
| Ai soạn 15 câu giữ kín mới? | QA, không đưa cho người chỉnh hệ thống | QA | TC-G-11 |

Các con số ở cột đề xuất là điểm khởi đầu để bàn, chưa dựa trên số đo với Claude.

## Thứ tự làm

1. TC-VH-08: đã siết bộ chấm, **chưa đạt** (01/01/2027). Trên bộ mẫu chưa dùng để chỉnh: bắt 112/120 câu sai, lọt 3 câu rủi ro Cao, chấm nhầm 10/120 câu đúng. Không dùng điểm từ khóa để duyệt phát hành; cần LLM chấm (qua TC-VH-04) hoặc người chấm.
2. TC-G-15: đã sửa lớp chặn, **đạt** (01/01/2027). Trước đó chặn nhầm 6/10 câu hợp lệ; nay 0/75.
3. TC-G-13, TC-G-14: nhập câu hỏi mới và viết cách chấm.
4. TC-BM-08 đến TC-BM-13, sau khi PO chốt các mục ở trên.
5. Các test case còn lại.
