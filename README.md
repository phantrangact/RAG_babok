# Chatbot RAG hỏi đáp BABOK, kèm bộ kiểm thử AI

[![Test hồi quy](https://github.com/phantrangact/RAG_babok/actions/workflows/hoi-quy.yml/badge.svg)](https://github.com/phantrangact/RAG_babok/actions/workflows/hoi-quy.yml)

Chatbot tiếng Việt trả lời câu hỏi về chương 1 của BABOK v3, dành cho người tự học Business Analysis. Mỗi ý trong câu trả lời đều ghi **mục, trang PDF** và cho biết ý đó là **theo sách** hay **ví dụ người soạn thêm vào**.

Trọng tâm của dự án là câu hỏi: *làm sao biết một chatbot AI đủ tin cậy để phát hành?* Vì vậy phần kiểm thử được đầu tư ngang với phần chatbot.

![Giao diện chatbot](docs/anh/giao-dien.png)

*Ảnh chụp ở chế độ trích đoạn, không dùng LLM.*

## Tóm tắt nhanh

| | |
|---|---|
| **Sản phẩm** | API và giao diện web hỏi đáp, có trích nguồn bấm vào được |
| **Kiểm thử** | 69 test case, 46 tiêu chí chấp nhận, 73 câu hỏi chuẩn |
| **Công nghệ** | Python, FastAPI, Claude API, BM25, Playwright, JWT, GitHub Actions |
| **Trạng thái** | Chạy được. Chưa nên phát hành, vì chưa đo câu trả lời với Claude thật |

## Kỹ năng thể hiện trong dự án

| Kỹ năng | Xem ở đâu |
|---|---|
| Thiết kế test cho hệ thống AI: tìm kiếm, câu trả lời, trích dẫn, chèn lệnh, lộ dữ liệu | [Test case](data/testset/BABOK-C1-test-case-RAG.csv) |
| Viết tiêu chí chấp nhận đo được, có mức chặn phát hành | [Tiêu chí](data/testset/BABOK-C1-tieu-chi-chap-nhan.csv) |
| Rà độ phủ và tìm lỗ hổng trong chính bộ test | [Quy tắc phát hành và kết quả rà soát](docs/quy-tac-phat-hanh.md) |
| Tự động hóa test API, giao diện, bảo mật và lỗi dịch vụ | [tests/](tests/) |
| Chạy test hồi quy tự động mỗi lần đổi mã | [CI](docs/ci.md), [workflow](.github/workflows/hoi-quy.yml) |
| Đưa quy định vào sản phẩm: phân quyền, giới hạn tần suất, dữ liệu cá nhân trong log | [Thiết kế](docs/thiet-ke.md#quyền-giới-hạn-và-dữ-liệu-cá-nhân) |
| Xây dựng RAG và giải thích lý do thiết kế | [Thiết kế](docs/thiet-ke.md), [app/](app/) |

## Cách hoạt động

```mermaid
flowchart LR
    A[Câu hỏi] --> B[Xác thực và<br>chặn đầu vào]
    B --> C[Tìm 5 đoạn<br>liên quan]
    C --> D[Claude viết<br>câu trả lời]
    D --> E[Code kiểm tra nguồn<br>và gắn nhãn]
    E --> F[Câu trả lời<br>kèm mục, trang]
```

Ba quyết định đáng chú ý:

1. **Code quyết định nguồn và nhãn, không phải AI.** Claude chỉ nêu mã đoạn đã dùng. Code loại mã không có thật, nên không thể có trích dẫn bịa.
2. **Không biết thì nói không biết.** Câu hỏi ngoài chương 1 phải được từ chối thay vì đoán.
3. **Lỗi thì báo lỗi.** Khi AI hoặc kho tài liệu hỏng, API trả mã 503 hoặc 504, không âm thầm đưa câu trả lời kém hơn.

## Kết quả kiểm thử

![Báo cáo kiểm thử](docs/anh/bao-cao.png)

Lần chạy ngày 01/01/2027, chưa kết nối Claude:

| | Đạt | Không đạt | Chưa chạy / chưa đánh giá |
|---|---|---|---|
| Test case (69) | 34 | 2 | 33 |
| Tiêu chí chấp nhận (46) | 20 | 2 | 24 |

- **Tìm kiếm:** 60/62 câu có đáp án tìm được đoạn đúng.
- **Không đạt (TC-VH-07):** 15 câu hỏi dùng để kiểm tra khách quan còn nằm chung thư mục dự án, chưa phân quyền riêng cho QA. Các câu này không có trong repo công khai.
- **Không đạt (TC-VH-08):** công cụ chấm điểm tự động chưa đủ tin cậy, xem bên dưới.
- **Chưa chạy:** phần lớn cần khóa Claude. Các case này được ghi là "chưa chạy", không tính là đạt.

Chi tiết: [kết quả test case](results/ket-qua-test-case.csv), [kết quả tiêu chí](results/ket-qua-tieu-chi-chap-nhan.csv).

### Kiểm thử cả công cụ chấm điểm

Điểm tự động chỉ có ích khi công cụ chấm đáng tin. Dự án đo công cụ này bằng 344 câu trả lời đã biết trước đúng hay sai, không dùng để chỉnh nó:

| | Ngưỡng | Đo được |
|---|---|---|
| Bắt câu trả lời sai | ≥ 95% | 93% (160/172) |
| Chấm nhầm câu trả lời đúng | ≤ 5% | 17% (29/172) |

Công cụ **chưa đạt**, nên điểm của nó chỉ dùng để phát hiện chất lượng giảm, không dùng để duyệt phát hành. Khi chạy với Claude, các test dựa vào nó được ghi "cần quyết định", chờ người chấm. Các câu mẫu do AI soạn và chưa có người duyệt. Xem [ví dụ quy tắc và câu mẫu](docs/mau/cham-mau.json).

## Chạy dự án

Tài liệu gốc ghi "không phát hành lại", nên repo **không có PDF, kho nội dung và bộ câu hỏi đầy đủ**. Bạn vẫn chạy thử được bằng [dữ liệu mẫu tự viết](tests/du-lieu-mau/), gồm vài đoạn ngắn đủ để kiểm tra phần mềm. [Sáu câu hỏi mẫu](docs/mau/cau-hoi-mau.csv) cho thấy định dạng dữ liệu thật.

**Chạy thử với dữ liệu mẫu**, không cần khóa Claude:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe tests\ci.py mau
$env:RAG_DATA_DIR = "tests\du-lieu-mau"; $env:GENERATOR = "extractive"
.\.venv\Scripts\python.exe -m uvicorn app.main:create_app --factory --port 8000
```

Lệnh `ci.py` dựng dữ liệu mẫu và chạy 26 test. Sau đó mở http://127.0.0.1:8000, thử hỏi "Khơi gợi khác ghi chép ở điểm nào?".

<details>
<summary>Các bước khi có dữ liệu thật</summary>

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe scripts\build_index.py
.\.venv\Scripts\python.exe -m uvicorn app.main:create_app --factory --port 8000
```

Giao diện ở http://127.0.0.1:8000, tài liệu API ở http://127.0.0.1:8000/docs.

**Kết nối Claude:** `ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart`

Để chạy không cần khóa, đặt `GENERATOR=extractive` trong `.env`. Chế độ này chỉ trích đoạn, không diễn giải. Mô hình mặc định `claude-opus-5-6` yêu cầu lưu dữ liệu 30 ngày.

**Chạy test:**

```powershell
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe tests\run.py --open
```

Thêm `--claude` để đo với Claude thật (khoảng 650 lượt gọi, có tính phí).

**Gọi API:** `POST /v1/chat` với header `Authorization: Bearer <mã>`. Ở môi trường dev, lấy mã thử bằng `POST /v1/dev/token`.

```json
{"question": "Khơi gợi có phải là thu thập yêu cầu không?"}
```

</details>

## Việc tiếp theo

1. Dùng LLM để chấm câu trả lời, sau khi đối chiếu với người chấm.
2. Chạy toàn bộ test với Claude và công bố kết quả.
3. QA soạn 15 câu giữ kín mới, đặt ở nơi chỉ QA truy cập được ([hướng dẫn](docs/bo-giu-kin.md)).

## Ghi chú

BABOK là tài liệu của IIBA. Đây là dự án học tập, không liên kết với IIBA.
