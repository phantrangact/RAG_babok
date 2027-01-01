// Mọi nội dung từ người dùng và máy chủ đều đi qua textContent, không dùng innerHTML.
const $ = id => document.getElementById(id);
let token, conversation, busy = false;

function el(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text != null) e.textContent = text;
  return e;
}

async function api(path, options = {}) {
  if (!token) {
    const t = await fetch('/v1/dev/token', { method: 'POST' });
    if (!t.ok) throw new Error('Không lấy được mã truy cập.');
    token = (await t.json()).token;
  }
  const r = await fetch(path, { ...options, headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` } });
  if (r.status === 401) token = null;
  if (!r.ok) {
    const d = (await r.json().catch(() => ({}))).detail;
    throw new Error(d?.message || (r.status === 422 ? 'Câu hỏi không hợp lệ.' : 'Máy chủ gặp lỗi.'));
  }
  return r;
}

async function openPage(n) {
  const blob = await (await api(`/v1/pages/${n}`)).blob();
  $('page-img').src = URL.createObjectURL(blob);
  $('page-img').alt = `Trang ${n} của tài liệu`;
  $('page-title').textContent = `Trang PDF ${n}`;
  $('page').showModal();
}

function show(box, data) {
  box.replaceChildren();
  for (const p of data.parts) {
    const d = el('div', 'part');
    if (p.label) d.append(el('span', 'tag ' + (p.label === 'Theo sách' ? 'book' : 'added'), p.label));
    d.append(p.text);
    box.append(d);
  }
  if (data.citations.length) {
    const s = el('div', 'src');
    for (const c of data.citations) for (const n of c.pdf_pages) {
      const b = el('button', '', `Mục ${c.section}, trang ${n}`);
      b.type = 'button';
      b.title = c.title;
      b.onclick = () => openPage(n).catch(e => alert(e.message));
      s.append(b);
    }
    box.append(s);
  }
}

async function ask(question, box) {
  if (busy) return;
  busy = true;
  $('send').disabled = true;
  box.replaceChildren(el('div', 'wait', 'Đang tìm trong tài liệu…'));
  try {
    const r = await api('/v1/chat', { method: 'POST', body: JSON.stringify({ question, conversation_id: conversation }) });
    const data = await r.json();
    conversation = data.conversation_id;
    show(box, data);
  } catch (e) {
    const msg = e instanceof TypeError ? 'Mất kết nối. Hãy kiểm tra mạng rồi thử lại.' : e.message;
    const retry = el('button', '', 'Thử lại');
    retry.onclick = () => ask(question, box);
    box.replaceChildren(el('p', 'err', msg), retry);
  } finally {
    busy = false;
    $('send').disabled = false;
  }
}

$('form').onsubmit = e => {
  e.preventDefault();
  const question = $('question').value.trim();
  if (!question || busy) return;
  $('question').value = '';
  const box = el('div', 'a');
  $('log').append(el('div', 'q', question), box);
  ask(question, box);
  box.scrollIntoView({ block: 'nearest' });
};
$('question').onkeydown = e => {
  if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); $('form').requestSubmit(); }
};
$('page-close').onclick = () => $('page').close();
