/* ─── Config ─────────────────────────────────────────────────────────────── */
const API = '';  // пустая строка — запросы идут на тот же хост

/* ─── DOM refs ────────────────────────────────────────────────────────────── */
const searchForm     = document.getElementById('searchForm');
const questionInput  = document.getElementById('questionInput');
const searchBtn      = document.getElementById('searchBtn');
const resultSection  = document.getElementById('resultSection');
const resultBody     = document.getElementById('resultBody');
const sourcesSection = document.getElementById('sourcesSection');
const loaderOverlay  = document.getElementById('loaderOverlay');
const loaderSub      = document.getElementById('loaderSub');
const copyBtn        = document.getElementById('copyBtn');
const docCount       = document.getElementById('docCount');

const adminToggle    = document.getElementById('adminToggle');
const adminPanel     = document.getElementById('adminPanel');
const toggleArrow    = document.getElementById('toggleArrow');

const urlInput       = document.getElementById('urlInput');
const addUrlBtn      = document.getElementById('addUrlBtn');
const urlFeedback    = document.getElementById('urlFeedback');

const uploadZone     = document.getElementById('uploadZone');
const fileInput      = document.getElementById('fileInput');
const uploadContent  = document.getElementById('uploadContent');
const uploadBtn      = document.getElementById('uploadBtn');
const progressContainer = document.getElementById('progressContainer');
const progressMessage = document.getElementById('progressMessage');
const progressPercent = document.getElementById('progressPercent');
const progressCount = document.getElementById('progressCount');
const progressBar = document.getElementById('progressBar');
let progressInterval = null;
const fileFeedback   = document.getElementById('fileFeedback');

let selectedCategory = '';
let selectedFile     = null;
let lastAnswer       = '';

/* ─── Load stats ──────────────────────────────────────────────────────────── */
async function loadStats() {
  try {
    const r = await fetch(`${API}/api/status`);
    if (r.ok) {
      const d = await r.json();
      docCount.textContent = d.total_vectors?.toLocaleString('ru') ?? '—';
    }
  } catch (_) { /* silently fail */ }
}
loadStats();

/* ─── Auto-resize textarea ─────────────────────────────────────────────────── */
questionInput.addEventListener('input', () => {
  questionInput.style.height = 'auto';
  questionInput.style.height = Math.min(questionInput.scrollHeight, 140) + 'px';
});

/* ─── Category chips ─────────────────────────────────────────────────────── */
document.querySelectorAll('.chip').forEach(chip => {
  chip.addEventListener('click', () => {
    document.querySelectorAll('.chip').forEach(c => c.classList.remove('active'));
    chip.classList.add('active');
    selectedCategory = chip.dataset.cat;
  });
});

/* ─── Example tags ────────────────────────────────────────────────────────── */
document.querySelectorAll('.example-tag').forEach(tag => {
  tag.addEventListener('click', () => {
    questionInput.value = tag.dataset.q;
    questionInput.style.height = 'auto';
    questionInput.style.height = Math.min(questionInput.scrollHeight, 140) + 'px';
    questionInput.focus();
  });
});

/* ─── Search ──────────────────────────────────────────────────────────────── */
searchForm.addEventListener('submit', async (e) => {
  e.preventDefault();
  const question = questionInput.value.trim();
  if (!question) return;
  await runQuery(question);
});

questionInput.addEventListener('keydown', (e) => {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault();
    searchForm.dispatchEvent(new Event('submit'));
  }
});

const loaderMessages = [
  'Создание векторного запроса...',
  'Поиск в Pinecone...',
  'Анализ релевантных документов...',
  'Генерация ответа через Gemini...',
  'Формирование источников...',
];

async function runQuery(question) {
  searchBtn.disabled = true;
  loaderOverlay.style.display = 'flex';
  resultSection.style.display = 'none';

  // Cycling loader messages
  let msgIdx = 0;
  loaderSub.textContent = loaderMessages[0];
  const msgInterval = setInterval(() => {
    msgIdx = (msgIdx + 1) % loaderMessages.length;
    loaderSub.textContent = loaderMessages[msgIdx];
  }, 1800);

  try {
    const body = { question, top_k: 5 };
    if (selectedCategory) body.category = selectedCategory;

    const r = await fetch(`${API}/api/query`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });

    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    const data = await r.json();
    showResult(data);
  } catch (err) {
    showResult({ answer: `❌ Ошибка: ${err.message}`, sources: [] });
  } finally {
    clearInterval(msgInterval);
    loaderOverlay.style.display = 'none';
    searchBtn.disabled = false;
  }
}

function showResult(data) {
  lastAnswer = data.answer || '';
  resultBody.textContent = lastAnswer;

  // Sources
  const sources = data.sources || [];
  if (sources.length) {
    sourcesSection.innerHTML = `
      <div class="sources-title">📚 Источники</div>
      <div class="source-list">
        ${sources.map(s => `
          <a class="source-item" href="${s.url || '#'}" target="_blank" rel="noopener">
            <span class="source-cat">${s.category || 'НД'}</span>
            <span class="source-title">${s.title || 'Документ'}</span>
            <span class="source-score">${Math.round((s.score || 0) * 100)}%</span>
          </a>
        `).join('')}
      </div>`;
  } else {
    sourcesSection.innerHTML = '';
  }

  resultSection.style.display = 'block';
  resultSection.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
}

/* ─── Copy ────────────────────────────────────────────────────────────────── */
copyBtn.addEventListener('click', async () => {
  if (!lastAnswer) return;
  try {
    await navigator.clipboard.writeText(lastAnswer);
    copyBtn.textContent = '✅ Скопировано';
    setTimeout(() => { copyBtn.textContent = '📋 Копировать'; }, 2000);
  } catch (_) {}
});

/* ─── Admin panel toggle ─────────────────────────────────────────────────── */
adminToggle.addEventListener('click', () => {
  const open = adminPanel.style.display !== 'none';
  adminPanel.style.display = open ? 'none' : 'block';
  toggleArrow.classList.toggle('open', !open);
});

/* ─── Add by URL ─────────────────────────────────────────────────────────── */
addUrlBtn.addEventListener('click', async () => {
  const url = urlInput.value.trim();
  if (!url) return;
  urlFeedback.textContent = '';
  addUrlBtn.disabled = true;

  // Показываем прогресс-бар сразу
  progressContainer.style.display = 'block';
  progressMessage.textContent = 'Инициализация...';
  progressPercent.textContent = '0%';
  progressCount.textContent = '0 / 0 чанков';
  progressBar.style.width = '0%';

  progressInterval = setInterval(async () => {
    try {
      const resp = await fetch(`${API}/api/progress`);
      if (resp.ok) {
        const data = await resp.json();
        progressMessage.textContent = data.message || 'Обработка...';
        if (data.total > 0) {
          let percentage = Math.floor((data.processed / data.total) * 100);
          progressPercent.textContent = `${percentage}%`;
          progressCount.textContent = `${data.processed} / ${data.total} чанков`;
          progressBar.style.width = `${percentage}%`;
          if (data.status === 'done') clearInterval(progressInterval);
        }
      }
    } catch (e) { console.error(e); }
  }, 1000);

  try {
    const r = await fetch(`${API}/api/index/url`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ url }),
    });
    const d = await r.json();
    if (r.ok) {
      // Не очищаем интервал сразу, он сам очистится по статусу 'done'
      urlInput.value = '';
    } else {
      clearInterval(progressInterval);
      setFeedback(urlFeedback, 'error', `❌ ${d.detail || d.message || 'Ошибка'}`);
    }
  } catch (err) {
    clearInterval(progressInterval);
    setFeedback(urlFeedback, 'error', `❌ ${err.message}`);
  } finally {
    addUrlBtn.disabled = false;
  }
});

/* ─── File upload ────────────────────────────────────────────────────────── */
uploadZone.addEventListener('click', () => fileInput.click());
fileInput.addEventListener('change', () => {
  if (fileInput.files.length) handleFileSelect(fileInput.files[0]);
});

// Drag and drop
uploadZone.addEventListener('dragover', (e) => { e.preventDefault(); uploadZone.classList.add('drag-over'); });
uploadZone.addEventListener('dragleave', () => uploadZone.classList.remove('drag-over'));
uploadZone.addEventListener('drop', (e) => {
  e.preventDefault();
  uploadZone.classList.remove('drag-over');
  if (e.dataTransfer.files.length) handleFileSelect(e.dataTransfer.files[0]);
});

function handleFileSelect(file) {
  selectedFile = file;
  uploadContent.innerHTML = `
    <div class="upload-icon">📄</div>
    <div>${file.name}</div>
    <div class="upload-hint">${(file.size / 1024 / 1024).toFixed(2)} МБ</div>`;
  uploadBtn.style.display = 'block';
}

uploadBtn.addEventListener('click', async () => {
  if (!selectedFile) return;
  fileFeedback.textContent = '';
  progressContainer.style.display = 'block';
  progressMessage.textContent = 'Инициализация...';
  progressCount.textContent = '0 / 0';
  progressBar.style.width = '0%';

  const fd = new FormData();
  fd.append('file', selectedFile);
  uploadBtn.disabled = true;

  progressInterval = setInterval(async () => {
    try {
      const resp = await fetch(`${API}/api/progress`);
      if (resp.ok) {
        const data = await resp.json();
        progressMessage.textContent = data.message || 'Загрузка...';
        if (data.total > 0) {
          let percentage = Math.floor((data.processed / data.total) * 100);
          progressPercent.textContent = `${percentage}%`;
          progressCount.textContent = `${data.processed} / ${data.total} чанков`;
          progressBar.style.width = `${percentage}%`;
          if (data.status === 'done') {
            clearInterval(progressInterval);
            setTimeout(() => {
              progressContainer.style.display = 'none';
              setFeedback(fileFeedback, 'success', `✅ Файл проиндексирован: ${data.message}`);
            }, 1500);
          }
        }
      }
    } catch (e) { console.error(e); }
  }, 1000);

  try {
    const r = await fetch(`${API}/api/index/pdf`, { method: 'POST', body: fd });
    const d = await r.json();
    if (r.ok) {
      // Ждем завершения через поллинг
    } else {
      clearInterval(progressInterval);
      setFeedback(fileFeedback, 'error', `❌ ${d.detail || d.message || 'Ошибка'}`);
    }
  } catch (err) {
    clearInterval(progressInterval);
    setFeedback(fileFeedback, 'error', `❌ ${err.message}`);
  } finally {
    uploadBtn.disabled = false;
  }
});

/* ─── Helpers ────────────────────────────────────────────────────────────── */
function setFeedback(el, type, msg) {
  clearInterval(progressInterval);
  progressContainer.style.display = 'none';
  el.className = `admin-feedback ${type}`;
  el.textContent = msg;
}
