'use strict';

/* ==========================================
   GLOBAL STATE
   ========================================== */
const App = {
  history: [],
  isLoading: false,
  mode: 'chat',
  isFullChat: false,
  selectedSubject: null,
  selectedSemester: 'S1',
  selectedFiles: [],
};

/* ==========================================
   UTILITIES
   ========================================== */
function now() {
  return new Date().toLocaleTimeString('ar-DZ', { hour: '2-digit', minute: '2-digit' });
}

function isArabic(text) {
  return /[\u0600-\u06FF]/.test(text);
}

function escapeHtml(text) {
  return text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;');
}

function formatMd(raw) {
  let text = raw;

  // Code blocks first
  text = text.replace(/```([\s\S]*?)```/g, (_, code) =>
    `<pre><code>${escapeHtml(code.trim())}</code></pre>`
  );

  // Inline code
  text = text.replace(/`([^`]+)`/g, '<code>$1</code>');

  // Headers
  text = text.replace(/^### (.+)$/gm, '<h3>$1</h3>');
  text = text.replace(/^## (.+)$/gm, '<h2>$1</h2>');
  text = text.replace(/^# (.+)$/gm, '<h1>$1</h1>');

  // Bold
  text = text.replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>');
  text = text.replace(/__(.+?)__/g, '<strong>$1</strong>');

  // Italic
  text = text.replace(/\*(.+?)\*/g, '<em>$1</em>');

  // Horizontal rules
  text = text.replace(/^═+$/gm, '<hr>');
  text = text.replace(/^─+$/gm, '<hr>');

  // Split into blocks
  const blocks = text.split(/\n{2,}/);
  const html = blocks.map(block => {
    block = block.trim();
    if (!block) return '';
    if (block.startsWith('<h') || block.startsWith('<pre') || block.startsWith('<hr')) return block;

    // Bullet list
    if (/^[-•◾✅⚠️🔴🟡🟢📝💡]\s/.test(block) || block.split('\n').every(l => /^[-•]\s/.test(l.trim()) || !l.trim())) {
      const lines = block.split('\n').filter(l => l.trim());
      const items = lines.map(l => `<li>${l.replace(/^[-•◾]\s*/, '').trim()}</li>`).join('');
      return `<ul>${items}</ul>`;
    }

    // Numbered list
    if (/^\d+[.)]\s/.test(block)) {
      const lines = block.split('\n').filter(l => l.trim());
      const items = lines.map(l => `<li>${l.replace(/^\d+[.)]\s*/, '').trim()}</li>`).join('');
      return `<ol>${items}</ol>`;
    }

    return `<p>${block.replace(/\n/g, '<br>')}</p>`;
  });

  return html.join('');
}

function scrollBottom() {
  const wrap = document.getElementById('messagesWrap');
  if (wrap) wrap.scrollTop = wrap.scrollHeight;
}

/* ==========================================
   CHAT CORE
   ========================================== */
function addUserMsg(text) {
  const wrap = document.getElementById('messagesWrap');
  if (!wrap) return;
  const dir = isArabic(text) ? 'rtl' : 'ltr';
  const div = document.createElement('div');
  div.className = 'msg user';
  div.innerHTML = `
    <div class="msg-av">أنا</div>
    <div class="msg-content">
      <div class="msg-bubble" dir="${dir}">${escapeHtml(text).replace(/\n/g, '<br>')}</div>
      <div class="msg-time">${now()}</div>
    </div>`;
  wrap.appendChild(div);
  scrollBottom();
}

function addAiMsg(html) {
  const wrap = document.getElementById('messagesWrap');
  if (!wrap) return;
  const div = document.createElement('div');
  div.className = 'msg ai';
  div.innerHTML = `
    <div class="msg-av">✦</div>
    <div class="msg-content">
      <div class="msg-bubble">${html}</div>
      <div class="msg-time">${now()}</div>
    </div>`;
  wrap.appendChild(div);
  scrollBottom();
  return div;
}

function showTyping() {
  const wrap = document.getElementById('messagesWrap');
  if (!wrap) return null;
  const div = document.createElement('div');
  div.className = 'msg ai typing-msg';
  div.id = 'typingIndicator';
  div.innerHTML = `
    <div class="msg-av">✦</div>
    <div class="msg-content">
      <div class="msg-bubble">
        <span class="typing-dot"></span>
        <span class="typing-dot"></span>
        <span class="typing-dot"></span>
      </div>
    </div>`;
  wrap.appendChild(div);
  scrollBottom();
  return div;
}

function removeTyping() {
  const el = document.getElementById('typingIndicator');
  if (el) el.remove();
}

function removeWelcome() {
  const wc = document.getElementById('welcomeCard');
  if (wc) wc.remove();
}

async function sendMsg() {
  if (App.isLoading) return;
  const input = document.getElementById('msgInput');
  if (!input) return;
  const text = input.value.trim();
  if (!text) return;

  const subjectId = typeof SUBJECT_ID !== 'undefined' ? SUBJECT_ID : '';
  if (!subjectId) return;

  input.value = '';
  autoGrow(input);
  removeWelcome();
  addUserMsg(text);
  App.history.push({ role: 'user', content: text });

  App.isLoading = true;
  document.getElementById('sendBtn').disabled = true;
  showTyping();

  try {
    const res = await fetch('/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        message: text,
        subject_id: subjectId,
        history: App.history.slice(-14),
        mode: App.mode,
      }),
    });
    const data = await res.json();
    removeTyping();

    const content = data.error ? `⚠️ **خطأ**: ${data.error}` : data.response;
    addAiMsg(formatMd(content));

    if (!data.error) {
      App.history.push({ role: 'assistant', content: data.response });
      if (App.history.length > 24) App.history = App.history.slice(-24);
    }
  } catch (err) {
    removeTyping();
    addAiMsg(formatMd('⚠️ **خطأ في الاتصال**. تحقق من الإنترنت والسيرفر ثم حاول مجدداً.'));
  }

  App.isLoading = false;
  document.getElementById('sendBtn').disabled = false;
  input.focus();
}

function quickAsk(text) {
  const input = document.getElementById('msgInput');
  if (input) { input.value = text; sendMsg(); }
}

function onKey(e) {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault();
    sendMsg();
  }
  // Update char count
  const cc = document.getElementById('charCount');
  if (cc) {
    const len = e.target.value.length;
    cc.textContent = len > 0 ? `${len} حرف` : '';
  }
}

function autoGrow(el) {
  el.style.height = 'auto';
  el.style.height = Math.min(el.scrollHeight, 120) + 'px';
  const cc = document.getElementById('charCount');
  if (cc) cc.textContent = el.value.length > 0 ? `${el.value.length} حرف` : '';
}

/* ==========================================
   MODE SWITCHER
   ========================================== */
const MODE_HINTS = {
  chat:     '💬 وضع المحادثة — اسأل عن أي موضوع في المادة',
  explain:  '📖 وضع الشرح المعمق — سيشرح نور بالتفصيل مع أمثلة',
  exercise: '✏️ وضع التمارين — سيولّد نور تمارين تطبيقية',
};

function setMode(mode, btn) {
  App.mode = mode;
  document.querySelectorAll('.mode-tab').forEach(t => t.classList.remove('active'));
  if (btn) btn.classList.add('active');
  const hint = document.getElementById('modeHint');
  if (hint) hint.textContent = MODE_HINTS[mode] || MODE_HINTS.chat;
  const input = document.getElementById('msgInput');
  if (input) {
    const placeholders = {
      chat: 'اكتب سؤالك هنا...',
      explain: 'اكتب الموضوع الذي تريد شرحاً معمقاً له...',
      exercise: 'اكتب الموضوع الذي تريد تمارين عليه...',
    };
    input.placeholder = placeholders[mode] || 'اكتب سؤالك هنا...';
    input.focus();
  }
}

/* ==========================================
   CLEAR CHAT
   ========================================== */
function clearChat() {
  if (!confirm('هل أنت متأكد من مسح المحادثة؟')) return;
  App.history = [];
  const wrap = document.getElementById('messagesWrap');
  if (!wrap) return;
  wrap.innerHTML = '';
  const subjectName = typeof SUBJECT_NAME !== 'undefined' ? SUBJECT_NAME : 'المادة';
  const subjectIcon = document.querySelector('.ai-orb-icon')?.textContent || '✦';
  const wc = document.createElement('div');
  wc.className = 'welcome-card';
  wc.id = 'welcomeCard';
  wc.innerHTML = `
    <div class="wc-icon">${subjectIcon}</div>
    <h2 class="wc-title">تم مسح المحادثة ✓</h2>
    <p class="wc-text">يمكنك البدء بسؤال جديد في مادة <strong>${subjectName}</strong>.</p>`;
  wrap.appendChild(wc);
}

/* ==========================================
   FULL CHAT TOGGLE
   ========================================== */
function toggleFullChat() {
  App.isFullChat = !App.isFullChat;
  const chat = document.getElementById('chatPanel');
  const pdf = document.getElementById('pdfPanel');
  const grip = document.getElementById('resizeGrip');
  const icon = document.getElementById('expandIcon');
  if (!chat) return;

  if (App.isFullChat) {
    chat.classList.add('chat-full');
    if (pdf) pdf.style.display = 'none';
    if (grip) grip.style.display = 'none';
    if (icon) icon.innerHTML = `<polyline points="4 14 10 14 10 20"/><polyline points="20 10 14 10 14 4"/><line x1="10" y1="14" x2="3" y2="21"/><line x1="21" y1="3" x2="14" y2="10"/>`;
  } else {
    chat.classList.remove('chat-full');
    if (pdf) pdf.style.display = 'flex';
    if (grip) grip.style.display = 'flex';
    if (icon) icon.innerHTML = `<polyline points="15 3 21 3 21 9"/><polyline points="9 21 3 21 3 15"/><line x1="21" y1="3" x2="14" y2="10"/><line x1="3" y1="21" x2="10" y2="14"/>`;
  }
}

/* ==========================================
   PDF SWITCHER
   ========================================== */
function switchPdf(filename, btn) {
  const subjectId = typeof SUBJECT_ID !== 'undefined' ? SUBJECT_ID : '';
  const frame = document.getElementById('pdfFrame');
  if (frame) frame.src = `/pdf/${subjectId}/${encodeURIComponent(filename)}#toolbar=1&navpanes=0`;
  document.querySelectorAll('.pdf-tab').forEach(t => t.classList.remove('active'));
  if (btn) btn.classList.add('active');
}

/* ==========================================
   RESIZE HANDLE
   ========================================== */
function initResize() {
  const grip = document.getElementById('resizeGrip');
  const pdf = document.getElementById('pdfPanel');
  const layout = document.getElementById('studyLayout');
  if (!grip || !pdf || !layout) return;

  let dragging = false, startX, startW;

  grip.addEventListener('mousedown', e => {
    dragging = true; startX = e.clientX; startW = pdf.offsetWidth;
    document.body.style.cursor = 'col-resize';
    document.body.style.userSelect = 'none';
  });

  document.addEventListener('mousemove', e => {
    if (!dragging) return;
    const delta = startX - e.clientX; // RTL
    const newW = Math.max(250, Math.min(layout.offsetWidth * 0.68, startW + delta));
    pdf.style.flex = 'none';
    pdf.style.width = newW + 'px';
  });

  document.addEventListener('mouseup', () => {
    dragging = false;
    document.body.style.cursor = '';
    document.body.style.userSelect = '';
  });
}

/* ==========================================
   SUMMARY
   ========================================== */
async function generateSummary() {
  const subjectId = typeof SUBJECT_ID !== 'undefined' ? SUBJECT_ID : '';
  if (!subjectId) return;
  removeWelcome();

  const btn = document.getElementById('summaryBtn');
  if (btn) { btn.disabled = true; btn.textContent = 'جاري التوليد...'; }

  addUserMsg('📊 اطلب ملخصاً شاملاً للمادة من الملفات المرفوعة');
  showTyping();

  try {
    const res = await fetch(`/api/summary/${subjectId}`, { method: 'POST' });
    const data = await res.json();
    removeTyping();
    const content = data.error ? `⚠️ ${data.error}` : data.response;
    addAiMsg(formatMd(content));
    App.history.push({ role: 'assistant', content: data.response || data.error });
  } catch (e) {
    removeTyping();
    addAiMsg(formatMd('⚠️ فشل توليد الملخص. حاول مجدداً.'));
  }

  if (btn) { btn.disabled = false; btn.innerHTML = `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/><polyline points="10 9 9 9 8 9"/></svg> ملخص ذكي`; }
}

/* ==========================================
   EXERCISES MODAL
   ========================================== */
function openExerciseModal() {
  const modal = document.getElementById('exerciseModal');
  if (modal) modal.classList.add('open');
  const inp = document.getElementById('exerciseTopic');
  if (inp) inp.focus();
}

function closeExerciseModal() {
  const modal = document.getElementById('exerciseModal');
  if (modal) modal.classList.remove('open');
}

function closeModal(e) {
  if (e.target.id === 'exerciseModal') closeExerciseModal();
}

async function generateExercises() {
  const subjectId = typeof SUBJECT_ID !== 'undefined' ? SUBJECT_ID : '';
  if (!subjectId) return;
  const topic = document.getElementById('exerciseTopic')?.value.trim() || '';
  closeExerciseModal();
  removeWelcome();

  const displayTopic = topic || 'المادة كاملة';
  addUserMsg(`✏️ طلب تمارين تطبيقية حول: ${displayTopic}`);
  showTyping();

  try {
    const res = await fetch(`/api/exercises/${subjectId}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ topic }),
    });
    const data = await res.json();
    removeTyping();
    const content = data.error ? `⚠️ ${data.error}` : data.response;
    addAiMsg(formatMd(content));
    App.history.push({ role: 'assistant', content: data.response || data.error });
  } catch (e) {
    removeTyping();
    addAiMsg(formatMd('⚠️ فشل توليد التمارين. حاول مجدداً.'));
  }
}

/* ==========================================
   UPLOAD PAGE
   ========================================== */
function selectSemester(sem, btn) {
  App.selectedSemester = sem;
  App.selectedSubject = null;
  document.querySelectorAll('.sem-sel-btn').forEach(b => b.classList.remove('active'));
  if (btn) btn.classList.add('active');
  renderSubjectSelector();
  const existSec = document.getElementById('existingSection');
  if (existSec) existSec.style.display = 'none';
  checkSubmit();
}

function renderSubjectSelector() {
  const container = document.getElementById('subjectSelector');
  if (!container || typeof SEMESTERS_DATA === 'undefined') return;
  const sem = SEMESTERS_DATA[App.selectedSemester];
  if (!sem) return;

  container.innerHTML = Object.entries(sem.subjects).map(([id, s]) => `
    <button class="subj-sel-btn ${id === App.selectedSubject ? 'active' : ''}"
            data-id="${id}"
            onclick="selectSubject('${id}', this)"
            style="${id === App.selectedSubject ? `--accent-c: ${s.color}` : ''}">
      <span class="ssb-icon" style="color: ${s.color}">${s.icon}</span>
      <span class="ssb-name">${s.name}</span>
    </button>
  `).join('');
}

function selectSubject(id, btn) {
  App.selectedSubject = id;
  document.querySelectorAll('.subj-sel-btn').forEach(b => b.classList.remove('active'));
  if (btn) btn.classList.add('active');
  loadExistingFiles(id);
  checkSubmit();
}

function checkSubmit() {
  const btn = document.getElementById('upSubmit');
  if (btn) btn.disabled = !App.selectedSubject || App.selectedFiles.length === 0;
}

function onDrop(e) {
  e.preventDefault();
  document.getElementById('dropzone')?.classList.remove('dz-over');
  addFiles(Array.from(e.dataTransfer.files).filter(f => f.name.toLowerCase().endsWith('.pdf')));
}

function onDragOver(e) {
  e.preventDefault();
  document.getElementById('dropzone')?.classList.add('dz-over');
}

function onDragLeave() {
  document.getElementById('dropzone')?.classList.remove('dz-over');
}

function onFileSelect(e) {
  addFiles(Array.from(e.target.files));
  e.target.value = '';
}

function addFiles(files) {
  files.forEach(f => {
    if (!App.selectedFiles.find(x => x.name === f.name)) App.selectedFiles.push(f);
  });
  renderFilePreviews();
  checkSubmit();
}

function clearFiles() {
  App.selectedFiles = [];
  renderFilePreviews();
  checkSubmit();
}

function removeFileAt(i) {
  App.selectedFiles.splice(i, 1);
  renderFilePreviews();
  checkSubmit();
}

function renderFilePreviews() {
  const container = document.getElementById('filesPreview');
  const list = document.getElementById('filePreviewList');
  if (!container || !list) return;

  if (App.selectedFiles.length === 0) { container.style.display = 'none'; return; }
  container.style.display = 'block';
  list.innerHTML = App.selectedFiles.map((f, i) => `
    <div class="fp-item">
      <div class="fp-name">
        <svg width="13" height="13" viewBox="0 0 24 24" fill="#ef4444"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/></svg>
        ${f.name}
      </div>
      <div style="display:flex;align-items:center;gap:8px">
        <span class="fp-size">${(f.size/1024/1024).toFixed(2)} MB</span>
        <button class="fp-remove" onclick="removeFileAt(${i})">
          <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
        </button>
      </div>
    </div>`).join('');
}

async function doUpload() {
  if (!App.selectedSubject || App.selectedFiles.length === 0) return;

  const formData = new FormData();
  formData.append('subject', App.selectedSubject);
  App.selectedFiles.forEach(f => formData.append('files', f));

  const btn = document.getElementById('upSubmit');
  const prog = document.getElementById('uploadProgress');
  const fill = document.getElementById('progFill');
  const label = document.getElementById('progLabel');
  const result = document.getElementById('upResult');

  if (btn) btn.disabled = true;
  if (result) result.style.display = 'none';
  if (prog) prog.style.display = 'block';

  let p = 0;
  const iv = setInterval(() => {
    p = Math.min(p + Math.random() * 12, 88);
    if (fill) fill.style.width = p + '%';
    if (label) label.textContent = `جاري رفع الملفات... ${Math.round(p)}%`;
  }, 180);

  try {
    const res = await fetch('/api/upload', { method: 'POST', body: formData });
    const data = await res.json();
    clearInterval(iv);
    if (fill) fill.style.width = '100%';
    if (label) label.textContent = 'اكتمل!';

    setTimeout(() => {
      if (prog) prog.style.display = 'none';
      if (result) {
        result.style.display = 'block';
        if (data.success) {
          result.innerHTML = `<div class="up-ok">✅ تم رفع ${data.uploaded.length} ملف بنجاح: <strong>${data.uploaded.join('، ')}</strong></div>`;
          App.selectedFiles = [];
          renderFilePreviews();
          loadExistingFiles(App.selectedSubject);
          loadAllOverview();
        } else {
          result.innerHTML = `<div class="up-err">❌ ${data.error}</div>`;
        }
      }
      if (btn) { btn.disabled = !App.selectedSubject || App.selectedFiles.length === 0; }
    }, 400);
  } catch (e) {
    clearInterval(iv);
    if (prog) prog.style.display = 'none';
    if (result) { result.style.display = 'block'; result.innerHTML = `<div class="up-err">❌ فشل الرفع. تحقق من الاتصال.</div>`; }
    if (btn) btn.disabled = false;
  }
}

async function loadExistingFiles(subjectId) {
  const sec = document.getElementById('existingSection');
  const title = document.getElementById('exTitle');
  const count = document.getElementById('exCount');
  const list = document.getElementById('exList');
  if (!sec || !subjectId || typeof ALL_SUBJECTS_DATA === 'undefined') return;

  try {
    const res = await fetch(`/api/files/${subjectId}`);
    const data = await res.json();
    const files = data.files || [];
    const subj = ALL_SUBJECTS_DATA[subjectId];

    sec.style.display = 'block';
    if (title && subj) title.textContent = `ملفات ${subj.name}`;
    if (count) {
      count.textContent = `${files.length} ملف`;
      count.style.color = files.length > 0 ? 'var(--green)' : '';
    }

    if (list) {
      if (files.length === 0) {
        list.innerHTML = '<p style="color:var(--text3);font-size:13px;padding:10px 0">لا توجد ملفات مرفوعة لهذه المادة</p>';
      } else {
        list.innerHTML = files.map(f => `
          <div class="ex-item">
            <div class="ex-item-info">
              <svg width="14" height="14" viewBox="0 0 24 24" fill="#f06060"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/></svg>
              <span class="ex-item-name">${f}</span>
            </div>
            <div class="ex-item-acts">
              <a href="/pdf/${subjectId}/${encodeURIComponent(f)}" target="_blank" class="mini-btn">عرض</a>
              <button class="mini-btn del" onclick="deleteFile('${subjectId}','${f}',this)">حذف</button>
            </div>
          </div>`).join('');
      }
    }
  } catch (e) { if (sec) sec.style.display = 'none'; }
}

async function deleteFile(subjectId, filename, btn) {
  if (!confirm(`هل تريد حذف: ${filename}؟`)) return;
  if (btn) btn.disabled = true;
  try {
    const res = await fetch('/api/delete-file', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ subject_id: subjectId, filename }),
    });
    const data = await res.json();
    if (data.success) {
      loadExistingFiles(subjectId);
      loadAllOverview();
    } else {
      alert('فشل الحذف');
      if (btn) btn.disabled = false;
    }
  } catch (e) {
    alert('خطأ في الاتصال');
    if (btn) btn.disabled = false;
  }
}

async function loadAllOverview() {
  if (typeof ALL_SUBJECTS_DATA === 'undefined') return;
  for (const [id] of Object.entries(ALL_SUBJECTS_DATA)) {
    const el = document.getElementById(`ov-${id}`);
    if (!el) continue;
    try {
      const res = await fetch(`/api/files/${id}`);
      const data = await res.json();
      const n = (data.files || []).length;
      el.textContent = n > 0 ? `${n} ملف` : '—';
      el.style.color = n > 0 ? 'var(--green)' : 'var(--text3)';
    } catch (e) { el.textContent = '—'; }
  }
}

/* ==========================================
   PARTICLE CANVAS
   ========================================== */
function initParticles() {
  const canvas = document.getElementById('particleCanvas');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  let w, h, particles;

  function resize() {
    w = canvas.width = window.innerWidth;
    h = canvas.height = window.innerHeight;
  }

  function createParticles() {
    particles = Array.from({ length: 60 }, () => ({
      x: Math.random() * w,
      y: Math.random() * h,
      r: Math.random() * 1.5 + 0.3,
      vx: (Math.random() - 0.5) * 0.3,
      vy: (Math.random() - 0.5) * 0.3,
      alpha: Math.random() * 0.5 + 0.1,
    }));
  }

  function draw() {
    ctx.clearRect(0, 0, w, h);
    particles.forEach(p => {
      p.x += p.vx; p.y += p.vy;
      if (p.x < 0) p.x = w; if (p.x > w) p.x = 0;
      if (p.y < 0) p.y = h; if (p.y > h) p.y = 0;
      ctx.beginPath();
      ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
      ctx.fillStyle = `rgba(79,110,247,${p.alpha})`;
      ctx.fill();
    });
    requestAnimationFrame(draw);
  }

  resize();
  createParticles();
  draw();
  window.addEventListener('resize', () => { resize(); createParticles(); });
}

/* ==========================================
   KEYBOARD SHORTCUTS
   ========================================== */
document.addEventListener('keydown', e => {
  // Escape to close modal
  if (e.key === 'Escape') {
    const modal = document.getElementById('exerciseModal');
    if (modal?.classList.contains('open')) closeExerciseModal();
  }
});

/* ==========================================
   INIT
   ========================================== */
document.addEventListener('DOMContentLoaded', () => {
  // Init resize
  initResize();

  // Subject page: focus input
  const input = document.getElementById('msgInput');
  if (input) input.focus();

  // Upload page: render subjects
  if (typeof SEMESTERS_DATA !== 'undefined') {
    renderSubjectSelector();
    loadAllOverview();
  }
});
