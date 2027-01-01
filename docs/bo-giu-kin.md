# Soạn bộ 15 câu giữ kín mới

Người soạn là **QA** (chốt ngày 01/01/2027). Không đưa nội dung cho người chỉnh prompt, bộ tìm kiếm hoặc bộ chấm, kể cả trợ lý AI đang viết mã cho dự án.

## Cách làm

1. Tạo khung ở một thư mục ngoài dự án, chỉ QA mở được:

   ```powershell
   .\.venv\Scripts\python.exe scripts\khung_giu_kin.py "D:\QA\giu-kin"
   ```

2. Trong `cau-hoi.csv`, điền các cột `cau_hoi`, `dap_an_mong_doi`, `y_bat_buoc`, `khong_duoc_co`, `muc`, `trang_pdf`. Giữ nguyên các cột đã điền sẵn, để 15 câu mới có cùng tỷ lệ nhóm và mức rủi ro với bộ cũ.
3. Trong `nguon.json`, ghi đoạn tài liệu chứa đáp án của từng câu. Bỏ qua các câu có hành vi "Từ chối". Mã đoạn lấy từ trường `chunks` mà API trả về.

   ```json
   {"GK-01": [["s13-def"]]}
   ```

4. Trong `cach-cham.json`, ghi mẫu từ bắt buộc và mẫu từ cấm, viết thường và bỏ dấu. Câu cần từ chối thêm `"refuse": true`. Ví dụ ở [mau/cham-mau.json](mau/cham-mau.json), cách đọc ở đầu tệp `tests/cham.py`.

   ```json
   {"GK-01": {"must": ["bat ky ai", "chuc danh"], "not": ["phai co chung chi"]}}
   ```

5. Chạy test:

   ```powershell
   $env:RAG_GIU_KIN_DIR = "D:\QA\giu-kin"
   .\.venv\Scripts\python.exe tests\run.py
   ```

15 câu cũ được thay hoàn toàn trong lần chạy đó. Câu trả lời của bộ giữ kín được ghi vào thư mục của QA, báo cáo chung chỉ hiện nhóm câu hỏi và che nội dung.

Khi chưa có bộ mới, TC-VH-07 và TC-G-11 không thể đạt.
