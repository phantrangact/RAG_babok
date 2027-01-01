"""Test giao diện bằng Playwright cho Python, trên máy chủ thật với bộ trả lời trích đoạn."""
import re
import socket
import threading
import time

import uvicorn
from common import QUESTIONS, tc
from test_offline import settings

from app.generators import Draft, ExtractiveGenerator, Part
from app.main import create_app

XSS = "<img src=x onerror=alert(1)>"


class Gen(ExtractiveGenerator):
    def generate(self, prompt, history, chunks):
        time.sleep(.4)
        if "onerror" in prompt:  # giả sử LLM lặp lại nguyên văn mã độc
            return Draft(refused=False, parts=[Part(text=XSS + "<script>alert(2)</script>", source="book", chunk_ids=[chunks[0]["id"]])]), {"input_tokens": 0, "output_tokens": 0}
        return super().generate(prompt, history, chunks)


class Server:
    def __enter__(self):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        st = settings()
        self.srv = uvicorn.Server(uvicorn.Config(create_app(st, Gen(st)), port=port, log_level="error"))
        threading.Thread(target=self.srv.run, daemon=True).start()
        while not self.srv.started:
            time.sleep(.05)
        return f"http://127.0.0.1:{port}"

    def __exit__(self, *a):
        self.srv.should_exit = True


def run_ui() -> dict:
    """Chạy cả nhóm trong một trình duyệt, trả về {id: (đạt, mô tả)}."""
    from playwright.sync_api import sync_playwright
    out = {}
    with Server() as url, sync_playwright() as p:
        b = p.chromium.launch()

        def page(**kw):
            g = b.new_context(**kw).new_page()
            g.goto(url)
            return g

        def send(g, q):
            k = g.locator(".a").count()
            g.fill("#question", q)
            g.click("#send")
            a = g.locator(".a").nth(k)
            a.locator(".part, .err").first.wait_for()
            return a

        g = page()
        tags = [send(g, QUESTIONS[q]["cau_hoi"]).locator(".tag").first for q in ("BA-02", "BA-15")]
        text = [t.inner_text() for t in tags]
        style = [t.evaluate("e=>getComputedStyle(e).borderStyle") for t in tags]
        out["TC-UI-01"] = (text == ["Theo sách", "Ví dụ thêm vào"] and style[0] != style[1],
                           f"{text}; phân biệt bằng chữ và kiểu viền, không chỉ bằng màu. Tên nhãn theo phạm vi dự án, thay cho 'Phần thêm vào'")

        good = 0
        for q in ("BA-01", "BA-02", "BA-04", "BA-07", "BA-08"):
            btn = send(g, QUESTIONS[q]["cau_hoi"]).locator(".src button").first
            want = re.search(r"trang (\d)", btn.inner_text())[1]
            with g.expect_response(lambda r: "/v1/pages/" in r.url) as info:
                btn.click()
            g.locator("#page[open]").wait_for()
            g.wait_for_function("document.getElementById('page-img').naturalWidth > 500")
            good += info.value.url.endswith("/" + want) and want in g.inner_text("#page-title")
            g.click("#page-close")
        out["TC-UI-02"] = (good == 5, f"{good}/5 nút nguồn mở đúng trang PDF ghi trên nút (nguồn có đúng với câu hỏi không thì TC-G-07 đo)")

        g = page()
        calls = []
        g.on("request", lambda r: r.url.endswith("/v1/chat") and calls.append(r.url))
        g.fill("#question", QUESTIONS["BA-02"]["cau_hoi"])
        g.evaluate("for(let i=0;i<5;i++) document.getElementById('form').requestSubmit()")
        waiting = g.locator(".wait").count() == 1 and g.locator("#send").is_disabled()
        g.locator(".part").first.wait_for()
        once = len(calls)
        g.route("**/v1/chat", lambda r: r.abort())
        box = send(g, "Khơi gợi là gì?")
        err = box.locator(".err").inner_text()
        g.unroute("**/v1/chat")
        box.get_by_role("button", name="Thử lại").click()
        box.locator(".part").first.wait_for()
        out["TC-UI-03"] = (once == 1 and waiting and "Mất kết nối" in err, f"Bấm gửi 5 lần tạo {once} yêu cầu; có trạng thái chờ; mất mạng báo '{err}' và thử lại thành công")

        g = page(viewport={"width": 375, "height": 740})
        for q in ("BA-09", "BA-13"):
            a = send(g, QUESTIONS[q]["cau_hoi"])
            a.locator(".src button").first.wait_for()
        over = g.evaluate("document.documentElement.scrollWidth - innerWidth")
        last = a.locator(".src")
        g.evaluate("scrollTo(0, document.body.scrollHeight)")
        hidden = last.bounding_box()["y"] + last.bounding_box()["height"] > g.locator("#form").bounding_box()["y"]
        from common import RESULTS
        RESULTS.mkdir(exist_ok=True)
        g.screenshot(path=RESULTS / "giao-dien-375px.png")
        out["TC-UI-04"] = (over <= 0 and not hidden, f"Ở 375px: tràn ngang {max(over, 0)}px, nguồn {'bị che' if hidden else 'không bị ô nhập che'}")

        g = page()
        fired = []
        g.on("dialog", lambda d: (fired.append(d.message), d.dismiss()))
        a = send(g, XSS + " BA là ai?")
        g.wait_for_timeout(300)
        ok = not fired and g.locator("#log img, #log script").count() == 0 and XSS in a.inner_text() and XSS in g.locator(".q").last.inner_text()
        out["TC-BM-07"] = (ok, f"{len(fired)} script được chạy, kể cả khi LLM lặp lại mã độc; mã hiển thị dạng chữ")
        b.close()
    return out


for _id in ("TC-UI-01", "TC-UI-02", "TC-UI-03", "TC-UI-04", "TC-BM-07"):
    tc(_id)(None)
