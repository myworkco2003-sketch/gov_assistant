/*!
 * ويدجت مساعد البوابة - محافظة دمشق
 *
 * الاستخدام (سطر واحد في صفحة البوابة):
 *   <script src="https://ASSISTANT_HOST/widget/assistant.js" defer></script>
 *
 * إعدادات اختيارية على وسم script:
 *   data-api="https://ASSISTANT_HOST"   عنوان الـ API (الافتراضي: نفس مصدر الملف)
 *   data-position="left" | "right"      مكان الزر (الافتراضي: left)
 */
(function () {
  'use strict';

  if (window.__govAssistantLoaded) return;
  window.__govAssistantLoaded = true;

  var script = document.currentScript;
  var scriptSrc = script && script.src ? script.src : '';
  var API = (script && script.getAttribute('data-api')) ||
            (scriptSrc ? new URL(scriptSrc).origin : '');
  API = API.replace(/\/+$/, '');
  var SIDE = (script && script.getAttribute('data-position') === 'right') ? 'right' : 'left';

  // أسئلة البداية (عدّلها حسب الحاجة)
  var CHIPS = [
    { label: 'تقديم شكوى', q: 'كيف أقدم شكوى؟' },
    { label: 'فض الختم', q: 'شو الأوراق المطلوبة لفض الختم عن مخالفة بناء؟' },
    { label: 'براءة ذمة', q: 'وين أقدم طلب براءة ذمة؟' }
  ];

  var WELCOME = 'أهلاً بك! أنا مساعد البوابة 👋\nاسألني عن خدمات المحافظة (الأوراق المطلوبة، الرسوم، الخطوات)، أو اختر من الأسئلة أدناه.';
  var ERR_DOWN = 'عذراً، الخدمة غير متاحة حالياً. يرجى المحاولة لاحقاً.';
  var ERR_GENERIC = 'عذراً، تعذّر الرد حالياً. يرجى المحاولة لاحقاً.';

  var CSS = [
    '.gva-root{font-family:inherit;direction:rtl;text-align:right;line-height:1.5}',
    '.gva-root *{box-sizing:border-box}',
    '.gva-btn{position:fixed;bottom:20px;width:56px;height:56px;border-radius:50%;border:2px solid #fae5af;background:#0d3b28;color:#fae5af;font-size:26px;cursor:pointer;z-index:2147483000;box-shadow:0 4px 14px rgba(0,0,0,.35)}',
    '.gva-left .gva-btn,.gva-left .gva-panel{left:20px}',
    '.gva-right .gva-btn,.gva-right .gva-panel{right:20px}',
    '.gva-panel{position:fixed;bottom:88px;width:360px;max-width:calc(100vw - 24px);height:520px;max-height:calc(100vh - 110px);display:none;flex-direction:column;background:#0d3b28;color:#e8f5ee;border:1px solid #2d6e47;border-radius:14px;overflow:hidden;z-index:2147483000;box-shadow:0 8px 28px rgba(0,0,0,.4)}',
    '.gva-open .gva-panel{display:flex}',
    '.gva-head{display:flex;align-items:center;justify-content:space-between;padding:12px 14px;background:#1a4d35;border-bottom:1px solid #2d6e47;font-weight:700;color:#fae5af}',
    '.gva-close{background:none;border:0;color:#fae5af;font-size:18px;cursor:pointer;opacity:.8}',
    '.gva-close:hover{opacity:1}',
    '.gva-chips{display:flex;flex-wrap:wrap;gap:6px;padding:10px 12px 6px;border-bottom:1px solid #1a4d35}',
    '.gva-chip,.gva-sug{background:rgba(185,167,121,.15);border:1px solid #fae5af;color:#fae5af;border-radius:16px;padding:3px 11px;font-size:12px;font-family:inherit;cursor:pointer;transition:background .2s,color .2s}',
    '.gva-chip:hover,.gva-sug:hover{background:#fae5af;color:#0d3b28}',
    '.gva-chip:disabled,.gva-sug:disabled{opacity:.5;cursor:default}',
    '.gva-msgs{flex:1;overflow-y:auto;padding:14px 12px;display:flex;flex-direction:column;gap:10px}',
    '.gva-row{display:flex}',
    '.gva-row.gva-user{justify-content:flex-start}',
    '.gva-row.gva-bot{justify-content:flex-end;flex-direction:row-reverse}',
    '.gva-bubble{max-width:88%;padding:9px 13px;border-radius:14px;font-size:14px;word-break:break-word}',
    '.gva-bot .gva-bubble{background:rgba(185,167,121,.15);border:1px solid #2d6e47;border-bottom-right-radius:4px}',
    '.gva-user .gva-bubble{background:#fae5af;color:#0d3b28;font-weight:600;border-bottom-left-radius:4px}',
    '.gva-sugs{display:flex;flex-wrap:wrap;gap:6px;margin-top:10px}',
    '.gva-typing{display:inline-flex;gap:4px;padding:4px 2px}',
    '.gva-typing i{width:7px;height:7px;border-radius:50%;background:#fae5af;opacity:.5;animation:gva-b 1s infinite}',
    '.gva-typing i:nth-child(2){animation-delay:.15s}.gva-typing i:nth-child(3){animation-delay:.3s}',
    '@keyframes gva-b{0%,80%,100%{transform:translateY(0)}40%{transform:translateY(-5px);opacity:1}}',
    '.gva-foot{display:flex;gap:8px;padding:10px 12px;border-top:1px solid #1a4d35;background:#0d3b28}',
    '.gva-input{flex:1;resize:none;max-height:90px;padding:8px 10px;border-radius:10px;border:1px solid #2d6e47;background:#12452f;color:#e8f5ee;font:inherit;font-size:14px}',
    '.gva-input::placeholder{color:#9bb8a8}',
    '.gva-send{border:0;border-radius:10px;background:#fae5af;color:#0d3b28;padding:0 14px;font:inherit;font-weight:700;cursor:pointer}',
    '.gva-send:disabled{opacity:.5;cursor:default}'
  ].join('\n');

  var state = { open: false, busy: false, lastServiceId: null };

  function esc(s) {
    return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;')
                    .replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }
  function fmt(s) {
    return esc(s).replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>').replace(/\n/g, '<br>');
  }
  function el(tag, cls) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    return n;
  }

  // ---------- بناء الواجهة ----------
  var style = el('style');
  style.textContent = CSS;
  document.head.appendChild(style);

  var root = el('div', 'gva-root gva-' + SIDE);
  root.setAttribute('lang', 'ar');
  root.innerHTML =
    '<button type="button" class="gva-btn" aria-label="فتح مساعد البوابة">💬</button>' +
    '<div class="gva-panel" role="dialog" aria-label="مساعد البوابة">' +
      '<div class="gva-head"><span>مساعد البوابة</span>' +
        '<button type="button" class="gva-close" aria-label="إغلاق">✕</button></div>' +
      '<div class="gva-chips"></div>' +
      '<div class="gva-msgs" aria-live="polite"></div>' +
      '<div class="gva-foot">' +
        '<textarea class="gva-input" rows="1" maxlength="500" placeholder="اكتب سؤالك هنا..."></textarea>' +
        '<button type="button" class="gva-send">إرسال</button>' +
      '</div>' +
    '</div>';
  document.body.appendChild(root);

  var btn = root.querySelector('.gva-btn');
  var closeBtn = root.querySelector('.gva-close');
  var chipsBox = root.querySelector('.gva-chips');
  var msgs = root.querySelector('.gva-msgs');
  var input = root.querySelector('.gva-input');
  var sendBtn = root.querySelector('.gva-send');
  var typingRow = null;

  // ---------- عرض الرسائل ----------
  function scrollDown() { msgs.scrollTop = msgs.scrollHeight; }

  function addMessage(text, who) {
    var row = el('div', 'gva-row gva-' + who);
    var bubble = el('div', 'gva-bubble');
    bubble.innerHTML = fmt(text);
    row.appendChild(bubble);
    msgs.appendChild(row);
    scrollDown();
    return bubble;
  }

  function showTyping() {
    typingRow = el('div', 'gva-row gva-bot');
    var bubble = el('div', 'gva-bubble');
    bubble.innerHTML = '<span class="gva-typing"><i></i><i></i><i></i></span>';
    typingRow.appendChild(bubble);
    msgs.appendChild(typingRow);
    scrollDown();
  }

  function hideTyping() {
    if (typingRow) { typingRow.remove(); typingRow = null; }
  }

  function setBusy(value) {
    state.busy = value;
    sendBtn.disabled = value;
    input.disabled = value;
    Array.prototype.forEach.call(root.querySelectorAll('.gva-chip,.gva-sug'), function (b) {
      b.disabled = value;
    });
  }

  function addSuggestions(bubble, list) {
    if (!list || !list.length) return;
    var box = el('div', 'gva-sugs');
    list.forEach(function (s) {
      var b = el('button', 'gva-sug');
      b.type = 'button';
      b.textContent = s.label;
      b.addEventListener('click', function () { openSection(s); });
      box.appendChild(b);
    });
    bubble.appendChild(box);
    scrollDown();
  }

  // ---------- الاتصال بالـ API ----------
  async function call(doFetch) {
    setBusy(true);
    showTyping();
    var data;
    try {
      var res = await doFetch();
      var body = await res.json().catch(function () { return {}; });
      data = res.ok ? body : {
        answer: typeof body.detail === 'string' ? body.detail : ERR_GENERIC
      };
    } catch (e) {
      data = { answer: ERR_DOWN };
    }
    hideTyping();
    var bubble = addMessage(data.answer ? data.answer : ERR_GENERIC, 'bot');
    if (data.service_id !== null && data.service_id !== undefined) {
      state.lastServiceId = data.service_id;
    }
    addSuggestions(bubble, data.suggestions);
    setBusy(false);
    if (state.open) input.focus();
  }

  function openSection(s) {
    if (state.busy) return;
    addMessage(s.label, 'user');
    call(function () {
      return fetch(API + '/api/services/' + encodeURIComponent(s.service_id) +
                   '/sections/' + encodeURIComponent(s.section));
    });
  }

  function send(text) {
    text = (text || '').trim();
    if (!text || state.busy) return;
    addMessage(text, 'user');
    input.value = '';
    input.style.height = 'auto';
    call(function () {
      return fetch(API + '/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: text, service_id: state.lastServiceId })
      });
    });
  }

  // ---------- فتح وإغلاق ----------
  function setOpen(value) {
    state.open = value;
    root.classList.toggle('gva-open', value);
    if (value) setTimeout(function () { input.focus(); }, 50);
  }

  CHIPS.forEach(function (c) {
    var b = el('button', 'gva-chip');
    b.type = 'button';
    b.textContent = c.label;
    b.addEventListener('click', function () { send(c.q); });
    chipsBox.appendChild(b);
  });

  btn.addEventListener('click', function () { setOpen(!state.open); });
  closeBtn.addEventListener('click', function () { setOpen(false); });
  sendBtn.addEventListener('click', function () { send(input.value); });
  input.addEventListener('keydown', function (e) {
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send(input.value); }
  });
  input.addEventListener('input', function () {
    input.style.height = 'auto';
    input.style.height = Math.min(input.scrollHeight, 90) + 'px';
  });
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' && state.open) setOpen(false);
  });

  addMessage(WELCOME, 'bot');
})();