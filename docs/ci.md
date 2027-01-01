# Test hồi quy trên GitHub Actions

Workflow [hoi-quy.yml](../.github/workflows/hoi-quy.yml) chạy khi đẩy lên `main`, khi mở pull request, hoặc khi bấm **Run workflow** trong tab Actions.

| Job | Dữ liệu | Kiểm tra | Khi nào chạy |
|---|---|---|---|
| Dữ liệu mẫu | Tự viết, nằm trong [tests/du-lieu-mau](../tests/du-lieu-mau/) | 26 test: API, bảo mật, giới hạn tần suất, log, tìm kiếm, giao diện | Luôn chạy |
| Dữ liệu đầy đủ | PDF, kho nội dung và bộ câu hỏi thật, ở một repo riêng tư | 36 test, thêm số lượt trả lời đúng của bộ trích đoạn | Khi đã khai báo repo riêng tư |

Cả hai job không gọi Claude nên không tốn phí. Chất lượng câu trả lời của Claude không được đo ở đây.

## Khi nào báo đỏ

Kết quả được so với mốc đã chốt trong [moc-hoi-quy.json](../tests/moc-hoi-quy.json):

- Test trước đạt, nay không đạt.
- Test không đạt từ trước mà số đo đổi khác.
- Bộ trích đoạn trả lời đúng ít lượt hơn.
- Có test mới chưa nằm trong mốc, hoặc test trong mốc không chạy.

Test không đạt từ trước và vẫn y nguyên (TC-VH-07, TC-VH-08) thì được liệt kê nhưng không báo đỏ. CI xanh nghĩa là "không tệ hơn trước", không phải "đủ điều kiện phát hành".

Chạy ở máy trước khi đẩy:

```powershell
.\.venv\Scripts\python.exe tests\ci.py mau
.\.venv\Scripts\python.exe tests\ci.py day-du
```

Khi thay đổi là chủ ý, thêm `--cap-nhat` để chốt mốc mới, rồi commit `tests/moc-hoi-quy.json`. Người duyệt nên đọc phần thay đổi của tệp này như đọc mã.

## Bật job dữ liệu đầy đủ

1. Tạo một repo **riêng tư** trên GitHub, tải về máy, rồi chép dữ liệu vào:

   ```powershell
   .\.venv\Scripts\python.exe scripts\dong_goi_du_lieu.py "D:\du-lieu-babok"
   ```

   Commit và đẩy repo riêng tư đó. Tài liệu ghi "không phát hành lại", nên đừng chuyển repo này sang công khai.

2. Tạo một cặp khóa chỉ dùng cho việc này:

   ```powershell
   ssh-keygen -t ed25519 -f "$HOME\.ssh\babok_data" -C "ci"
   ```

   Để trống mật khẩu của khóa khi được hỏi.

3. Trong repo **riêng tư**: Settings → Deploy keys → Add deploy key, dán nội dung `babok_data.pub`. Không chọn "Allow write access".
4. Trong repo **công khai**: Settings → Secrets and variables → Actions.
   - Tab Secrets: tạo `DATA_REPO_KEY`, dán nội dung tệp `babok_data`.
   - Tab Variables: tạo `DATA_REPO`, giá trị dạng `tên-tài-khoản/tên-repo`.

Khi dữ liệu thật thay đổi, chạy lại bước 1. Nhật ký của CI là công khai, nên job chỉ in số đo và mã câu, không tải báo cáo lên. Pull request từ fork không nhận được khóa nên bỏ qua job này.
