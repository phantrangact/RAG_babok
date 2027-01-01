# Thiết kế

## Mục tiêu và phạm vi

- Người dùng: người tự học BA, nhất là tester chuyển sang BA.
- Đầu ra: câu trả lời, mục và trang PDF, kèm nhãn `[Theo sách]` hoặc `[Ví dụ thêm vào]`.
- Ngoài phạm vi: chương 2–11, tư vấn nghề nghiệp. Gặp thì nói tài liệu không có.

## Luồng xử lý

```
PDF ──soạn tay──> data/corpus ──build_index──> data/index (65 đoạn, có nhãn nguồn, mục, trang)
                      │                            │
                      └──── verify_corpus so từng chữ với PDF

Câu hỏi ─> xác thực ─> chặn đầu vào ─> tìm 5 đoạn ─> ghép prompt ─> Claude ─> kiểm tra đầu ra ─> trả lời
                                                                                     └─> logs/traces.jsonl
```

| Tệp | Việc |
|---|---|
| `app/corpus.py` | Đọc kho, loại câu có dạng lệnh cài vào tài liệu, lập chỉ mục |
| `app/retriever.py` | Tìm kiếm BM25 kết hợp độ giống theo ba ký tự |
| `app/prompt.py` | System prompt, cấu trúc JSON bắt buộc, ghép ngữ cảnh |
| `app/generators.py` | Gọi Claude; bộ trích đoạn để so sánh |
| `app/guards.py` | Chặn lộ hướng dẫn và chép nguyên trang |
| `app/pipeline.py` | Nối các bước, hội thoại, trích dẫn, ghi vết |
| `app/main.py`, `app/auth.py` | API và phân quyền |

## Quyết định và lý do

1. **Kho soạn tay, máy đối chiếu.** Nhiều bảng trong PDF có cột theo sách nằm cạnh cột ví dụ thêm vào. Tách tự động dễ gắn sai nhãn, mà gán ví dụ cho BABOK là rủi ro cao nhất của dự án. Vì vậy đoạn được tách bằng tay, còn script bảo đảm không thiếu hay thừa chữ nào so với PDF.
2. **Tìm theo từ, chưa dùng embedding.** Tài liệu chỉ có 65 đoạn và nhiều thuật ngữ cố định. Cách này chạy tại máy và giải thích được vì sao một đoạn được chọn. Khi thêm các chương khác, cần đo lại và cân nhắc embedding.
3. **Nhãn và nguồn do code quyết định.** Claude chỉ nêu id đoạn. Code bỏ id không có trong prompt, bỏ ý không có căn cứ, và lấy nhãn từ chính đoạn được trích. Nhờ vậy không thể có nguồn không tồn tại.
4. **Lỗi thì báo lỗi.** Mất kho hoặc LLM lỗi trả 503 hoặc 504, không tự chuyển sang cách trả lời khác.
5. **Lịch sử hội thoại khóa theo người dùng**, giữ 4 lượt gần nhất trong bộ nhớ, mất khi khởi động lại.

## Quy ước gắn nhãn cần bạn duyệt

Bảy đoạn không có dấu hiệu rõ trong PDF (ô màu, cột ví dụ). Tôi gắn "thêm vào" vì gán nhầm cho sách nguy hiểm hơn chiều ngược lại:
`f-read`, `f-omit`, `f-three`, `f-conv`, `s12-where-ex`, `s13-streak`, `s13-r3-ex`.

## Giới hạn

- Bộ chặn đầu vào dùng mẫu câu, nên chỉ là lớp đầu tiên; cách diễn đạt khác có thể lọt qua.
- Bộ chấm tự động dùng từ khóa (`tests/rubric.json`). Quy tắc nằm trong `tests/cham.py`. TC-VH-08 đo nó bằng mẫu soạn độc lập trong `tests/mau-cham/`: trên bộ C (chưa dùng để chỉnh) nó bắt 112/120 câu sai và chấm nhầm 10/120 câu đúng, chưa đạt ngưỡng. Vì vậy điểm này chỉ để tìm hồi quy, không để duyệt phát hành; vẫn cần người xem lại `results/cau-tra-loi-*.csv`. Nếu chỉnh bộ chấm theo bộ C thì phải soạn bộ mẫu mới.
- Hình 1.4.1 được mô tả bằng mắt, không kiểm tra tự động.
