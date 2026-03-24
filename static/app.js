const $ = id => document.getElementById(id);

let photos = [];
let pdfFile = null;
let resultData = null;

// --- DRAG & DROP PHOTOS ---
const dropPhotos = $('drop-photos');
const inputPhotos = $('input-photos');

dropPhotos.addEventListener('dragover', e => { e.preventDefault(); dropPhotos.classList.add('drag-over'); });
dropPhotos.addEventListener('dragleave', () => dropPhotos.classList.remove('drag-over'));
dropPhotos.addEventListener('drop', e => { e.preventDefault(); dropPhotos.classList.remove('drag-over'); addPhotos(e.dataTransfer.files); });
inputPhotos.addEventListener('change', e => addPhotos(e.target.files));

function addPhotos(files) {
  const arr = Array.from(files).filter(f => f.type.startsWith('image/'));
  photos = [...photos, ...arr].slice(0, 8);
  renderPhotos();
}

function renderPhotos() {
  const grid = $('photo-grid');
  const placeholder = $('drop-photos-placeholder');
  const count = $('photo-count');

  if (photos.length === 0) {
    grid.classList.add('hidden');
    placeholder.classList.remove('hidden');
    count.classList.add('hidden');
    return;
  }
  placeholder.classList.add('hidden');
  grid.classList.remove('hidden');
  count.textContent = photos.length;
  count.classList.remove('hidden');
  grid.innerHTML = '';
  photos.forEach((f, i) => {
    const thumb = document.createElement('div');
    thumb.className = 'photo-thumb';
    const img = document.createElement('img');
    img.src = URL.createObjectURL(f);
    const btn = document.createElement('button');
    btn.className = 'photo-remove';
    btn.textContent = '×';
    btn.onclick = e => { e.stopPropagation(); photos.splice(i, 1); renderPhotos(); };
    thumb.appendChild(img);
    thumb.appendChild(btn);
    grid.appendChild(thumb);
  });
  if (photos.length < 8) {
    const add = document.createElement('div');
    add.className = 'photo-add';
    add.textContent = '+';
    add.onclick = e => { e.stopPropagation(); inputPhotos.click(); };
    grid.appendChild(add);
  }
}

// --- PDF ---
const dropPdf = $('drop-pdf');
const inputPdf = $('input-pdf');
dropPdf.addEventListener('dragover', e => { e.preventDefault(); dropPdf.classList.add('drag-over'); });
dropPdf.addEventListener('dragleave', () => dropPdf.classList.remove('drag-over'));
dropPdf.addEventListener('drop', e => { e.preventDefault(); dropPdf.classList.remove('drag-over'); setPdf(e.dataTransfer.files[0]); });
inputPdf.addEventListener('change', e => setPdf(e.target.files[0]));

function setPdf(file) {
  if (!file || file.type !== 'application/pdf') return;
  pdfFile = file;
  $('pdf-label').textContent = '✓  ' + file.name;
  $('pdf-label').style.color = '#1a1a1a';
}

// --- ANALYZE ---
$('btn-analyze').addEventListener('click', analyze);

async function analyze() {
  const commentVal = $('comment').value.trim();
  if (!commentVal) {
    $('comment').classList.add('error');
    showError('Заполните описание задания');
    $('comment').focus();
    return;
  }
  $('comment').classList.remove('error');
  if (photos.length === 0 && !pdfFile) {
    showError('Загрузите хотя бы одно фото или PDF чертёж');
    return;
  }

  setLoading(true);
  hideError();

  const form = new FormData();
  form.append('comment', commentVal);
  photos.forEach(p => form.append('photos', p));
  if (pdfFile) form.append('pdf', pdfFile);

  try {
    const resp = await fetch('/analyze', { method: 'POST', body: form });
    const data = await resp.json();
    if (data.error) { showError(data.error); return; }
    resultData = data;
    renderResult(data);
    showView('result');
  } catch (e) {
    showError('Ошибка соединения с сервером');
  } finally {
    setLoading(false);
  }
}

// --- RENDER RESULT ---
function renderResult(data) {
  const items = data.items || [];
  let totalSum = 0;
  items.forEach(i => { if (i.total) totalSum += i.total; });

  $('stats-row').innerHTML = `
    <div class="stat-card">
      <div class="stat-label">Позиций в смете</div>
      <div class="stat-value">${items.length}</div>
    </div>
    <div class="stat-card">
      <div class="stat-label">Сумма ориентировочно</div>
      <div class="stat-value">€ ${fmt(totalSum)}</div>
    </div>
  `;

  const tableDiv = $('result-table');
  tableDiv.innerHTML = '';

  const table = document.createElement('table');
  table.innerHTML = `
    <thead>
      <tr>
        <th>Наименование</th>
        <th>Количество</th>
        <th>Цена единица</th>
        <th>Цена общ</th>
        <th>Примечание</th>
      </tr>
    </thead>
  `;
  const tbody = document.createElement('tbody');

  items.forEach((item, ii) => {
    const tr = document.createElement('tr');
    tr.innerHTML = `
      <td>${item.name}</td>
      <td class="${item.qty ? '' : 'qty-unknown'}">${item.qty ?? '?'}</td>
      <td>${item.price ? '€ ' + item.price : '—'}</td>
      <td class="sum-col">${item.total ? '€ ' + fmt(item.total) : '—'}</td>
      <td class="note-col">${item.note || ''}</td>
    `;
    tbody.appendChild(tr);
  });

  table.appendChild(tbody);
  tableDiv.appendChild(table);

  $('total-sum').textContent = '€ ' + fmt(totalSum);
}

// --- EXPORT ---
$('btn-export').addEventListener('click', async () => {
  if (!resultData) return;
  const resp = await fetch('/export', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(resultData)
  });
  const blob = await resp.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = 'smeta.xlsx';
  a.click();
});

// --- RESET ---
$('btn-reset').addEventListener('click', () => {
  photos = []; pdfFile = null; resultData = null;
  renderPhotos();
  $('pdf-label').textContent = '📄 Перетащите PDF или кликните';
  $('pdf-label').style.color = '';
  $('comment').value = '';
  showView('input');
});

function showView(view) {
  $('view-input').classList.toggle('hidden', view !== 'input');
  $('view-result').classList.toggle('hidden', view !== 'result');
  $('btn-reset').classList.toggle('hidden', view !== 'result');
}
function setLoading(on) {
  $('loading').classList.toggle('hidden', !on);
  $('btn-analyze').disabled = on;
}
function showError(msg) { $('error-box').textContent = msg; $('error-box').classList.remove('hidden'); }
function hideError() { $('error-box').classList.add('hidden'); }
function fmt(n) { return parseFloat(n).toLocaleString('nl-NL', {minimumFractionDigits: 2, maximumFractionDigits: 2}); }
