const $ = id => document.getElementById(id);
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
let session = null;
const owner = (() => { let o = localStorage.getItem('narasa_owner'); if (!o) { o = 'u' + Math.random().toString(36).slice(2, 12); localStorage.setItem('narasa_owner', o); } return o; })();
let activeDoc = null, docs = [];

/* ---------- ikon & judul halaman ---------- */
const P = {
  chat: '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>',
  quiz: '<path d="M22 11.1V12a10 10 0 1 1-5.9-9.1"/><path d="M22 4 12 14l-3-3"/>',
  plan: '<rect x="3" y="4" width="18" height="18" rx="2"/><path d="M16 2v4M8 2v4M3 10h18"/>',
  roadmap: '<path d="M3 6l6-3 6 3 6-3v15l-6 3-6-3-6 3z"/><path d="M9 3v15M15 6v15"/>',
  dash: '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/>',
  audit: '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>'
};
const TITLES = {
  chat: ['Chat Belajar', 'Tanya jawab berbasis materi, lengkap dengan sumber dan verifikasi.'],
  quiz: ['Kuis', 'Latihan soal dengan penilaian dan rekomendasi topik yang perlu diulang.'],
  plan: ['Study Planner', 'Rencana belajar harian sesuai topik dan waktu yang kamu punya.'],
  roadmap: ['Learning Roadmap', 'Tahapan belajar dari dasar sampai lanjutan.'],
  dash: ['Dashboard', 'Ringkasan belajar, penguasaan topik, dan rekomendasi langkah berikutnya.'],
  audit: ['Audit Log', 'Jejak setiap langkah agen. Hanya untuk peran Admin.']
};
document.querySelectorAll('.tab').forEach(b => {
  b.insertAdjacentHTML('afterbegin', `<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${P[b.dataset.t]}</svg>`);
  b.onclick = () => showTab(b.dataset.t);
});
function showTab(t) {
  document.querySelectorAll('.tab').forEach(x => x.classList.toggle('on', x.dataset.t === t));
  document.querySelectorAll('.pane').forEach(p => p.classList.toggle('on', p.id === t));
  $('title').textContent = TITLES[t][0]; $('sub').textContent = TITLES[t][1];
  if (t === 'dash') loadStats();
}
$('title').textContent = TITLES.dash[0]; $('sub').textContent = TITLES.dash[1];
$('theme').onclick = () => {
  const d = document.documentElement, n = d.dataset.theme === 'dark' ? 'light' : 'dark';
  d.dataset.theme = n; localStorage.setItem('theme', n);
};

/* ---------- API ---------- */
async function api(path, opts = {}) {
  const res = await fetch('/api/v1' + path, {
    ...opts,
    headers: {'X-Role': $('role').value, 'X-Owner': owner, ...(opts.body && !(opts.body instanceof FormData) ? {'Content-Type': 'application/json'} : {})}
  });
  if (!res.ok) { const e = await res.json().catch(() => ({})); throw new Error(e.detail || res.statusText); }
  return res;
}
const post = (p, body) => api(p, {method: 'POST', body: JSON.stringify(body)}).then(r => r.json());
const get = p => api(p).then(r => r.json());

/* ---------- chat ---------- */
function bubble(who, html) {
  const r = document.createElement('div');
  r.className = 'row-m ' + who;
  r.innerHTML = `<div class="av">${who === 'b' ? 'N' : 'K'}</div><div class="m ${who}"></div>`;
  r.querySelector('.m').innerHTML = html;
  $('msgs').appendChild(r); $('msgs').scrollTop = 1e9;
  return r;
}
function botMeta(r) {
  if (!r.citations.length) return r.mode === 'none' ? '<div class="meta"><span class="badge warn">Tidak ada sumber ditemukan</span></div>' : '';
  const cites = r.citations.map(c => `<button class="cite" data-id="${esc(c.chunk_id)}">[${c.n}] ${esc(c.source)}${c.loc ? ' · ' + esc(c.loc) : ''}</button>`).join('');
  const p = Math.round(r.confidence * 100);
  const ver = r.verified === true ? '<span class="badge ok">✓ Diverifikasi terhadap sumber</span>'
    : r.verified === false ? '<span class="badge warn">⚠ Perlu dicek</span>' : '';
  return `<div class="meta">${cites}<span class="ring" style="--p:${p}" title="Keyakinan retrieval"><span>${p}%</span></span>${ver}<span class="badge">${esc(r.mode)}</span></div>`;
}
async function ask(text) {
  text = text.trim(); if (!text) return;
  $('q').value = '';
  bubble('u', esc(text));
  const t = bubble('b', '<div class="dots"><i></i><i></i><i></i></div>');
  try {
    const r = await post('/chat', {session_id: session, message: text, doc: activeDoc});
    session = r.session_id;
    t.querySelector('.m').innerHTML = esc(r.answer).replace(/\n/g, '<br>') + botMeta(r) + botActions();
    t.querySelectorAll('.cite').forEach(b => b.onclick = () => openSource(b.dataset.id));
    wireActions(t, r);
    if (r.action === 'kuis' && r.doc) startQuizFromDoc(r.doc);
    else if (r.action) setTimeout(() => showTab({rencana_belajar: 'plan', kuis: 'quiz', roadmap: 'roadmap'}[r.action]), 900);
  } catch (e) { t.querySelector('.m').textContent = 'Terjadi kesalahan: ' + e.message; }
  $('msgs').scrollTop = 1e9;
}
$('go').onclick = () => ask($('q').value);
$('q').onkeydown = e => { if (e.key === 'Enter') ask($('q').value); };
['Jelaskan quicksort', 'Apa itu normalisasi', 'Perbedaan TCP dan UDP', 'Jelaskan lebih lanjut', 'Ringkas materi jaringan', 'Cek jadwal kuliah', 'Siapa presiden Indonesia?', 'Buat rencana belajar']
  .forEach(c => { const b = document.createElement('button'); b.className = 'chip'; b.textContent = c; b.onclick = () => ask(c); $('chips').appendChild(b); });
bubble('b', 'Halo, saya NARASA. Tanyakan sesuatu dari materi di sini, atau coba pertanyaan di luar materi untuk melihat bagaimana saya menolak mengarang jawaban.');

function botActions() {
  return '<div class="acts"><button class="act" data-r="up">👍 Membantu</button><button class="act" data-r="down">👎 Kurang tepat</button><button class="act" data-c="1">Salin jawaban</button></div>';
}
function wireActions(row, r) {
  row.querySelectorAll('.act').forEach(b => b.onclick = async () => {
    if (b.dataset.c) { navigator.clipboard?.writeText(r.answer); b.textContent = 'Tersalin ✓'; return; }
    try {
      await post('/feedback', {rating: b.dataset.r, session_id: session, excerpt: r.answer.slice(0, 120)});
      row.querySelectorAll('[data-r]').forEach(x => x.disabled = true);
      b.textContent = 'Terima kasih ✓';
    } catch (e) { b.textContent = 'Gagal mengirim'; }
  });
}

/* ---------- drawer sumber ---------- */
async function openSource(id) {
  try {
    const s = await get('/sources/' + encodeURIComponent(id));
    $('dbody').innerHTML = `<p class="note">${esc(s.source)}${s.loc ? ' · ' + esc(s.loc) : ''}<br>Topik: ${esc(s.topic)} · ID: ${esc(s.id)}</p><div class="quote">${esc(s.text)}</div>`;
  } catch (e) { $('dbody').textContent = 'Gagal memuat sumber: ' + e.message; }
  $('drawer').classList.add('open');
}
$('dx').onclick = () => $('drawer').classList.remove('open');

/* ---------- materi, unggah, dan topik ---------- */
async function loadTopics() {
  const t = (await get('/topics')).topics;
  $('qt').innerHTML = '<option value="all">Semua topik</option>' + t.map(x => `<option>${esc(x)}</option>`).join('');
  $('pt').innerHTML = t.map(x => `<label class="check"><input type="checkbox" value="${esc(x)}" checked> ${esc(x)}</label>`).join('');
}
async function loadDocs() {
  docs = (await get('/documents')).documents;
  if (activeDoc && !docs.some(d => d.doc === activeDoc)) activeDoc = null;
  renderMatbar();
}
function renderMatbar() {
  const mine = docs.filter(d => !d.shared);
  $('matbar').innerHTML = `<span class="note">Materi aktif:</span><button class="mat ${activeDoc ? '' : 'on'}" data-d="">Semua materi</button>` +
    mine.map(d => `<span class="mat ${d.doc === activeDoc ? 'on' : ''}" data-d="${esc(d.doc)}" title="${d.chunks} potongan">${esc(d.source)}<button class="x" data-x="${esc(d.doc)}" title="Hapus materi ini">×</button></span>`).join('');
  $('matbar').querySelectorAll('[data-d]').forEach(b => b.onclick = e => { if (e.target.dataset.x) return; activeDoc = b.dataset.d || null; renderMatbar(); });
  $('matbar').querySelectorAll('[data-x]').forEach(b => b.onclick = async () => {
    try { await api('/documents/' + encodeURIComponent(b.dataset.x), {method: 'DELETE'}); } catch (e) { bubble('b', esc(e.message)); }
    await loadDocs(); loadTopics();
  });
}
async function uploadFiles(files) {
  for (const f of files) {
    if (f.size > 25 * 1024 * 1024) { bubble('b', `File “${esc(f.name)}” lebih dari 25 MB, jadi dilewati.`); continue; }
    const t = bubble('b', `Membaca “${esc(f.name)}”...`);
    try {
      const fd = new FormData(); fd.append('file', f);
      const r = await (await api('/documents', {method: 'POST', body: fd})).json();
      activeDoc = r.doc; await loadDocs(); loadTopics();
      t.querySelector('.m').innerHTML = `Materi “${esc(r.topic)}” sudah ditambahkan (${r.added} potongan) dan sekarang aktif. Mau diapakan?<div class="acts"><button class="act" data-a="sum">Ringkas file ini</button><button class="act" data-a="quiz">Buat kuis dari file ini</button><button class="act" data-a="ask">Tanya isi file ini</button></div>`;
      t.querySelectorAll('[data-a]').forEach(b => b.onclick = () => {
        activeDoc = r.doc; renderMatbar();
        if (b.dataset.a === 'sum') ask('Ringkas file ini');
        else if (b.dataset.a === 'quiz') startQuizFromDoc(r.doc);
        else { $('q').placeholder = `Tanyakan isi ${r.topic}...`; $('q').focus(); }
      });
    } catch (e) { t.querySelector('.m').textContent = `Gagal membaca “${f.name}”: ${e.message}`; }
  }
}
$('attach').onclick = () => $('file').click();
$('file').onchange = async e => { const fs = [...e.target.files]; e.target.value = ''; if (fs.length) await uploadFiles(fs); };
const chatCard = $('chat').querySelector('.card');
['dragover', 'dragenter'].forEach(ev => chatCard.addEventListener(ev, e => { e.preventDefault(); chatCard.classList.add('drop'); }));
['dragleave', 'drop'].forEach(ev => chatCard.addEventListener(ev, e => { e.preventDefault(); chatCard.classList.remove('drop'); if (ev === 'drop') uploadFiles([...e.dataTransfer.files]); }));

/* ---------- kuis ---------- */
function renderQuiz(q) {
  const n = q.questions.length;
  $('qout').innerHTML = `<p class="note">Sumber soal: ${q.mode === 'llm' ? 'dibuat Claude dari materi' : 'bank soal contoh'}</p><div class="prog"><i id="pg"></i></div>` +
    q.questions.map((x, i) => `<div class="q" id="qq${i}"><b>${x.no}. ${esc(x.q)}</b>` +
      x.o.map((o, j) => `<label class="opt"><input type="radio" name="q${i}" value="${j}"> ${esc(o)}</label>`).join('') + '<div class="expl"></div></div>').join('') +
    '<button class="btn" id="qsend">Kirim jawaban</button><div id="qres"></div>';
  const upd = () => { $('pg').style.width = (document.querySelectorAll('#qout input:checked').length / n * 100) + '%'; };
  $('qout').querySelectorAll('input').forEach(i => i.onchange = upd);
  $('qsend').onclick = async () => {
    const answers = Array.from({length: n}, (_, i) => { const r = document.querySelector(`input[name=q${i}]:checked`); return r ? +r.value : null; });
    const r = await post(`/quiz/${q.quiz_id}/answer`, {answers});
    r.detail.forEach((d, i) => {
      const opts = document.querySelectorAll(`#qq${i} .opt`);
      opts.forEach((o, j) => { o.querySelector('input').disabled = true; if (j === d.jawaban_benar) o.classList.add('right'); else if (o.querySelector('input').checked) o.classList.add('wrong'); });
      document.querySelector(`#qq${i} .expl`).textContent = d.pembahasan;
    });
    $('qsend').remove(); $('pg').style.width = '100%';
    $('qres').innerHTML = `<div class="stat" style="margin-top:14px"><small>Skor kamu</small><b>${r.skor} / ${r.total}</b></div><p>${r.topik_perlu_diulang.length ? 'Rekomendasi: ulangi materi <b>' + r.topik_perlu_diulang.map(esc).join(', ') + '</b>.' : 'Semua benar. Siap lanjut ke topik berikutnya.'}</p>`;
  };
}
async function makeQuiz(payload) {
  showTab('quiz');
  $('qout').innerHTML = '<p class="note">Sedang menyusun soal dari materi, mohon tunggu sebentar...</p>';
  try { renderQuiz(await post('/quiz', payload)); }
  catch (e) { $('qout').innerHTML = `<p class="bad">${esc(e.message)}</p>`; }
}
const startQuizFromDoc = doc => makeQuiz({doc, level: 'sedang', count: 5});
$('qgo').onclick = () => makeQuiz({topic: $('qt').value, level: $('ql').value, count: 5});

/* ---------- planner & roadmap ---------- */
$('pgo').onclick = async () => {
  const t = [...document.querySelectorAll('#pt input:checked')].map(i => i.value);
  try {
    const r = await post('/plan', {topics: t, days: +$('pd').value, minutes_per_day: +$('pm').value});
    $('pout').innerHTML = '<div class="days">' + r.plan.map((p, i) => `<div class="day ${p.hari === 'terakhir' ? 'last' : ''}"><b>Hari ${esc(p.hari)}</b><br>${esc(p.topik)}<br><span class="note">${esc(p.aktivitas)} · ${p.menit_belajar} menit${p.menit_ringkasan_sendiri ? '<br>+ ringkasan sendiri ' + p.menit_ringkasan_sendiri + ' menit' : ''}</span><br><button class="chip-btn" data-i="${i}">▶ Mulai fokus</button></div>`).join('') + '</div>';
    document.querySelectorAll('.chip-btn').forEach(b => b.onclick = () => { const p = r.plan[+b.dataset.i]; startFocus(p.menit_belajar, `Hari ${p.hari}: ${p.topik}`); });
  } catch (e) { $('pout').textContent = 'Gagal: ' + e.message; }
};
let tmr = null;
function startFocus(min, label) {
  clearInterval(tmr);
  let left = min * 60; const total = left, w = $('timer'); w.hidden = false;
  const paint = () => { w.querySelector('.tt').textContent = label; w.querySelector('.tc').textContent = String(Math.floor(left / 60)).padStart(2, '0') + ':' + String(left % 60).padStart(2, '0'); w.querySelector('.tp i').style.width = ((total - left) / total * 100) + '%'; };
  paint();
  tmr = setInterval(() => { left--; if (left <= 0) { clearInterval(tmr); w.querySelector('.tc').textContent = 'Selesai!'; w.querySelector('.tt').textContent = 'Saatnya menulis ringkasan dengan kata sendiri'; w.querySelector('.tp i').style.width = '100%'; return; } paint(); }, 1000);
}
$('tstop').onclick = () => { clearInterval(tmr); $('timer').hidden = true; };
$('rgo').onclick = async () => {
  try {
    const r = await post('/roadmap', {goal: $('rg').value, level: $('rl').value});
    $('rout').innerHTML = `<p class="note" style="margin-top:16px">${r.mode === 'llm' ? 'Disusun Claude sesuai tujuanmu' : 'Kerangka umum (aktifkan Claude untuk roadmap yang disesuaikan)'}</p><div class="tl">` +
      r.stages.map((s, i) => `<div class="step" data-n="${i + 1}"><b>${esc(s.judul)}</b> <span class="note">· ${esc(s.durasi)}</span><br>Topik: ${(s.topik || []).map(esc).join(', ')}<br>Latihan: ${esc(s.latihan)}<br><span class="note">Cari: ${(s.cari || []).map(esc).join(' · ')}</span></div>`).join('') + '</div>';
  } catch (e) { $('rout').textContent = 'Gagal: ' + e.message; }
};

/* ---------- dashboard ---------- */
async function loadStats() {
  try {
    const s = await get('/stats');
    const h = new Date().getHours(), sapa = h < 11 ? 'Selamat pagi' : h < 15 ? 'Selamat siang' : h < 18 ? 'Selamat sore' : 'Selamat malam';
    const tgl = new Date().toLocaleDateString('id-ID', {weekday: 'long', day: 'numeric', month: 'long', year: 'numeric'});
    const lemah = Object.entries(s.kuis.topik_lemah).sort((x, y) => y[1] - x[1]);
    const mastery = Object.entries(s.penguasaan);
    const total = s.chat.dijawab + s.chat.ditolak, pct = total ? Math.round(s.chat.dijawab / total * 100) : 0;
    const card = (k, v) => `<div class="stat"><small>${k}</small><b>${v}</b></div>`;
    const ico = k => `<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${P[k]}</svg>`;
    const qa = (t, ttl, sub) => `<button class="qa" data-go="${t}"><span>${ico(t)}</span><div><b>${ttl}</b><small>${sub}</small></div></button>`;
    let reco;
    if (lemah.length) reco = `<div><b>Rekomendasi: ulangi ${esc(lemah[0][0])}</b><p>Topik ini paling sering salah di kuis. Latihan singkat bisa membantu.</p></div><button class="btn" data-quiz="${esc(lemah[0][0])}">Latihan topik ini</button>`;
    else if (!s.kuis.percobaan) reco = '<div><b>Mulai dengan kuis pertamamu</b><p>Hasil kuis dipakai untuk mengetahui topik mana yang perlu diulang.</p></div><button class="btn" data-go="quiz">Kerjakan kuis</button>';
    else reco = '<div><b>Semua topik sudah kuat</b><p>Saatnya naik tingkat. Susun roadmap untuk tujuan belajar berikutnya.</p></div><button class="btn" data-go="roadmap">Buat roadmap</button>';
    const ev = Object.entries(s.audit.per_jenis).sort((x, y) => y[1] - x[1]), mx = Math.max(1, ...ev.map(e => e[1]));
    $('dout').innerHTML =
      `<div class="hero dash-hero"><small>${tgl}</small><h2>${sapa}, mari lanjutkan belajar</h2><p>${s.materi.sumber} sumber materi siap dipakai${s.llm ? ' dan Claude aktif menyusun jawaban' : ''}. Pilih langkah di bawah untuk mulai.</p></div>` +
      '<div class="quick">' + qa('chat', 'Tanya materi', 'Jawaban dengan sumber') + qa('quiz', 'Kerjakan kuis', 'Uji pemahaman') + qa('plan', 'Susun rencana', 'Jadwal belajar harian') + qa('roadmap', 'Buat roadmap', 'Tahapan dari dasar') + '</div>' +
      '<div class="grid">' + card('Potongan materi', s.materi.potongan) + card('Rata-rata keyakinan', Math.round(s.chat.rata_keyakinan * 100) + '%') + card('Kuis dikerjakan', s.kuis.percobaan) + card('Rata-rata skor kuis', Math.round(s.kuis.rata_skor * 100) + '%') + '</div>' +
      '<div class="two"><div class="card"><b>Pertanyaan dijawab vs ditolak</b><div class="donut-w"><div class="donut" style="--p:' + (total ? pct : 0) + '"><i>' + total + '</i></div><div class="lg"><div><s style="background:var(--brand2)"></s>Dijawab dengan sumber: ' + s.chat.dijawab + '</div><div><s style="background:var(--accent)"></s>Ditolak (tidak ada sumber): ' + s.chat.ditolak + '</div><div class="note">Menolak itu disengaja, supaya agen tidak mengarang.</div></div></div></div>' +
      '<div class="card"><b>Penguasaan per topik</b><div class="bars">' + (mastery.length ? mastery.map(([k, v]) => `<div><span>${esc(k)}</span><span class="trk"><i style="width:${Math.round(v * 100)}%"></i></span><span>${Math.round(v * 100)}%</span></div>`).join('') : '<p class="note">Belum ada data. Kerjakan satu kuis untuk melihat penguasaanmu.</p>') + '</div></div></div>' +
      `<div class="card reco" style="margin-bottom:14px">${reco}</div>` +
      '<div class="card"><b>Aktivitas agen</b><div class="bars">' + (ev.length ? ev.map(([k, v]) => `<div><span>${esc(k)}</span><span class="trk"><i style="width:${v / mx * 100}%"></i></span><span>${v}</span></div>`).join('') : '<p class="note">Belum ada aktivitas. Coba bertanya di Chat Belajar.</p>') + `</div><p class="note">Umpan balik: ${s.umpan_balik.up} membantu, ${s.umpan_balik.down} kurang tepat.</p></div>`;
    $('dout').querySelectorAll('[data-go]').forEach(b => b.onclick = () => showTab(b.dataset.go));
    $('dout').querySelectorAll('[data-quiz]').forEach(b => b.onclick = () => { showTab('quiz'); $('qt').value = b.dataset.quiz; $('qgo').click(); });
  } catch (e) { $('dout').textContent = 'Gagal memuat statistik: ' + e.message; }
}

/* ---------- audit ---------- */
$('ar').onclick = async () => {
  try {
    const ev = (await get('/audit')).events;
    $('aout').innerHTML = '<table><thead><tr><th>Waktu</th><th>Event</th><th>Peran</th><th>Keterangan</th></tr></thead><tbody>' +
      ev.map(e => `<tr><td>${esc(e.timestamp.slice(11))}</td><td><span class="ev ${esc(e.event_type)}">${esc(e.event_type)}</span></td><td>${esc(e.actor)}</td><td>${esc(e.detail)}</td></tr>`).join('') + '</tbody></table>';
  } catch (e) { $('aout').textContent = 'Gagal: ' + e.message + '. Pilih peran Admin di panel kiri.'; }
};
$('ac').onclick = async () => {
  try {
    const blob = await (await api('/audit?format=csv')).blob();
    const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = 'audit-log-narasa.csv'; a.click();
  } catch (e) { $('aout').textContent = 'Gagal: ' + e.message; }
};

/* ---------- init ---------- */
(async () => {
  const h = await get('/health');
  $('mode').textContent = h.llm ? 'Mode Claude + RAG' : 'Mode kutipan sumber (tanpa API key)';
  $('mode').classList.toggle('llm', h.llm);
  loadTopics();
  loadDocs();
  loadStats();
})();
