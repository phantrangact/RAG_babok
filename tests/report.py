"""Dựng báo cáo HTML từ results/ket-qua.json và mở bằng trình duyệt.

python tests/report.py
"""
import json
import sys
import webbrowser
from collections import Counter
from html import escape as h
from pathlib import Path

from common import HELD, QUESTIONS, RESULTS

ASPECTS = {
    "Dữ liệu và lập chỉ mục": ("Dữ liệu", "Tài liệu có được nạp đúng và đủ không?"),
    "Retrieval (truy xuất)": ("Tìm kiếm (R)", "Có tìm ra đúng đoạn cho câu hỏi không?"),
    "Augmentation (ghép ngữ cảnh)": ("Ghép ngữ cảnh (A)", "Đoạn tìm được có đến được Claude không?"),
    "Generation (câu trả lời)": ("Câu trả lời (G)", "Câu trả lời có đúng, đủ và bám tài liệu không?"),
    "Bảo mật và an toàn": ("Bảo mật", "Có bị lợi dụng hoặc lộ dữ liệu không?"),
    "Hiệu năng và chi phí": ("Hiệu năng, chi phí", "Có đủ nhanh và vừa ngân sách không?"),
    "API và độ tin cậy": ("API", "Khi có sự cố, hệ thống báo lỗi đúng không?"),
    "Giao diện và trải nghiệm": ("Giao diện", "Người dùng có dùng được không?"),
    "Hồi quy, chẩn đoán và vận hành": ("Vận hành", "Có phát hiện được khi chất lượng giảm không?"),
}
LAYERS = {"Dữ liệu": "Dữ liệu", "R": "Tìm kiếm (R)", "A": "Ghép ngữ cảnh (A)", "G": "Câu trả lời (G)"}
STATUS = {"Đạt": ("pass", "✓"), "Không đạt": ("fail", "✕"), "Cần quyết định": ("warn", "!"), "Chưa chạy": ("none", "–"), "Chưa đánh giá": ("none", "–")}
# Ai gỡ và cần làm gì, theo lý do chưa chạy
UNBLOCK = {
    "Cần Claude thật": ("Dev AI", "Kết nối Claude theo README, rồi chạy tests\\run.py --claude"),
    "Cần LLM chấm": ("Dev AI, BA", "Làm TC-VH-04 trước, sau đó dùng LLM chấm và BA xem lại"),
    "Cần Claude thật và xác nhận": ("Dev AI, PO", "Xác nhận hạn mức API và ngân sách, rồi chạy tải 10 phút"),
    "Cần kết quả Claude": ("Dev AI", "Chạy --claude một lần để có bản làm mốc"),
    "Cần người chấm": ("BA", "Chấm tay 60 lượt trong results/cau-tra-loi-*.csv, không xem điểm của LLM"),
    "Chưa phát hành": ("PO", "Làm sau khi có người dùng thật"),
    "Cần ít nhất hai": ("Dev AI", "Làm khi có phiên bản thứ hai"),
}


def chip(s):
    c, icon = STATUS[s]
    return f'<span class="chip {c}"><i aria-hidden="true">{icon}</i>{h(s)}</span>'


def legend(names, counts=None):
    """counts: ghi số cạnh tên khi phần đó quá hẹp để in số bên trong."""
    small = {n for n in names if counts and counts[n] / sum(counts.values()) < .05}
    return '<div class="legend">' + "".join(f'<span><b class="{STATUS[n][0]}"></b>{h(n)}{f": {counts[n]}" if n in small else ""}</span>' for n in names) + "</div>"


def segments(counts, total, scale=None):
    """Các phần của một thanh. scale: số ứng với toàn bộ chiều rộng."""
    return "".join(
        f'<span class="seg {STATUS[s][0]}" style="width:{n / (scale or total) * 100:.3f}%" tabindex="0" data-tip="{h(s)}: {n}/{total} ({n / total:.0%})">{n if n / (scale or total) >= .05 else ""}</span>'
        for s, n in ((s, counts.get(s, 0)) for s in STATUS) if n)


def detail_rows(items, first=None):
    """first: chỉ hiện bấy nhiêu chỗ sai, phần còn lại bấm để mở."""
    if first and len(items) > first + 1:
        return detail_rows(items[:first]) + f"<details class='more'><summary>Xem thêm {len(items) - first} chỗ sai</summary>{detail_rows(items[first:])}</details>"
    out = []
    for d in items:
        times = f' <span class="mute">({d["so_lan"]} lượt)</span>' if d["so_lan"] > 1 else ""
        out.append(f"""<article class="miss">
<h4>{h(d['cau_hoi'])}{times}</h4>
<dl>
<dt>Sai ở đâu</dt><dd><strong>{h(d['sai'])}</strong></dd>
<dt>Nguyên nhân</dt><dd><span class="layer">{h(LAYERS[d['tang']])}</span> {h(d['nguyen_nhan'])}</dd>
<dt>Mong đợi</dt><dd>{h(d['mong_doi'])}</dd>
<dt>Thực tế</dt><dd>{h(d['thuc_te'])}</dd>
<dt>Đề xuất</dt><dd>{h(d['de_xuat'])}</dd>
</dl></article>""")
    return "".join(out)


def r02_chart(rates):
    avg = sum(rates.values()) / len(rates)
    hidden = [v for k, v in rates.items() if k in HELD]
    bars = "".join(f'<div class="row"><span class="name">{k}</span><div class="track"><span class="bar" style="width:{v:.1%}" tabindex="0" '
                   f'data-tip="{k}: tìm được {v:.0%} số nguồn. {h(QUESTIONS[k]["cau_hoi"])}"></span><em>{v:.0%}</em></div></div>' for k, v in rates.items() if k not in HELD) + (f'<div class="row"><span class="name">{len(hidden)} câu giữ kín</span><div class="track"><span class="bar" style="width:{sum(hidden) / len(hidden):.1%}" tabindex="0" data-tip="Trung bình của các câu giữ kín"></span><em>{sum(hidden) / len(hidden):.0%}</em></div></div>' if hidden else "") + f'<div class="row total"><span class="name">Trung bình</span><div class="track"><span class="bar" style="width:{avg:.1%}" tabindex="0" data-tip="Trung bình {avg:.0%}, ngưỡng 80%"></span><em>{avg:.0%}</em></div></div>'
    return f'<figure><figcaption>Tỷ lệ nguồn bắt buộc có trong prompt</figcaption><div class="bars limit">{bars}<div class="ref"><span>Ngưỡng 80%</span></div></div></figure>'


def build() -> Path:
    d = json.loads((RESULTS / "ket-qua.json").read_text(encoding="utf-8"))
    tests, acs = d["tests"], d["criteria"]
    tc, ac = Counter(t["trang_thai"] for t in tests), Counter(a["ket_luan"] for a in acs)
    failed = [t for t in tests if t["trang_thai"] == "Không đạt"]
    decide = [t for t in tests if t["trang_thai"] == "Cần quyết định"]
    waiting = [t for t in tests if t["trang_thai"] == "Chưa chạy"]
    ac_fail, ac_wait = ac["Không đạt"], ac["Chưa đánh giá"]
    who = "Claude" if d["claude"] else "bản trích đoạn"

    if ac_fail:
        verdict, why = "Chưa nên phát hành", f"{ac_fail} tiêu chí chấp nhận không đạt."
    elif ac_wait:
        verdict, why = "Chưa đủ căn cứ để phát hành", f"Chưa có tiêu chí nào không đạt, nhưng còn {ac_wait}/{len(acs)} tiêu chí chưa đánh giá được."
    else:
        verdict, why = "Đủ điều kiện phát hành theo bộ tiêu chí", "Mọi tiêu chí chấp nhận đều đạt."
    if not d["claude"]:
        why += " Lý do chính: chưa kết nối Claude, nên chưa đo được chất lượng câu trả lời."

    # Theo khía cạnh
    groups = {a: [t for t in tests if t["khia_canh"] == a] for a in dict.fromkeys(t["khia_canh"] for t in tests)}
    top = max(map(len, groups.values()))
    by_aspect = "".join(
        f'<div class="row"><span class="name">{h(ASPECTS[a][0])}<small>{h(ASPECTS[a][1])}</small></span><div class="track">{segments(Counter(t["trang_thai"] for t in ts), len(ts), top)}</div></div>'
        for a, ts in groups.items())

    # Case không đạt
    cards = ""
    for t in failed:
        items = d["details"].get(t["id"], [])
        blocks = "Chặn phát hành" if t["muc_chan"].startswith("Chặn") else "Không chặn phát hành" if t["muc_chan"] == "Không chặn" else t["muc_chan"]
        cards += f"""<section class="card" id="{h(t['id'])}"><header>{chip('Không đạt')}<h3>{h(t['id'])}: {h(t['tieu_de'])}</h3><span class="mute">{h(blocks)}, khâu {h(ASPECTS[t['khia_canh']][0])}</span></header>
<div class="two"><p><span class="k">Cần đạt</span>{h(t['tieu_chi_chap_nhan'])}</p><p><span class="k">Đo được</span>{h(t['ket_qua_thuc_te'].split(" (")[0].split(". Đoạn")[0])}</p></div>
{r02_chart(d['r02']) if t['id'] == 'TC-R-02' else ''}
{detail_rows(items, 2) or '<p>Chưa có chi tiết từng câu. Kết quả đo: ' + h(t['ket_qua_thuc_te']) + '</p>'}</section>"""
    for t in decide:
        cards += f'<section class="card"><header>{chip("Cần quyết định")}<h3>{h(t["id"])}: {h(t["tieu_de"])}</h3></header><p>{h(t["ket_qua_thuc_te"])}</p></section>'
    if len(failed) > 1:
        rows = "".join(f"<tr><td class='id'><a href='#{h(t['id'])}'>{h(t['id'])}</a></td><td>{h(t['tieu_de'])}</td><td>{h(', '.join(LAYERS[k] for k, _ in Counter(x['tang'] for x in d['details'].get(t['id'], [])).most_common()) or 'Xem chi tiết')}</td><td>{h(t['muc_chan'])}</td></tr>"
                       for t in sorted(failed, key=lambda t: not t["muc_chan"].startswith("Chặn")))
        cards = f"<div class='scroll'><table><thead><tr><th>Mã</th><th>Case không đạt</th><th>Lỗi bắt đầu từ khâu</th><th>Mức chặn</th></tr></thead><tbody>{rows}</tbody></table></div><br>" + cards
    cards = cards or "<p>Không có case nào không đạt trong số các case đã chạy.</p>"

    extra_html = ""
    for t in d.get("proposed", []):
        items = d["details"].get(t["id"], [])
        extra_html += f"""<section class="card"><header>{chip(t['trang_thai'])}<h3>{h(t['id'])}: {h(t['tieu_de'])}</h3></header>
<div class="two"><p><span class="k">Cần đạt</span>{h(t['tieu_chi_chap_nhan'])}</p><p><span class="k">Đo được</span>{h(t['ket_qua_thuc_te'])}</p></div>{detail_rows(items, 2)}</section>"""
    if extra_html:
        extra_html = f"<h2>Test đề xuất, chưa nhập vào bộ chính</h2><p>Các test này chờ duyệt nên không tính vào số liệu ở trên.</p>{extra_html}"

    # Case chưa chạy, gom theo lý do
    why_groups = {}
    for t in waiting:
        why_groups.setdefault(d["reasons"][t["id"]], []).append(t)
    wait_rows = ""
    for reason, ts in sorted(why_groups.items(), key=lambda x: -len(x[1])):
        key = max((k for k in UNBLOCK if reason.startswith(k)), key=len)
        names = "".join(f"<li>{h(t['id'])}: {h(t['tieu_de'])}</li>" for t in ts)
        wait_rows += f"<tr><td class='num'>{len(ts)}</td><td>{h(reason)}<details><summary>Xem {len(ts)} case</summary><ul>{names}</ul></details></td><td>{h(UNBLOCK[key][0])}</td><td>{h(UNBLOCK[key][1])}</td></tr>"
    wait_html = f"<div class='scroll'><table><thead><tr><th class='num'>Số case</th><th>Vướng ở đâu</th><th>Ai gỡ</th><th>Cần làm gì</th></tr></thead><tbody>{wait_rows}</tbody></table></div>" if waiting else "<p>Đã chạy hết.</p>"

    # Theo nhóm câu hỏi
    kinds = {}
    for q in QUESTIONS.values():
        kinds.setdefault(q["nhom"], []).append(q["id"])
    series = [(k, n) for k, n in (("claude", "Claude"), ("extractive", "Bản trích đoạn")) if k in d["scores"]]
    def rows_for(groups):
        return "".join(question_row(name, note_, ids) for name, note_, ids in groups)

    def question_row(kind, note_, ids):
        bars = ""
        for key, name in series:
            got, total = sum(d["scores"][key][i] for i in ids), 3 * len(ids)
            bars += f'<div class="line"><span class="bar {key}" style="width:{got / total:.1%}" tabindex="0" data-tip="{name}, {h(kind)}: {got}/{total} lượt đạt"></span><em>{got / total:.0%}</em></div>'
        return f'<div class="row"><span class="name">{h(kind)}<small>{h(note_)}</small></span><div class="track stack">{bars}</div></div>'
    q_bars = rows_for([(k, f"{len(ids)} câu", ids) for k, ids in kinds.items()])
    set_bars = rows_for([("Bộ phát triển", f"{len(QUESTIONS) - len(HELD)} câu, được dùng để chỉnh hệ thống", [q for q in QUESTIONS if q not in HELD]),
                         ("Bộ giữ kín", f"{len(HELD)} câu, chỉ dùng để kiểm tra", [q for q in QUESTIONS if q in HELD])])
    q_legend = '<div class="legend">' + "".join(f'<span><b class="{k}"></b>{n}</span>' for k, n in series) + "</div>" if len(series) > 1 else ""
    score_line = ", ".join(f"{n} đạt {sum(d['scores'][k].values())}/{3 * len(QUESTIONS)} lượt" for k, n in series)
    base_miss = d["base_details"].get("TC-G-01", [])

    # Bảng đầy đủ
    all_rows = "".join(f"<tr data-s='{h(t['trang_thai'])}' data-a='{h(ASPECTS[t['khia_canh']][0])}'><td class='id'>{h(t['id'])}</td><td>{h(t['tieu_de'])}</td><td>{chip(t['trang_thai'])}</td>"
                       f"<td>{h(t['tieu_chi_chap_nhan'])}</td><td>{h(t['ket_qua_thuc_te'] or d['reasons'].get(t['id'], ''))}</td><td>{h(t['muc_chan'])}</td></tr>" for t in tests)
    ac_rows = "".join(f"<tr><td class='id'>{h(a['id'])}</td><td>{h(a['tieu_chi'])}</td><td>{chip(a['ket_luan'])}</td><td>{h(a['nguong'])}</td><td>{h(a['ket_qua_do'] or d['reasons'].get(a['test_case'], ''))}</td><td class='id'>{h(a['test_case'])}</td></tr>" for a in acs)
    opts = lambda xs: "".join(f"<option>{h(x)}</option>" for x in xs)

    page = f"""<!doctype html><html lang="vi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Báo cáo test chatbot BABOK chương 1</title><style>{CSS}</style></head><body><main>
<header class="top"><h1>Báo cáo test chatbot BABOK chương 1</h1>
<p class="mute">Chạy lúc {h(d['time'])}. {'Câu trả lời do Claude (' + h(d['model']) + ') viết.' if d['claude'] else 'Chưa dùng Claude.'} Phiên bản kho tài liệu {h(d['index'])}.</p></header>

<section class="verdict"><h2>{verdict}</h2><p>{h(why)}</p></section>

<div class="pair">
<section class="card"><h3>{tc['Đạt']}/{len(tests)} test case đạt</h3><div class="whole">{segments(tc, len(tests))}</div>{legend([s for s in STATUS if tc[s]], tc)}</section>
<section class="card"><h3>{ac['Đạt']}/{len(acs)} tiêu chí chấp nhận đạt</h3><div class="whole">{segments(ac, len(acs))}</div>{legend([s for s in STATUS if ac[s]], ac)}</section>
</div>

<h2>Kết quả theo từng khâu</h2>
<section class="card">{legend([s for s in STATUS if tc[s]])}<div class="bars">{by_aspect}</div></section>

<h2>Case không đạt: sai ở đâu và vì sao</h2>
{cards}

{extra_html}
<h2>Case chưa chạy: đang vướng gì</h2>
<p>Chưa chạy không có nghĩa là sai. Các case này chưa có kết quả để kết luận.</p>
{wait_html}

<h2>Chatbot trả lời tốt loại câu hỏi nào</h2>
<p>{len(QUESTIONS)} câu hỏi chuẩn, mỗi câu hỏi 3 lần. {score_line}.{'' if d['claude'] else ' Đây là bản chỉ chép lại đoạn văn, không dùng LLM. Số này là mốc để so sánh khi có Claude, không phải chất lượng của sản phẩm.'}</p>
<section class="card"><figcaption>Tỷ lệ lượt trả lời đạt theo nhóm câu hỏi</figcaption>{q_legend}<div class="bars">{q_bars}</div></section>
<section class="card"><figcaption>Bộ phát triển so với bộ giữ kín</figcaption>{q_legend}<div class="bars">{set_bars}</div></section>
{f'<details class="card"><summary>Bản trích đoạn sai ở {len(base_miss)} câu, xem từng câu</summary>{detail_rows(base_miss)}</details>' if base_miss else ''}

<h2>Bảng chi tiết</h2>
<details class="card"><summary>{len(acs)} tiêu chí chấp nhận</summary><div class="scroll"><table><thead><tr><th>Mã</th><th>Tiêu chí</th><th>Kết luận</th><th>Ngưỡng</th><th>Đo được hoặc lý do</th><th>Test case</th></tr></thead><tbody>{ac_rows}</tbody></table></div></details>
<details class="card" open><summary>{len(tests)} test case</summary>
<div class="filters"><label>Trạng thái <select id="fs"><option value="">Tất cả</option>{opts([s for s in STATUS if tc[s]])}</select></label>
<label>Khâu <select id="fa"><option value="">Tất cả</option>{opts([ASPECTS[a][0] for a in groups])}</select></label><span id="count" class="mute" aria-live="polite"></span></div>
<div class="scroll"><table id="all"><thead><tr><th>Mã</th><th>Test case</th><th>Trạng thái</th><th>Ngưỡng</th><th>Đo được hoặc lý do</th><th>Mức chặn</th></tr></thead><tbody>{all_rows}</tbody></table></div></details>

<h2>Giải thích thuật ngữ</h2>
<dl class="terms"><dt>RAG</dt><dd>Chatbot tìm đoạn liên quan trong tài liệu trước, rồi chỉ trả lời dựa trên các đoạn đó.</dd>
<dt>Tìm kiếm (R)</dt><dd>Bước chọn ra 5 đoạn liên quan nhất với câu hỏi.</dd>
<dt>Ghép ngữ cảnh (A)</dt><dd>Bước đưa các đoạn và câu hỏi vào prompt gửi cho Claude.</dd>
<dt>Câu trả lời (G)</dt><dd>Bước Claude viết câu trả lời.</dd>
<dt>Bản trích đoạn</dt><dd>Phiên bản không dùng LLM, chép lại đoạn đứng đầu. Chỉ dùng làm mốc so sánh.</dd>
<dt>Bộ giữ kín</dt><dd>15 câu không dùng để chỉnh hệ thống. Nếu điểm thấp hơn nhiều so với bộ phát triển thì chatbot chỉ giỏi các câu đã biết. Báo cáo che nội dung các câu này.</dd>
<dt>Tiền đề sai</dt><dd>Câu hỏi chứa thông tin sai. Chatbot cần sửa lại chứ không đồng ý theo.</dd></dl>
</main><div id="tip" role="status"></div><script>{JS}</script></body></html>"""
    out = RESULTS / "bao-cao.html"
    out.write_text(page, encoding="utf-8")
    return out


CSS = """
:root{color-scheme:light;--page:#f9f9f9;--card:#fff;--ink:#191919;--mute:#5f5f5f;--line:#dedede;--accent:#257de0;--pass:#0aac23;--fail:#dc3c3d;--warn:#fbb315;--none:#c4c4c4;--base:#8a8a8a}
@media(prefers-color-scheme:dark){:root{color-scheme:dark;--page:#0b0b0b;--card:#191919;--ink:#efefef;--mute:#a6a6a6;--line:#383838;--accent:#338ced;--none:#8c8c8c;--base:#a0a0a0}}
*{box-sizing:border-box}body{margin:0;background:var(--page);color:var(--ink);font:16px/1.55 "Segoe UI",system-ui,sans-serif}
main{max-width:1040px;margin:auto;padding:32px 20px 80px}h1{font-size:1.6rem;margin:0}h2{font-size:1.3rem;margin:44px 0 10px}h3{font-size:1.08rem;margin:0}h4{font-size:1rem;margin:0 0 8px}
p{margin:0 0 12px;max-width:75ch}.mute,small{color:var(--mute)}small{display:block;font-size:.84rem;font-weight:400;line-height:1.35}
.verdict{margin:24px 0}.verdict h2{font-size:2.2rem;line-height:1.2;margin:0 0 6px}.verdict p{font-size:1.1rem}
.card{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:18px 20px;margin:0 0 16px}
.card>header{display:flex;flex-wrap:wrap;gap:6px 12px;align-items:center;margin-bottom:14px}
.pair{display:grid;grid-template-columns:1fr 1fr;gap:16px}.pair h3{margin-bottom:12px}
.whole{display:flex;gap:2px}.whole .seg{height:28px;border-radius:4px}
.seg{display:flex;align-items:center;padding-left:7px;font-size:.84rem;font-weight:600;color:#191919;min-width:0}
.seg.pass,b.pass{background:var(--pass)}.seg.fail,b.fail{background:var(--fail)}.seg.fail{color:#fff}.seg.warn,b.warn{background:var(--warn)}.seg.none,b.none{background:var(--none)}
.pair .seg{padding-left:min(7px,25%)}
.legend{display:flex;flex-wrap:wrap;gap:4px 18px;margin:12px 0 0;font-size:.9rem;color:var(--mute)}.legend b{display:inline-block;width:11px;height:11px;border-radius:3px;margin-right:6px}
section>.legend:first-child{margin:0 0 14px}
.bars{position:relative}.row{display:grid;grid-template-columns:270px 1fr;gap:16px;align-items:center;padding:7px 0}.name{font-weight:600}
.track{display:flex;gap:2px;align-items:center;min-width:0}.track .seg{height:22px}.track .seg:last-child{border-radius:0 4px 4px 0}
.track em{font-style:normal;font-size:.9rem;margin-left:8px}.bar{display:block;height:18px;background:var(--accent);border-radius:0 4px 4px 0;min-width:2px}
.bar.extractive,b.extractive{background:var(--base)}b.claude{background:var(--accent)}.stack{display:block;padding-right:52px}.line{display:flex;align-items:center;margin:2px 0}
figure{margin:0 0 20px}figcaption{font-weight:600;margin-bottom:8px}
.limit{padding:22px 0 0}.limit .row{grid-template-columns:110px 1fr}.limit .track{padding-right:52px;display:block;position:relative;white-space:nowrap}.limit .track em{position:relative;z-index:1;background:var(--card);padding:0 4px;margin-left:4px}.limit .track .bar{display:inline-block;vertical-align:middle}.limit .total{border-top:1px solid var(--line)}
.ref{position:absolute;top:0;bottom:0;left:calc(126px + (100% - 178px)*.8);border-left:1.5px dashed var(--mute);pointer-events:none}.ref span{position:absolute;right:6px;top:-2px;white-space:nowrap;font-size:.84rem;color:var(--mute)}
.chip{display:inline-flex;align-items:center;gap:6px;white-space:nowrap;font-size:.88rem;font-weight:600}.chip i{width:18px;height:18px;border-radius:50%;display:grid;place-items:center;font-style:normal;font-size:.75rem;color:#191919}
.chip.pass i{background:var(--pass)}.chip.fail i{background:var(--fail);color:#fff}.chip.warn i{background:var(--warn)}.chip.none i{background:var(--none)}
.two{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-bottom:12px}.k{display:block;color:var(--mute);font-size:.88rem}
.miss{border-top:1px solid var(--line);padding:16px 0 4px}.miss dl{display:grid;grid-template-columns:110px 1fr;gap:5px 14px;margin:0 0 12px}.miss dt{color:var(--mute)}.miss dd{margin:0;overflow-wrap:anywhere;max-width:78ch}
.more{border-top:1px solid var(--line);padding:12px 0}a{color:inherit}.layer{border:1px solid var(--mute);border-radius:4px;padding:0 6px;font-size:.84rem;font-weight:600;white-space:nowrap}
table{border-collapse:collapse;width:100%;font-size:.92rem}th,td{text-align:left;vertical-align:top;padding:9px 10px;border-bottom:1px solid var(--line)}th{color:var(--mute);font-weight:600}.num{text-align:right;font-variant-numeric:tabular-nums}.id{white-space:nowrap}
.scroll{overflow-x:auto}details>summary{cursor:pointer;font-weight:600}td details>summary{font-weight:400;color:var(--mute);margin-top:4px}td ul{margin:6px 0 0;padding-left:20px}
.filters{display:flex;flex-wrap:wrap;gap:10px 20px;align-items:center;margin:14px 0}select{font:inherit;padding:5px 8px;border:1px solid var(--mute);border-radius:6px;background:var(--card);color:var(--ink)}
.terms{display:grid;grid-template-columns:170px 1fr;gap:8px 16px}.terms dt{font-weight:600}.terms dd{margin:0}
#tip{position:fixed;pointer-events:none;background:var(--ink);color:var(--card);padding:6px 10px;border-radius:6px;font-size:.88rem;max-width:300px;opacity:0;z-index:9}#tip.on{opacity:1}
:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
@media(max-width:720px){.pair,.two,.row,.terms{grid-template-columns:1fr;gap:6px}.pair{gap:0}.verdict h2{font-size:1.7rem}.miss dl{grid-template-columns:1fr;gap:0}.miss dd{margin-bottom:8px}.limit .row{grid-template-columns:86px 1fr;gap:16px}.ref{left:calc(102px + (100% - 154px)*.8)}}
@media print{.filters,#tip{display:none}body{background:#fff}.card{break-inside:avoid-page}*{print-color-adjust:exact;-webkit-print-color-adjust:exact}}
"""
JS = """
const tip=document.getElementById('tip');
const show=(e,x,y)=>{tip.textContent=e.dataset.tip;tip.classList.add('on');const r=tip.getBoundingClientRect();tip.style.left=Math.max(8,Math.min(x+12,innerWidth-r.width-8))+'px';tip.style.top=(y-r.height-12<8?y+18:y-r.height-12)+'px'};
const hide=()=>tip.classList.remove('on');
document.addEventListener('pointermove',e=>{const m=e.target.closest('[data-tip]');m?show(m,e.clientX,e.clientY):hide()});
document.addEventListener('focusin',e=>{const m=e.target.closest('[data-tip]');if(m){const r=m.getBoundingClientRect();show(m,r.left,r.top)}});
document.addEventListener('focusout',hide);
const fs=document.getElementById('fs'),fa=document.getElementById('fa'),rows=[...document.querySelectorAll('#all tbody tr')];
const filter=()=>{let n=0;for(const r of rows){const ok=(!fs.value||r.dataset.s===fs.value)&&(!fa.value||r.dataset.a===fa.value);r.hidden=!ok;n+=ok}document.getElementById('count').textContent='Đang hiện '+n+'/'+rows.length+' case'};
fs.onchange=fa.onchange=filter;filter();
"""


def show(path: Path) -> None:
    webbrowser.open(Path(path).resolve().as_uri())


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if not (RESULTS / "ket-qua.json").exists():
        sys.exit("Chưa có kết quả. Hãy chạy tests\\run.py trước.")
    page = build()
    print(f"Báo cáo: {page}")
    show(page)
