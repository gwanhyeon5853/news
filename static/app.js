'use strict';
/*
 * 뉴스 레이더 화면
 * - 사이트 모드(GitHub Pages): data/news.json 등 정적 파일을 읽음
 * - 서버 모드(내 컴퓨터의 server.py): api/... 를 부르고 AI·네이버 검색까지 씀
 */

/* ───────────────────────── 기본 도우미 ───────────────────────── */
const BASE_TITLE = document.title; // 검색 결과에 보이는 제목 (index.html의 <title>)
const $ = (sel, el = document) => el.querySelector(sel);
const $$ = (sel, el = document) => Array.from(el.querySelectorAll(sel));
const API_HEADERS = { 'Content-Type': 'application/json', 'X-Requested-With': 'newsradar' };
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const pad = (n) => String(n).padStart(2, '0');
const nowSec = () => Math.floor(Date.now() / 1000);
const fmtNum = (n) => Number(n || 0).toLocaleString('ko-KR');
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
/** 기사 주소는 http(s)만 허용 */
const safeUrl = (u) => (/^https?:\/\//i.test(String(u || '')) ? String(u) : '#');
const hostOf = (u) => { try { return new URL(u).hostname.replace(/^www\./, ''); } catch { return ''; } };
function readJSON(key, fallback) {
  try { const v = JSON.parse(localStorage.getItem(key)); return v ?? fallback; } catch { return fallback; }
}
function writeLS(key, value) { try { localStorage.setItem(key, value); } catch { /* 저장 공간이 없거나 막힘 */ } }

/* ───────────────────────── 분류 ───────────────────────── */
const GROUPS = [
  { name: '한눈에', cats: ['주요', '속보', '단독'] },
  { name: '분야', cats: ['정치', '경제', '생활', '사회', '월드'] },
  { name: '증시·기업', cats: ['공시', '실적', '증자', '자사주', '특징주', '수급', '금리', '환율', '지수', '계약', '목표가', '세계최초'] },
];
const ALL_CATS = GROUPS.flatMap((g) => g.cats);
const SECTIONS = GROUPS[1].cats;
const FINANCE = GROUPS[2].cats;
const MAJOR_MIN = 3; // 이만큼 이상의 언론사가 함께 보도하면 '주요'
const CAT_DESC = {
  '주요': '언론사 3곳 이상이 함께 보도한 큰 소식이에요. 많이 보도된 순서로 보여 줘요.',
  '속보': '제목에 [속보]가 붙은 기사예요. 가장 새로운 소식이 위에 와요.',
  '단독': '한 언론사가 처음 알린 [단독] 기사예요.',
  '정치': '대통령실 · 국회 · 정당 · 선거 · 외교 · 북한 소식',
  '경제': '물가 · 부동산 · 금융 · 산업 · 기업 등 경제 전반',
  '생활': '요금 인상, 파업 · 교통, 먹통 · 해킹 · 개인정보 유출, 날씨 · 재난, 지원금 · 제도 변경처럼 생활에 바로 닿는 소식',
  '사회': '사건 · 사고, 수사 · 재판, 교육 · 노동 · 의료 · 복지',
  '월드': '미국 · 중국 · 일본 등 해외 소식과 국제 정세',
  '공시': '기업이 금융감독원 DART에 낸 공시와 공시 관련 기사',
  '실적': '매출 · 영업이익 등 기업 실적 발표',
  '증자': '유상증자 · 전환사채(CB) · 감자 등 자금 조달',
  '자사주': '자사주 매입 · 소각과 주주환원',
  '특징주': '주가가 크게 움직인 개별 종목 소식',
  '수급': '외국인 · 기관 · 개인의 매수 · 매도 흐름',
  '금리': '한국은행 · 미국 연준, 국채 · 채권 금리',
  '환율': '원 · 달러 환율과 엔화 · 위안화 등 외환시장',
  '지수': '코스피 · 코스닥과 미국 · 아시아 증시',
  '계약': '수주 · 공급계약 · MOU 등 기업 간 계약',
  '목표가': '증권사 리포트의 목표주가 · 투자의견',
  '세계최초': '세계 최초 · 국내 최초 기술과 제품',
};
const SEC_SUB = {
  '속보': '가장 새로운 소식', '정치': '대통령실·국회·정당·외교', '경제': '물가·부동산·금융·기업',
  '생활': '요금·교통·장애·날씨·제도', '사회': '사건·사고·재판·교육·노동', '월드': '해외 소식·국제 정세',
};
const NAVER_SECTION = { '정치': 100, '경제': 101, '사회': 102, '생활': 103, '월드': 104 };

/* ───────────────────────── 설정 ───────────────────────── */
const DEFAULTS = {
  order: ALL_CATS.slice(), disabled: [], showDesc: false, dart: true, group: true,
  sort: 'new', sortMajor: 'top', poll: null, voice: '', rate: 1.1, count: 15, notify: false, hours: 12,
};
function loadSettings() {
  const s = Object.assign({}, DEFAULTS, readJSON('nr.settings', {}));
  if (!Array.isArray(s.order)) s.order = ALL_CATS.slice();
  s.order = s.order.filter((c) => ALL_CATS.includes(c));
  ALL_CATS.forEach((c) => { if (!s.order.includes(c)) s.order.push(c); });
  s.disabled = Array.isArray(s.disabled) ? s.disabled.filter((c) => ALL_CATS.includes(c)) : [];
  if (s.v !== 2) { s.order = ALL_CATS.slice(); s.v = 2; } // 분류가 바뀐 예전 설정은 순서만 새로
  if (s.poll != null && ![60, 180, 300, 600, 0].includes(Number(s.poll))) s.poll = null;
  delete s.others;
  return s;
}
let S = loadSettings();
const saveSettings = () => writeLS('nr.settings', JSON.stringify(S));
const enabledCats = () => S.order.filter((c) => !S.disabled.includes(c));

/* ───────────────────────── 상태 ───────────────────────── */
const state = {
  mode: 'site',            // 'site' = 사이트(GitHub Pages), 'server' = 내 컴퓨터에서 실행
  items: new Map(),
  sorted: [],
  visible: [],
  en: new Set(ALL_CATS),
  byCl: new Map(),         // 같은 소식 묶음 id → 기사들(최신순)
  hot: [],
  desc: new Map(),         // 사이트 모드: 기사 첫 문장은 따로 불러옴
  descAt: 0,
  view: 'home',
  tab: 'list',
  q: '',
  cluster: null,
  limit: 100,
  expanded: new Set(),
  lastSeen: 0,
  lastFull: 0,
  updatedAt: 0,
  refreshing: false,
  status: null,
  queries: {},
  loaded: false,
  loadError: false,
  ai: { available: false, sdk: true },
  brief: null,             // 사이트 모드의 AI 브리핑
  naver: { cat: null, data: null, error: null, loading: false },
  baseline: Number(localStorage.getItem('nr.lastVisit') || 0),
  visited: new Set(readJSON('nr.visited', [])),
  fresh: new Set(),
  unseenWhileHidden: 0,
};

function toast(msg, ms = 2600, onClick) {
  const t = $('#toast');
  t.textContent = msg;
  t.hidden = false;
  t.onclick = () => { t.hidden = true; if (onClick) onClick(); };
  clearTimeout(toast._t);
  toast._t = setTimeout(() => { t.hidden = true; }, ms);
}

const DAYS = ['일', '월', '화', '수', '목', '금', '토'];
function fmtTime(ts) {
  const diff = nowSec() - ts;
  if (diff < 60) return '방금';
  if (diff < 3600) return Math.floor(diff / 60) + '분 전';
  const d = new Date(ts * 1000);
  const hm = pad(d.getHours()) + ':' + pad(d.getMinutes());
  if (d.toDateString() === new Date().toDateString()) return hm;
  return (d.getMonth() + 1) + '/' + d.getDate() + ' ' + hm;
}
function fmtClock(ts) {
  const d = new Date(ts * 1000);
  const h = d.getHours();
  return `${h < 12 ? '오전' : '오후'} ${h % 12 || 12}:${pad(d.getMinutes())}`;
}
function tickClock() {
  const d = new Date();
  $('#clock').textContent = `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} (${DAYS[d.getDay()]}) ${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`;
}

/* ───────────────────────── 뉴스 불러오기 ───────────────────────── */
async function detectMode() {
  const local = ['localhost', '127.0.0.1', '[::1]', '::1'].includes(location.hostname);
  if (!local || new URLSearchParams(location.search).has('static')) return 'site';
  try {
    const r = await fetch('api/ping', { cache: 'no-store' });
    if (r.ok && (await r.json()).app === 'newsradar') return 'server';
  } catch { /* 정적 파일로 열림 */ }
  return 'site';
}

async function loadNews({ full = false } = {}) {
  const server = state.mode === 'server';
  const doFull = !server || full || !state.loaded || Date.now() - state.lastFull > 10 * 60 * 1000;
  let data;
  try {
    const url = server ? 'api/news' + (doFull ? '' : '?since=' + state.lastSeen) : 'data/news.json?t=' + Date.now();
    const r = await fetch(url, { cache: 'no-store' });
    if (!r.ok) throw new Error('HTTP ' + r.status);
    data = await r.json();
  } catch (e) {
    state.loadError = true;
    if (!loadNews.warned) {
      toast(server ? '서버에 연결할 수 없어요. 뉴스보기.command를 다시 실행해 주세요.' : '뉴스를 불러오지 못했어요. 잠시 뒤 다시 시도해 주세요.', 6000);
      loadNews.warned = true;
    }
    render();
    return 0;
  }
  loadNews.warned = false;
  state.loadError = false;
  const before = new Set(state.items.keys());
  if (doFull) { state.items = new Map(); state.lastFull = Date.now(); }
  const added = [];
  for (const it of data.items || []) {
    if (!before.has(it.id)) added.push(it);
    state.items.set(it.id, it);
    state.lastSeen = Math.max(state.lastSeen, it.seen || 0);
  }
  const cutoff = nowSec() - 48 * 3600;
  for (const [id, it] of state.items) if (it.ts < cutoff) state.items.delete(id);
  state.sorted = Array.from(state.items.values()).sort((a, b) => b.ts - a.ts);
  state.byCl = new Map();
  for (const it of state.sorted) {
    if (!it.cl) continue;
    const g = state.byCl.get(it.cl);
    if (g) g.push(it); else state.byCl.set(it.cl, [it]);
  }
  state.hot = data.hot || [];
  state.updatedAt = data.updated_at || 0;
  state.refreshing = !!data.refreshing;
  state.status = data.status || state.status;
  if (data.queries) state.queries = data.queries;
  renderSourceStatus();

  const isFirst = !state.loaded;
  state.loaded = true;
  if (!isFirst && added.length) {
    computeVisible();
    const shown = new Set(state.visible.map((it) => it.id));
    const visibleNew = added.filter((it) => shown.has(it.id));
    visibleNew.forEach((it) => state.fresh.add(it.id));
    if (document.hidden && visibleNew.length) {
      state.unseenWhileHidden += visibleNew.length;
      document.title = `(${state.unseenWhileHidden}) ${BASE_TITLE}`;
    }
    notifyBreaking(visibleNew);
  }
  render();
  state.fresh.clear();
  return isFirst ? 0 : added.length;
}

/** 사이트 모드: 작은 meta.json으로 새 뉴스가 올라왔는지만 확인 */
async function fetchMeta() {
  try {
    const r = await fetch('data/meta.json?t=' + Date.now(), { cache: 'no-store' });
    return r.ok ? await r.json() : null;
  } catch { return null; }
}
async function checkSite() {
  const m = await fetchMeta();
  if (!m) return;
  if (m.updated_at && m.updated_at !== state.updatedAt) await loadNews();
  if ((m.brief_at || 0) !== ((state.brief && state.brief.at) || 0)) await loadBrief(!!m.brief_at);
}
async function pollServer() {
  const prev = state.updatedAt;
  await loadNews();
  if (state.updatedAt !== prev) await loadNews({ full: true }); // 새로 모았으면 'N곳 보도' 등도 새로
}

/** 사이트 모드: 기사 첫 문장(요약)은 용량이 커서 필요할 때만 받음 */
const descOf = (it) => it.desc ?? state.desc.get(it.id) ?? '';
async function ensureDesc() {
  if (state.mode === 'server' || state.descAt === state.updatedAt) return;
  try {
    const r = await fetch('data/desc.json?v=' + state.updatedAt);
    if (r.ok) { state.desc = new Map(Object.entries(await r.json())); state.descAt = state.updatedAt; }
  } catch { /* 요약 없이 보여 줌 */ }
}

async function loadBrief(exists = true) {
  if (state.mode !== 'site') return;
  state.brief = null;
  if (exists) {
    try {
      const r = await fetch('data/brief.json?t=' + Date.now(), { cache: 'no-store' });
      if (r.ok) state.brief = await r.json();
    } catch { /* 브리핑 없이 */ }
  }
  siteBriefShown = 0;
  renderAiCard();
  renderSiteAiStatus();
}

function updateSync() {
  const el = $('#sync');
  el.classList.toggle('busy', !!state.refreshing);
  el.classList.remove('stale');
  el.title = '마지막으로 뉴스를 모은 시각';
  if (state.loadError && !state.loaded) { el.textContent = state.mode === 'server' ? '서버 연결 끊김' : '불러오기 실패'; return; }
  if (!state.updatedAt) { el.textContent = state.refreshing ? '뉴스 모으는 중…' : ''; return; }
  const age = nowSec() - state.updatedAt;
  if (state.mode === 'site' && age > 3 * 3600) {
    el.classList.add('stale');
    el.textContent = `⚠ 자동 수집이 ${Math.floor(age / 3600)}시간째 멈춤`;
    el.title = 'GitHub 저장소의 Actions 탭에서 자동 수집이 꺼졌는지 확인해 주세요.';
    return;
  }
  el.textContent = (state.refreshing ? '모으는 중 · ' : '') + `업데이트 ${fmtTime(state.updatedAt)}`;
}

async function manualRefresh() {
  const btn = $('#btn-refresh');
  btn.classList.add('on');
  if (state.mode === 'site') {
    const prev = state.updatedAt;
    await loadNews();
    const m = await fetchMeta();
    if (m && (m.brief_at || 0) !== ((state.brief && state.brief.at) || 0)) await loadBrief(!!m.brief_at);
    btn.classList.remove('on');
    toast(state.updatedAt !== prev ? '최신 뉴스로 바꿨어요' : '지금이 최신이에요 · 뉴스는 보통 30분~1시간마다 자동으로 모여요');
    return;
  }
  state.refreshing = true;
  updateSync();
  try { await fetch('api/refresh', { method: 'POST', headers: API_HEADERS, body: '{}' }); } catch { /* 아래에서 처리 */ }
  let total = 0;
  for (let i = 0; i < 12; i++) {
    await sleep(2500);
    total += await loadNews();
    if (!state.refreshing) break;
  }
  await loadNews({ full: true });
  btn.classList.remove('on');
  toast(total ? `새 뉴스 ${total}건을 가져왔어요` : '최신 상태예요');
}

let pollTimer = null;
const pollSeconds = () => (S.poll == null ? (state.mode === 'server' ? 60 : 300) : Number(S.poll));
function setupPolling() {
  clearInterval(pollTimer);
  const sec = pollSeconds();
  if (sec > 0) pollTimer = setInterval(() => (state.mode === 'server' ? pollServer() : checkSite()), sec * 1000);
}

/* ───────────────────────── 고르기 · 정렬 ───────────────────────── */
const hasTag = (it, cat) => (cat === '주요' ? (it.cross || 0) >= MAJOR_MIN : it.tags.includes(cat));
function computeVisible() {
  state.en = new Set(enabledCats());
  const en = state.en;
  state.visible = state.sorted.filter((it) => {
    if (!S.dart && it.dart) return false;
    return it.tags.some((t) => en.has(t)) || (en.has('주요') && (it.cross || 0) >= MAJOR_MIN);
  });
}
/** 중요도: 여러 언론이 함께 보도할수록, 최근일수록 높음 */
function score(it, now) {
  const ageH = (now - it.ts) / 3600;
  return Math.min(it.cross || 0, 10) * 1.5 + Math.max(0, 6 - ageH * 0.5)
    + (it.tags.includes('단독') ? 1 : 0) + (it.tags.includes('속보') ? 1 : 0);
}
const sortKey = () => (state.view === '주요' ? 'sortMajor' : 'sort');
function viewItems() {
  let arr;
  if (state.cluster) {
    const ids = new Set(state.cluster.ids);
    arr = state.sorted.filter((it) => ids.has(it.id));
  } else if (state.view === 'home' || state.view === '전체') {
    arr = state.visible;
  } else {
    arr = state.visible.filter((it) => hasTag(it, state.view));
  }
  if (state.q) {
    const words = state.q.toLowerCase().split(/\s+/).filter(Boolean);
    arr = arr.filter((it) => {
      const hay = (it.title + ' ' + it.source + ' ' + descOf(it)).toLowerCase();
      return words.every((w) => hay.includes(w));
    });
  }
  if (!state.cluster && S[sortKey()] === 'top') {
    const now = nowSec();
    arr = arr.slice().sort((a, b) => score(b, now) - score(a, now) || b.ts - a.ts);
  }
  return arr;
}
/** 같은 소식은 대표 기사 하나만 (나머지는 'N곳 보도'를 눌러 펼침) */
function grouped(arr) {
  if (!S.group || state.cluster) return arr;
  const out = [];
  const seen = new Set();
  for (const it of arr) {
    if (it.cl) {
      if (seen.has(it.cl)) continue;
      seen.add(it.cl);
    }
    out.push(it);
  }
  return out;
}
/** 분류별 개수 (묶어 보기면 '소식' 수) */
function navCounts() {
  const counts = {};
  const seen = {};
  const all = new Set();
  for (const it of state.visible) {
    const key = S.group && it.cl ? it.cl : it.id;
    all.add(key);
    const tags = (it.cross || 0) >= MAJOR_MIN ? ['주요'].concat(it.tags) : it.tags;
    for (const t of tags) {
      const s = seen[t] || (seen[t] = new Set());
      if (!s.has(key)) { s.add(key); counts[t] = (counts[t] || 0) + 1; }
    }
  }
  counts['전체'] = all.size;
  return counts;
}

/* ───────────────────────── 화면 그리기 ───────────────────────── */
function render() {
  computeVisible();
  renderNav();
  renderView();
  renderHot();
  updateSync();
}

function renderNav() {
  const counts = state.loaded ? navCounts() : {};
  const cur = state.cluster ? '' : state.view;
  const n = (c) => (state.loaded ? `<span class="n">${fmtNum(counts[c] || 0)}</span>` : '');
  const ordered = (g) => g.cats.filter((c) => state.en.has(c)).sort((a, b) => S.order.indexOf(a) - S.order.indexOf(b));

  let rail = `<div class="rail-group">
      <button class="nav-item" data-view="home" aria-current="${cur === 'home'}"><span class="ico">☀️</span>오늘의 요약</button>
      <button class="nav-item" data-view="전체" aria-current="${cur === '전체'}"><span class="ico">≡</span>전체${n('전체')}</button>
    </div>`;
  let bar = `<button class="chip" data-view="home" aria-current="${cur === 'home'}">요약</button>`
    + `<button class="chip" data-view="전체" aria-current="${cur === '전체'}">전체${n('전체')}</button>`;
  for (const g of GROUPS) {
    const cats = ordered(g);
    if (!cats.length) continue;
    rail += `<div class="rail-group"><div class="rail-label">${g.name}</div>`
      + cats.map((c) => `<button class="nav-item" data-view="${c}" aria-current="${cur === c}"><span class="dot t-${c}"></span>${c}${n(c)}</button>`).join('')
      + '</div>';
    bar += '<span class="sep"></span>' + cats.map((c) => `<button class="chip" data-view="${c}" aria-current="${cur === c}">${c}${n(c)}</button>`).join('');
  }
  $('#rail').innerHTML = rail;
  const catbar = $('#catbar');
  const left = catbar.scrollLeft;
  catbar.innerHTML = bar;
  catbar.scrollLeft = left;
  renderCatCounts(counts);
}
/** 좁은 화면: 고른 분류가 분류 줄에서 보이도록 */
function revealChip() {
  const bar = $('#catbar');
  const chip = $('.chip[aria-current="true"]', bar);
  if (!chip || !bar.clientWidth) return;
  const target = chip.offsetLeft - bar.clientWidth / 2 + chip.offsetWidth / 2;
  bar.scrollTo({ left: Math.max(0, target), behavior: 'smooth' });
}

function renderView() {
  const home = state.view === 'home' && !state.cluster;
  document.body.dataset.page = home ? 'home' : 'cat'; // CSS용 (data-view와 헷갈리지 않게)
  renderHead();
  renderTabs();
  const naverTab = !home && state.tab === 'naver';
  $('#digest').hidden = !home;
  $('#home-hot').hidden = !home;
  $('#toolbar').hidden = home || naverTab;
  $('#list-card').hidden = home || naverTab;
  $('#naver-card').hidden = !naverTab;
  if (home) renderDigest();
  else if (!naverTab) renderList();
  const banner = $('#cluster-banner');
  banner.hidden = !state.cluster;
  if (state.cluster) {
    banner.innerHTML = `<span>‘${esc(state.cluster.title)}’ 관련 기사 ${fmtNum(state.cluster.ids.length)}건 (같은 소식을 여러 언론사가 쓴 기사)</span><button class="link-btn" id="cluster-clear">✕ 닫기</button>`;
  }
  const sort = $('#sort');
  sort.value = S[sortKey()];
  sort.hidden = !!state.cluster;
  renderAiCard();
}

function renderHead() {
  const el = $('#view-head');
  if (state.view === 'home' && !state.cluster) {
    const d = new Date();
    const now = nowSec();
    const recent = state.visible.filter((it) => now - it.ts < 24 * 3600);
    const n = recent.length;
    const stories = new Set(recent.map((it) => (S.group && it.cl ? it.cl : it.id))).size;
    const outlets = state.status && state.status.outlets;
    const storyNote = stories < n ? ` (같은 소식끼리 묶으면 ${fmtNum(stories)}개)` : '';
    el.innerHTML = `<div class="hello"><h1>${d.getMonth() + 1}월 ${d.getDate()}일 ${DAYS[d.getDay()]}요일, 오늘의 뉴스</h1>
      <p>${state.loaded ? `${outlets ? `언론사 ${outlets}곳에서 ` : ''}모은 최근 24시간 기사 ${fmtNum(n)}건${storyNote} 가운데, 분야마다 중요한 소식을 골랐어요.` : '뉴스를 불러오는 중이에요…'}</p></div>`;
    return;
  }
  const v = state.cluster ? '전체' : state.view;
  const name = v === '전체' ? '전체 뉴스' : v;
  const desc = v === '전체' ? '최근 48시간 동안 모은 모든 뉴스예요. 왼쪽에서 분류를 고르면 그 분야만 볼 수 있어요.' : CAT_DESC[v];
  el.innerHTML = `<h1><span class="dot t-${v}"></span>${esc(name)}</h1><p class="desc">${esc(desc)}</p><div class="ext">${extLinks(v)}</div>`;
}

/** 분류마다 네이버·구글 뉴스로 바로 가는 링크 (사용자가 누를 때만 열림) */
function extLinks(v) {
  const q = state.queries[v];
  const naver = NAVER_SECTION[v] ? `https://news.naver.com/section/${NAVER_SECTION[v]}`
    : q ? `https://search.naver.com/search.naver?where=news&sort=1&query=${encodeURIComponent(q)}` : 'https://news.naver.com/';
  const google = q ? `https://news.google.com/search?q=${encodeURIComponent(q + ' when:1d')}&hl=ko&gl=KR&ceid=KR:ko`
    : 'https://news.google.com/home?hl=ko&gl=KR&ceid=KR:ko';
  const a = (cls, href, text, title) => `<a class="btn sm ${cls}" href="${esc(href)}" target="_blank" rel="noopener noreferrer" title="${esc(title)}">${text}</a>`;
  let html = a('naver', naver, '네이버 뉴스 ↗', NAVER_SECTION[v] ? `네이버 뉴스 ${v} 섹션` : `네이버 뉴스에서 ‘${q || '주요 뉴스'}’ 최신순`)
    + a('google', google, '구글 뉴스 ↗', `구글 뉴스에서 ‘${q || '주요 뉴스'}’ (최근 하루)`);
  if (v === '공시') html += a('dart', 'https://dart.fss.or.kr/dsac001/mainAll.do', 'DART 오늘의 공시 ↗', '금융감독원 전자공시 오늘의 공시');
  return html;
}

function renderTabs() {
  const v = state.view;
  const show = state.mode === 'server' && !state.cluster && v !== 'home' && v !== '전체'
    && !!state.queries[v] && !!(state.ai.naver && state.ai.naver.keys);
  $('#tabs').hidden = !show;
  if (!show) state.tab = 'list';
  $$('#tabs .tab').forEach((b) => b.setAttribute('aria-selected', String(b.dataset.tab === state.tab)));
}

/* 첫 화면: 분야별로 중요한 뉴스 5개씩 */
let digestOrder = [];
function renderDigest() {
  const el = $('#digest');
  if (!state.loaded) {
    el.innerHTML = `<div class="card list-empty">${state.loadError ? '뉴스를 불러오지 못했어요. 위의 새로고침을 눌러 주세요.' : '뉴스를 불러오는 중이에요…'}</div>`;
    return;
  }
  const now = nowSec();
  const en = state.en;
  const recent = state.visible.filter((it) => now - it.ts < 24 * 3600 && !it.dart);
  const used = new Set();
  const keyOf = (it) => it.cl || it.id;
  const pick = (arr, n, byTime) => {
    const list = byTime ? arr : arr.slice().sort((a, b) => score(b, now) - score(a, now) || b.ts - a.ts);
    const out = [];
    for (const it of list) {
      const k = keyOf(it);
      if (used.has(k)) continue;
      used.add(k);
      out.push(it);
      if (out.length >= n) break;
    }
    return out;
  };
  const secs = [];
  if (en.has('속보')) secs.push({ view: '속보', items: pick(recent.filter((it) => it.tags.includes('속보')), 5, true) });
  for (const s of SECTIONS) if (en.has(s)) secs.push({ view: s, items: pick(recent.filter((it) => it.tags.includes(s)), 5) });
  const fin = FINANCE.filter((c) => en.has(c));
  if (fin.length) secs.push({ view: null, items: pick(recent.filter((it) => it.tags.some((t) => fin.includes(t))), 5) });

  const counts = navCounts();
  digestOrder = [];
  el.innerHTML = secs.filter((s) => s.items.length).map((s) => {
    digestOrder.push(...s.items);
    const head = s.view
      ? `<h3><span class="dot t-${s.view}"></span>${s.view}<span class="sec-sub">${SEC_SUB[s.view] || ''}</span></h3><button class="sec-more" data-view="${s.view}">더 보기 ›</button>`
      : `<h3><span class="dot t-지수"></span>증시·기업<span class="sec-sub">공시·실적·금리·환율 등</span></h3>`;
    const chips = s.view ? '' : `<div class="mini-chips">${fin.map((c) => `<button class="chip" data-view="${c}">${c}<span class="n">${fmtNum(counts[c] || 0)}</span></button>`).join('')}</div>`;
    return `<section class="card sec"><div class="sec-head">${head}</div>${chips}<ol class="mini-list">${s.items.map((it) => itemHTML(it, { compact: true, hideTag: s.view })).join('')}</ol></section>`;
  }).join('') || '<div class="card list-empty">최근 24시간 뉴스가 아직 없어요.</div>';
}

function tagsOf(it, hideTag) {
  return S.order.filter((c) => c !== '주요' && c !== hideTag && state.en.has(c) && it.tags.includes(c));
}

function itemHTML(it, { compact = false, hideTag = null } = {}) {
  const tags = tagsOf(it, hideTag).slice(0, compact ? 2 : 3).map((t) => `<span class="tag t-${t}">${t}</span>`).join('');
  const isNew = state.baseline && it.ts > state.baseline && !state.visited.has(it.id);
  const cls = ['news'];
  if (state.visited.has(it.id)) cls.push('visited');
  if (state.fresh.has(it.id)) cls.push('fresh');
  const desc = S.showDesc && !compact && !it.dart ? descOf(it) : '';
  const open = state.expanded.has(it.id);
  const cross = (it.cross || 0) >= 2 && !state.cluster
    ? `<button class="cross" data-act="sibs" aria-expanded="${open}" title="같은 소식을 다룬 다른 언론사 기사 보기">${it.cross}곳 보도 ${open ? '▴' : '▾'}</button>` : '';
  const actions = compact ? '' : `<div class="news-actions">
      <button class="act" data-act="speak" title="제목 듣기" aria-label="제목 듣기">🔊</button>
      ${state.mode === 'server' ? '<button class="act ai" data-act="ai" title="AI 해설" aria-label="AI 해설">✦</button>' : ''}
    </div>`;
  return `<li class="${cls.join(' ')}" data-id="${esc(it.id)}">
    <div class="news-main">
      <div class="news-meta">${tags}<span class="time" title="${esc(new Date(it.ts * 1000).toLocaleString('ko-KR'))}">${fmtTime(it.ts)}</span><span class="sep">·</span><span class="src">${esc(it.source)}</span>${cross}</div>
      <a class="news-title" href="${esc(safeUrl(it.link))}" target="_blank" rel="noopener noreferrer">${isNew ? '<span class="new-dot" title="지난 방문 이후 새 뉴스"></span>' : ''}${esc(it.title)}</a>
      ${desc ? `<p class="news-desc">${esc(desc)}</p>` : ''}${open ? sibsHTML(it) : ''}
    </div>${actions}
  </li>`;
}

function sibsHTML(it) {
  const sibs = (state.byCl.get(it.cl) || []).filter((x) => x.id !== it.id);
  if (!sibs.length) return '';
  return `<ul class="sibs">${sibs.slice(0, 25).map((s) => `<li><span class="src">${esc(s.source)}</span><a href="${esc(safeUrl(s.link))}" target="_blank" rel="noopener noreferrer" data-id="${esc(s.id)}">${esc(s.title)}</a><span class="time">${fmtTime(s.ts)}</span></li>`).join('')}</ul>`;
}

function renderList() {
  const all = viewItems();
  const arr = grouped(all);
  const shown = arr.slice(0, state.limit);
  const hideTag = state.cluster ? null : state.view;
  $('#news-list').innerHTML = shown.map((it) => itemHTML(it, { hideTag })).join('');
  const empty = $('#list-empty');
  empty.hidden = shown.length > 0;
  if (!shown.length) {
    empty.textContent = !state.loaded ? (state.loadError ? '뉴스를 불러오지 못했어요.' : '뉴스를 불러오는 중이에요…')
      : state.q ? `‘${state.q}’에 맞는 뉴스가 없어요.` : '아직 이 분류의 뉴스가 없어요.';
  }
  const more = $('#more');
  more.hidden = arr.length <= state.limit;
  more.textContent = `더 보기 (${fmtNum(arr.length - state.limit)}개 남음)`;
  $('#result-count').textContent = !state.loaded ? ''
    : arr.length !== all.length ? `소식 ${fmtNum(arr.length)}개 · 기사 ${fmtNum(all.length)}건` : `${fmtNum(all.length)}건`;
}

function hotHTML(list) {
  if (!list.length) return `<li class="hot-empty">${state.loaded ? '아직 여러 언론이 함께 다룬 소식이 없어요.' : '불러오는 중…'}</li>`;
  return list.map((h, i) => `
    <li class="hot-item">
      <a href="${esc(safeUrl(h.link))}" target="_blank" rel="noopener noreferrer" data-id="${esc(h.id)}">${esc(h.title)}</a>
      <div class="hot-sub">
        <button class="hot-count" data-hot="${i}" title="이 소식을 다룬 기사 모두 보기">${h.count}곳 보도</button>
        <span class="hot-src">${esc(h.sources.slice(0, 3).join(', '))}</span><span>· ${fmtTime(h.ts)}</span>
      </div>
    </li>`).join('');
}
function renderHot() {
  $('#hot-list').innerHTML = hotHTML(state.hot);
  $('#home-hot-list').innerHTML = hotHTML(state.hot.slice(0, 5));
}

/* ───────────────────────── 네이버 검색 탭 (서버 모드) ───────────────────────── */
const ENT = { amp: '&', lt: '<', gt: '>', quot: '"', apos: "'", nbsp: ' ' };
function decodeEntities(s) {
  return s.replace(/&(#x[0-9a-f]+|#\d+|[a-z]+);/gi, (m, e) => {
    if (e[0] === '#') {
      const n = e[1] === 'x' || e[1] === 'X' ? parseInt(e.slice(2), 16) : parseInt(e.slice(1), 10);
      return Number.isFinite(n) && n > 0 && n < 0x110000 ? String.fromCodePoint(n) : m;
    }
    return ENT[e.toLowerCase()] ?? m;
  });
}
/** 네이버가 준 글자 그대로 보여 주되, 검색어 강조(<b>)만 살림 */
function naverText(s) {
  return String(s || '').split(/(<\/?b>)/i).map((p) => {
    if (/^<b>$/i.test(p)) return '<b>';
    if (/^<\/b>$/i.test(p)) return '</b>';
    return esc(decodeEntities(p.replace(/<[^>]*>/g, '')));
  }).join('');
}
async function loadNaver(cat) {
  state.naver = { cat, data: null, error: null, loading: true };
  renderNaver();
  try {
    const r = await fetch('api/naver?cat=' + encodeURIComponent(cat), { headers: { 'X-Requested-With': 'newsradar' }, cache: 'no-store' });
    const d = await r.json();
    if (!r.ok) throw new Error(d.error || 'HTTP ' + r.status);
    if (state.naver.cat === cat) state.naver = { cat, data: d, error: null, loading: false };
  } catch (e) {
    if (state.naver.cat === cat) state.naver = { cat, data: null, error: e.message || '알 수 없는 오류', loading: false };
  }
  if (state.tab === 'naver' && state.view === cat) renderNaver();
}
function renderNaver() {
  const el = $('#naver-card');
  const nv = state.naver;
  if (nv.loading) { el.innerHTML = `<div class="status">네이버에서 ‘${esc(state.queries[nv.cat] || nv.cat)}’ 검색하는 중…</div>`; return; }
  if (nv.error) {
    el.innerHTML = `<div class="status">네이버 검색을 불러오지 못했어요: ${esc(nv.error)}</div><button class="btn sm" data-act="naver-retry">다시 시도</button>`;
    return;
  }
  const d = nv.data;
  if (!d) { el.innerHTML = ''; return; }
  el.innerHTML = `<div class="naver-head"><span>네이버 뉴스 검색 ‘<b>${esc(d.q)}</b>’ · 최신순 ${d.items.length}건 · ${fmtClock(d.at)} 기준</span><button class="link-btn" data-act="naver-retry">다시 검색</button></div>
    <ol class="naver-list">${d.items.map((x) => {
      const url = safeUrl(x.originallink || x.link);
      return `<li><a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${naverText(x.title)}</a>${x.description ? `<p>${naverText(x.description)}</p>` : ''}<span class="meta">${esc(hostOf(url))}${x.ts ? ' · ' + fmtTime(x.ts) : ''}</span></li>`;
    }).join('')}</ol>
    <p class="naver-note">네이버 검색 API가 준 결과를 순서와 내용 그대로 보여 줘요. 위의 ‘모아본 뉴스’와 섞지 않고, 저장하지도 않아요. 네이버™는 NAVER®의 등록상표입니다.</p>`;
}

/* ───────────────────────── 읽어주기 (음성) ───────────────────────── */
const HANJA = { '美': '미국', '中': '중국', '日': '일본', '韓': '한국', '北': '북한', '與': '여당', '野': '야당', '亞': '아시아', '英': '영국', '獨': '독일', '佛': '프랑스', '銀': '은행', '株': '주', '檢': '검찰', '露': '러시아', '印': '인도', '臺': '대만', '港': '홍콩', '對': '대', '新': '신', '前': '전', '李': '이', '尹': '윤', '曺': '조', '靑': '청와대', '軍': '군', '警': '경찰', '法': '법원' };
const HANJA_RE = new RegExp('[' + Object.keys(HANJA).join('') + ']', 'g');
/** 화면 글자를 소리 내 읽기 좋게: 마크다운·근거번호 제거, 한자 약어 풀기, 줄마다 문장으로 끊기 */
function speechify(text) {
  return String(text).split('\n').map((line) => {
    let s = line
      .replace(/\[(\d{1,3}(?:\s*[,，·]\s*\d{1,3})*)\]/g, '')
      .replace(/^\s*#{1,6}\s*/, '')
      .replace(/^\s*(?:[-*•]|\d+[.)])\s+/, '')
      .replace(/[\[【<〈(]\s*(속보|단독|종합\d?보?|특징주|공시|마감시황|fn마감시황)\s*[\]】>〉)]/g, '$1, ')
      .replace(HANJA_RE, (c) => HANJA[c] || c)
      .replace(/%p/g, '퍼센트포인트')
      .replace(/↑/g, ' 상승').replace(/↓/g, ' 하락')
      .replace(/[…·—–]/g, ', ')
      .replace(/[#*_`>"“”‘’'「」『』\[\]【】<>]/g, ' ')
      .replace(/[ \t]+/g, ' ')
      .replace(/\s+([.,!?])/g, '$1')
      .replace(/(?:,\s*){2,}/g, ', ')
      .replace(/^[,\s]+|[,\s]+$/g, '');
    if (s && !/[.!?。]$/.test(s)) s += '.';
    return s;
  }).filter(Boolean).join('\n');
}
function splitSentences(text) {
  const out = [];
  for (const s of text.split(/(?<=[.!?。])\s+|\n+/)) {
    let rest = s.trim();
    while (rest.length > 160) {
      let cut = rest.lastIndexOf(',', 160);
      if (cut < 60) cut = rest.lastIndexOf(' ', 160);
      if (cut < 60) cut = 160;
      out.push(rest.slice(0, cut + 1));
      rest = rest.slice(cut + 1).trim();
    }
    if (rest) out.push(rest);
  }
  return out;
}

const Speech = {
  supported: 'speechSynthesis' in window,
  voices: [],
  token: 0,
  speaking: false,
  loadVoices() {
    if (!this.supported) return;
    this.voices = speechSynthesis.getVoices().filter((v) => /^ko/i.test(v.lang));
    const sel = $('#opt-voice');
    if (!this.voices.length) { sel.innerHTML = '<option value="">한국어 목소리 없음 (시스템 기본)</option>'; return; }
    sel.innerHTML = this.voices.map((v) => `<option value="${esc(v.name)}">${esc(v.name)}</option>`).join('');
    sel.value = (this.pick() || {}).name || '';
  },
  pick() {
    return this.voices.find((v) => v.name === S.voice)
      || this.voices.find((v) => /yuna|유나/i.test(v.name) && /premium|enhanced|고품질/i.test(v.name))
      || this.voices.find((v) => /yuna|유나/i.test(v.name))
      || this.voices.find((v) => /google/i.test(v.name))
      || this.voices[0];
  },
  /** segments: [{text}] · onSegment(i): 각 덩어리 시작 때 · label: 재생 바 문구 */
  speak(segments, { onSegment, onEnd, label } = {}) {
    if (!this.supported) { toast('이 브라우저는 읽어주기를 지원하지 않아요.'); return; }
    this.stop();
    const my = ++this.token;
    const queue = [];
    segments.forEach((seg, i) => splitSentences(speechify(seg.text)).forEach((t) => queue.push({ t, i })));
    if (!queue.length) return;
    let k = 0;
    this.speaking = true;
    showPlayer(label || '읽는 중');
    const next = () => {
      if (my !== this.token) return;
      if (k >= queue.length) { this.finish(); if (onEnd) onEnd(); return; }
      const { t, i } = queue[k++];
      const u = new SpeechSynthesisUtterance(t);
      u.lang = 'ko-KR';
      const v = this.pick();
      if (v) u.voice = v;
      u.rate = S.rate;
      u.onstart = () => { if (my === this.token && onSegment) onSegment(i); };
      u.onend = next;
      u.onerror = next;
      speechSynthesis.speak(u);
    };
    setTimeout(next, 80); // 직전 cancel() 바로 뒤의 speak를 무시하는 브라우저가 있음
  },
  finish() {
    this.speaking = false;
    hidePlayer();
    $$('.news.reading').forEach((el) => el.classList.remove('reading'));
    $('#btn-listen').classList.remove('on');
    $('#ai-stop').hidden = true;
  },
  stop() {
    this.token++;
    if (this.supported) speechSynthesis.cancel();
    this.finish();
  },
};
function showPlayer(text) { $('#player-text').textContent = text; $('#player').hidden = false; }
function hidePlayer() { $('#player').hidden = true; }

function listenHeadlines() {
  if (Speech.speaking) { Speech.stop(); return; }
  let items;
  let scope;
  if (state.view === 'home' && !state.cluster) {
    items = (state.hot.length ? state.hot : digestOrder).slice(0, S.count);
    scope = '오늘의 주요 뉴스';
  } else {
    items = grouped(viewItems()).slice(0, S.count);
    scope = state.cluster ? '관련 기사' : state.view === '전체' ? '최신 뉴스' : `${state.view} 뉴스`;
  }
  if (!items.length) { toast('읽을 뉴스가 없어요.'); return; }
  const segs = [{ text: `${scope} ${items.length}개를 읽어 드릴게요.` }]
    .concat(items.map((it, i) => ({ text: `${i + 1}번. ${it.source}. ${it.title}.` })));
  $('#btn-listen').classList.add('on');
  Speech.speak(segs, {
    label: `${scope} 듣는 중`,
    onSegment: (i) => {
      $$('.news.reading').forEach((el) => el.classList.remove('reading'));
      if (i === 0) return;
      const it = items[i - 1];
      $('#player-text').textContent = `${i}/${items.length} · ${it.title}`;
      const row = document.querySelector(`.news[data-id="${CSS.escape(it.id)}"]`);
      if (row) { row.classList.add('reading'); row.scrollIntoView({ block: 'center', behavior: 'smooth' }); }
    },
  });
}

/* ───────────────────────── AI 공통 ───────────────────────── */
async function streamAI(url, body, onEvent, signal) {
  const res = await fetch(url, { method: 'POST', headers: API_HEADERS, body: JSON.stringify(body), signal });
  if (!res.ok || !res.body) throw new Error('HTTP ' + res.status);
  const reader = res.body.getReader();
  const dec = new TextDecoder();
  let buf = '';
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buf += dec.decode(value, { stream: true });
    let i;
    while ((i = buf.indexOf('\n\n')) >= 0) {
      const chunk = buf.slice(0, i);
      buf = buf.slice(i + 2);
      if (chunk.startsWith('data: ')) {
        try { onEvent(JSON.parse(chunk.slice(6))); } catch { /* 조각 무시 */ }
      }
    }
  }
}

const VERDICT = { '호재': 'good', '악재': 'bad', '중립': 'neutral', '불확실': 'neutral' };
function inlineMD(s, refs) {
  s = esc(s);
  s = s.replace(/\*\*(.+?)\*\*/g, (_, t) => {
    const v = VERDICT[t.trim()];
    return v ? `<span class="verdict ${v}">${t}</span>` : `<strong>${t}</strong>`;
  });
  s = s.replace(/\[(\d{1,3}(?:\s*[,，·]\s*\d{1,3})*)\]/g, (m, nums) => {
    const links = nums.split(/\s*[,，·]\s*/).map((n) => {
      const r = refs && refs[n];
      return r ? `<a class="ref" href="${esc(safeUrl(r.link))}" target="_blank" rel="noopener noreferrer" title="${esc(r.source + ' · ' + r.title)}">${n}</a>` : '';
    }).join('');
    return links || m;
  });
  return s;
}
function renderMD(src, refs) {
  let html = '';
  let list = null;
  const close = () => { if (list) { html += `</${list}>`; list = null; } };
  for (const raw of String(src).replace(/\r/g, '').split('\n')) {
    const line = raw.trimEnd();
    let m;
    if (!line.trim()) { close(); continue; }
    if ((m = line.match(/^#{1,4}\s+(.*)/))) { close(); html += `<h4>${inlineMD(m[1], refs)}</h4>`; continue; }
    if ((m = line.match(/^\s*[-*•]\s+(.*)/))) { if (list !== 'ul') { close(); html += '<ul>'; list = 'ul'; } html += `<li>${inlineMD(m[1], refs)}</li>`; continue; }
    if ((m = line.match(/^\s*\d+[.)]\s+(.*)/))) { if (list !== 'ol') { close(); html += '<ol>'; list = 'ol'; } html += `<li>${inlineMD(m[1], refs)}</li>`; continue; }
    close();
    html += `<p>${inlineMD(line, refs)}</p>`;
  }
  close();
  return html;
}

/** AI 결과 영역 하나를 다루는 작은 컨트롤러 */
function aiPanel(el) {
  const p = { el, text: '', refs: {}, ctrl: null, pending: false };
  p.paint = (final) => {
    if (p.pending && !final) return;
    p.pending = true;
    requestAnimationFrame(() => {
      p.pending = false;
      el.innerHTML = renderMD(p.text, p.refs);
      el.classList.toggle('streaming', !final);
    });
  };
  p.status = (msg) => { el.hidden = false; el.classList.remove('streaming'); el.innerHTML = `<div class="status">${esc(msg)}</div>`; };
  p.error = (msg) => { el.hidden = false; el.classList.remove('streaming'); el.innerHTML = (p.text ? renderMD(p.text, p.refs) : '') + `<p class="error">${esc(msg)}</p>`; };
  p.abort = () => { if (p.ctrl) p.ctrl.abort(); p.ctrl = null; };
  /** 스트림 실행. 결과: {ok, cached, at, usage, empty} */
  p.run = async (url, body, { quietStart = false } = {}) => {
    p.abort();
    const ctrl = p.ctrl = new AbortController();
    p.text = ''; p.refs = {};
    if (!quietStart) p.status('준비하는 중…');
    let result = { ok: false };
    try {
      await streamAI(url, body, (ev) => {
        if (ctrl.signal.aborted) return;
        if (ev.type === 'refs') p.refs = ev.refs || {};
        else if (ev.type === 'status') { if (!p.text) p.status(ev.text); }
        else if (ev.type === 'text') { el.hidden = false; p.text += ev.text; p.paint(false); }
        else if (ev.type === 'error') { result = { ok: false, error: ev.text }; p.error(ev.text); }
        else if (ev.type === 'done') { result = Object.assign({ ok: !ev.empty }, ev); }
      }, ctrl.signal);
      if (result.ok) p.paint(true);
      else if (!result.error && !result.empty) p.error('응답이 중간에 끊겼어요. 다시 시도해 주세요.');
    } catch (e) {
      if (e.name === 'AbortError') { if (p.text) p.paint(true); else el.hidden = true; return { ok: false, aborted: true }; }
      p.error('서버에 연결하지 못했어요.');
    } finally {
      if (p.ctrl === ctrl) p.ctrl = null;
    }
    return result;
  };
  return p;
}

/* ───────────────────────── AI 브리핑 · 질문 ───────────────────────── */
const brief = aiPanel($('#ai-body'));
const ask = aiPanel($('#ask-body'));
let siteBriefShown = 0;

function currentTag() {
  return (!state.cluster && state.view !== 'home' && state.view !== '전체') ? state.view : '';
}

function renderAiCard() {
  const card = $('#ai-card');
  const home = state.view === 'home' && !state.cluster;
  if (state.mode === 'site') {
    const b = state.brief;
    card.hidden = !(home && b && b.text);
    if (card.hidden) return;
    $('#ai-controls').hidden = true;
    $('#ask-form').hidden = true;
    $('#ask-body').hidden = true;
    $('#ai-setup').hidden = true;
    $('#ai-notice').hidden = false;
    $('#ai-foot').hidden = false;
    $('#ai-title').innerHTML = '<span class="spark">✦</span> AI 뉴스 브리핑';
    $('#ai-sub').textContent = `${fmtClock(b.at)}에 AI가 최근 ${b.hours || 12}시간 뉴스를 읽고 정리했어요.`;
    $('#ai-meta').textContent = `${fmtTime(b.at)} 정리 · Claude Opus 5.5`;
    if (siteBriefShown !== b.at) {
      siteBriefShown = b.at;
      brief.text = b.text;
      brief.refs = b.refs || {};
      const body = $('#ai-body');
      body.hidden = false;
      body.innerHTML = renderMD(b.text, brief.refs);
      body.classList.add('collapsed');
      $('#ai-more').hidden = false;
      requestAnimationFrame(() => {
        if (body.scrollHeight <= body.clientHeight + 40) { body.classList.remove('collapsed'); $('#ai-more').hidden = true; }
      });
    }
    return;
  }
  // 서버 모드: 키가 있으면 어느 분류에서나, 없으면 첫 화면에만 안내
  const on = !!state.ai.available;
  card.hidden = !!state.cluster || (!on && !home);
  $('#ai-controls').hidden = !on;
  $('#ask-form').hidden = !on;
  $('#ai-setup').hidden = on;
  $('#ai-notice').hidden = !on || $('#ai-body').hidden;
  if (!on) { $('#ai-body').hidden = true; $('#ai-foot').hidden = true; $('#ask-body').hidden = true; }
  const tag = currentTag();
  $('#ai-title').innerHTML = `<span class="spark">✦</span> AI 뉴스 브리핑${tag ? ` <span class="tag t-${tag}">${tag}</span>` : ''}`;
  $('#ai-sub').textContent = on ? `Claude가 ${tag ? `‘${tag}’` : '주요'} 뉴스를 읽고 핵심만 정리해 드려요.` : '최근 뉴스 수백 건을 AI가 읽고 핵심만 정리해 주는 기능이에요.';
}

let briefRun = 0;
let briefGenerating = false;
async function runBrief({ force = false, cachedOnly = false } = {}) {
  if (state.mode !== 'server' || !state.ai.available) return;
  const btn = $('#ai-brief-btn');
  if (briefGenerating) {
    if (!cachedOnly) brief.abort(); // 만드는 중에 버튼을 다시 누르면 중지
    return;
  }
  const my = ++briefRun;
  const body = { tag: currentTag(), hours: Number($('#ai-hours').value), force, cached_only: cachedOnly };
  $('#ai-foot').hidden = true;
  $('#ai-notice').hidden = true;
  $('#ai-body').classList.remove('collapsed');
  if (!cachedOnly) { briefGenerating = true; btn.textContent = '중지'; }
  const r = await brief.run('api/ai/brief', body, { quietStart: cachedOnly });
  if (!cachedOnly) briefGenerating = false;
  if (my !== briefRun) return; // 더 최근 요청이 화면을 맡음
  if (r.empty) $('#ai-body').hidden = true;
  if (r.ok) {
    $('#ai-foot').hidden = false;
    $('#ai-notice').hidden = false;
    $('#ai-more').hidden = true;
    $('#ai-meta').textContent = (r.cached ? `${fmtTime(r.at)} 생성됨 · ` : '방금 생성 · ') + 'Claude Opus 5.5';
  }
  btn.textContent = r.ok ? '다시 생성' : '브리핑 생성';
  btn.dataset.force = r.ok ? '1' : '';
}

async function runAsk(question) {
  return ask.run('api/ai/ask', { question, tag: currentTag(), hours: Number($('#ai-hours').value) });
}

/* ───────────────────────── AI 기사 해설 ───────────────────────── */
const analysis = aiPanel($('#an-body'));
let analysisItem = null;

function openAnalysis(id, force = false) {
  const it = state.items.get(id);
  if (!it) return;
  analysisItem = it;
  const tags = it.tags.map((t) => `<span class="tag t-${t}">${t}</span>`).join('');
  $('#an-meta').innerHTML = `${tags}<span>${fmtTime(it.ts)}</span><span>·</span><span>${esc(it.source)}</span>`;
  const a = $('#an-title');
  a.textContent = it.title;
  a.href = safeUrl(it.link);
  $('#an-open').href = safeUrl(it.link);
  const desc = descOf(it);
  $('#an-desc').textContent = desc;
  $('#an-desc').hidden = !desc || it.dart;
  openDrawer('#analysis');
  if (!state.ai.available) {
    analysis.abort();
    const b = $('#an-body');
    b.hidden = false;
    b.innerHTML = '<p>AI 해설을 쓰려면 Claude API 키가 필요해요.</p><p><button class="btn primary sm" id="an-setup">API 키 설정하기</button></p>';
    $('#an-retry').hidden = true;
    $('#an-speak').hidden = true;
    return;
  }
  $('#an-retry').hidden = false;
  $('#an-speak').hidden = false;
  analysis.run('api/ai/analyze', { id, force });
}

/* ───────────────────────── 서랍(패널) ───────────────────────── */
function openDrawer(sel) {
  $$('.drawer').forEach((d) => { if (('#' + d.id) !== sel) d.hidden = true; });
  $(sel).hidden = false;
  $('#backdrop').hidden = false;
}
function closeDrawers() {
  $$('.drawer').forEach((d) => { d.hidden = true; });
  $('#backdrop').hidden = true;
  analysis.abort();
}
function openSettings(focusSel) {
  renderCatList();
  openDrawer('#settings');
  if (focusSel) setTimeout(() => { const el = $(focusSel); if (el) el.focus(); }, 50);
}

/* ───────────────────────── 설정 ───────────────────────── */
const GRIP = '<svg width="10" height="16" viewBox="0 0 10 16"><g fill="currentColor"><circle cx="2" cy="2" r="1.5"/><circle cx="8" cy="2" r="1.5"/><circle cx="2" cy="8" r="1.5"/><circle cx="8" cy="8" r="1.5"/><circle cx="2" cy="14" r="1.5"/><circle cx="8" cy="14" r="1.5"/></g></svg>';
const groupCats = (g) => g.cats.slice().sort((a, b) => S.order.indexOf(a) - S.order.indexOf(b));

function renderCatList() {
  $('#cat-list').innerHTML = GROUPS.map((g) => `<li>
      <div class="cat-group-label">${g.name}</div>
      <ul class="cat-sub">${groupCats(g).map((c) => `
        <li class="cat-item" draggable="true" data-cat="${c}">
          <span class="handle" title="끌어서 순서 바꾸기">${GRIP}</span>
          <label><input type="checkbox" data-cat="${c}" ${S.disabled.includes(c) ? '' : 'checked'} aria-label="${c} 보이기 (Alt+화살표로 순서 이동)"><span class="dot t-${c}"></span>${c}</label>
          <span class="cnt" data-cnt="${c}"></span>
        </li>`).join('')}</ul>
    </li>`).join('');
  renderCatCounts();
}
function renderCatCounts(counts) {
  if (!counts) { computeVisible(); counts = state.loaded ? navCounts() : {}; }
  $$('#cat-list .cnt').forEach((el) => { el.textContent = state.loaded ? fmtNum(counts[el.dataset.cnt] || 0) : ''; });
}
/** 같은 묶음 안에서 한 칸 위/아래로 */
function moveCat(cat, dir) {
  const g = GROUPS.find((x) => x.cats.includes(cat));
  const cats = groupCats(g);
  const j = cats.indexOf(cat) + dir;
  if (j < 0 || j >= cats.length) return;
  const a = S.order.indexOf(cat);
  const b = S.order.indexOf(cats[j]);
  [S.order[a], S.order[b]] = [S.order[b], S.order[a]];
  saveSettings();
  renderCatList();
  render();
}

function setupCatDnD() {
  const list = $('#cat-list');
  let drag = null;
  const clear = () => $$('.cat-item', list).forEach((x) => x.classList.remove('drop-before', 'drop-after'));
  list.addEventListener('dragstart', (e) => {
    const li = e.target.closest('.cat-item');
    if (!li) return;
    drag = li;
    li.classList.add('dragging');
    e.dataTransfer.effectAllowed = 'move';
    e.dataTransfer.setData('text/plain', li.dataset.cat);
  });
  list.addEventListener('dragover', (e) => {
    const li = e.target.closest('.cat-item');
    if (!li || !drag || li.parentElement !== drag.parentElement) return; // 같은 묶음 안에서만
    e.preventDefault();
    const r = li.getBoundingClientRect();
    clear();
    if (li !== drag) li.classList.add(e.clientY > r.top + r.height / 2 ? 'drop-after' : 'drop-before');
  });
  list.addEventListener('drop', (e) => {
    e.preventDefault();
    const li = e.target.closest('.cat-item');
    if (!li || !drag || li === drag || li.parentElement !== drag.parentElement) return;
    const after = li.classList.contains('drop-after');
    const cat = drag.dataset.cat;
    const order = S.order.filter((c) => c !== cat);
    order.splice(order.indexOf(li.dataset.cat) + (after ? 1 : 0), 0, cat);
    S.order = order;
    saveSettings();
    renderCatList();
    render();
  });
  list.addEventListener('dragend', () => {
    if (drag) drag.classList.remove('dragging');
    drag = null;
    clear();
  });
  list.addEventListener('change', (e) => {
    const c = e.target.dataset.cat;
    if (!c) return;
    S.disabled = e.target.checked ? S.disabled.filter((x) => x !== c) : S.disabled.concat(c);
    saveSettings();
    if (S.disabled.includes(state.view)) setView('home', { push: true });
    else render();
  });
  list.addEventListener('keydown', (e) => {
    const c = e.target.dataset && e.target.dataset.cat;
    if (!c || !e.altKey || (e.key !== 'ArrowUp' && e.key !== 'ArrowDown')) return;
    e.preventDefault();
    moveCat(c, e.key === 'ArrowUp' ? -1 : 1);
    const box = $(`#cat-list input[data-cat="${c}"]`);
    if (box) box.focus();
  });
}

function bindSettings() {
  const bind = (id, key, { type = 'checkbox', after } = {}) => {
    const el = $(id);
    if (type === 'checkbox') el.checked = !!S[key]; else el.value = String(S[key]);
    el.addEventListener('change', () => {
      S[key] = type === 'checkbox' ? el.checked : (type === 'number' ? Number(el.value) : el.value);
      saveSettings();
      if (after) after();
    });
  };
  bind('#opt-group', 'group', { after: () => { state.limit = 100; render(); } });
  bind('#opt-desc', 'showDesc', { after: async () => { if (S.showDesc) await ensureDesc(); renderView(); } });
  bind('#opt-dart', 'dart', { after: render });
  bind('#opt-count', 'count', { type: 'number' });
  bind('#opt-voice', 'voice', { type: 'text' });
  const poll = $('#opt-poll');
  poll.value = String(pollSeconds());
  poll.addEventListener('change', () => { S.poll = Number(poll.value); saveSettings(); setupPolling(); });
  const rate = $('#opt-rate');
  rate.value = S.rate;
  $('#rate-val').textContent = S.rate.toFixed(1) + '배';
  rate.addEventListener('input', () => { S.rate = Number(rate.value); $('#rate-val').textContent = S.rate.toFixed(1) + '배'; saveSettings(); });
  $('#voice-test').addEventListener('click', () => Speech.speak([{ text: '안녕하세요. 오늘의 주요 뉴스를 읽어 드릴게요.' }], { label: '목소리 테스트' }));

  const notify = $('#opt-notify');
  notify.checked = S.notify && 'Notification' in window && Notification.permission === 'granted';
  notify.addEventListener('change', async () => {
    if (notify.checked) {
      if (!('Notification' in window)) { notify.checked = false; toast('이 브라우저는 알림을 지원하지 않아요.'); return; }
      const perm = await Notification.requestPermission();
      if (perm !== 'granted') { notify.checked = false; toast('브라우저에서 알림이 차단되어 있어요.'); }
    }
    S.notify = notify.checked;
    saveSettings();
  });

  $('#cat-all').addEventListener('click', () => { S.disabled = []; saveSettings(); renderCatList(); render(); });
  $('#cat-reset').addEventListener('click', () => { S.disabled = []; S.order = ALL_CATS.slice(); saveSettings(); renderCatList(); render(); });

  $('#key-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const key = $('#key-input').value.trim();
    if (!key) { toast('API 키를 입력해 주세요.'); return; }
    if (!/^sk-ant-/.test(key)) toast('보통 sk-ant-로 시작하는 키예요. 그대로 저장할게요.');
    if (await saveKey(key)) { $('#key-input').value = ''; toast('저장했어요. 이제 AI 기능을 쓸 수 있어요.'); }
  });
  $('#key-clear').addEventListener('click', async () => { if (await saveKey('')) toast('저장된 키를 지웠어요.'); });

  $('#naver-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const id = $('#naver-id').value.trim();
    const secret = $('#naver-secret').value.trim();
    if (!id || !secret) { toast('Client ID와 Client Secret을 모두 넣어 주세요.'); return; }
    $('#naver-status').textContent = '확인하는 중…';
    const nv = await saveNaver(id, secret);
    if (nv.ok) { $('#naver-id').value = ''; $('#naver-secret').value = ''; toast('네이버 검색을 연결했어요. 분류마다 ‘네이버 검색’ 탭이 생겨요.'); }
    else toast('연결하지 못했어요: ' + (nv.error || '키를 확인해 주세요'), 5000);
  });
  $('#naver-clear').addEventListener('click', async () => { await saveNaver('', ''); toast('네이버 연결을 해제했어요.'); });
}

async function postJSON(url, body) {
  const r = await fetch(url, { method: 'POST', headers: API_HEADERS, body: JSON.stringify(body) });
  if (!r.ok) throw new Error('HTTP ' + r.status);
  return r.json();
}
async function saveNaver(id, secret) {
  try {
    const st = await postJSON('api/naver/key', { id, secret });
    applyAiStatus(st);
    renderView();
    return st.naver || {};
  } catch { toast('저장하지 못했어요. 서버가 켜져 있는지 확인해 주세요.'); return {}; }
}
async function saveKey(key) {
  try {
    applyAiStatus(await postJSON('api/ai/key', { key }));
    renderView();
    return true;
  } catch { toast('저장하지 못했어요. 서버가 켜져 있는지 확인해 주세요.'); return false; }
}

function applyNaverStatus(nv) {
  if (!nv) return;
  const el = $('#naver-status');
  if (!nv.keys) el.textContent = '연결 안 됨 · 아래에 네이버 검색 API 키를 넣으면 분류마다 네이버 검색 결과를 바로 볼 수 있어요.';
  else if (nv.ok === false) el.innerHTML = `<b class="warn">연결 실패</b> · ${esc(nv.error || '알 수 없는 오류')} (키 ${esc(nv.id_hint)})`;
  else el.textContent = `연결됨 · 키 ${nv.id_hint}${nv.mode === 'hub' ? ' · API HUB' : nv.mode === 'legacy' ? ' · 개발자센터' : ''}`;
}

function renderSourceStatus() {
  const st = state.status;
  if (!st) return;
  $('#source-status').innerHTML = `언론사 <b>${fmtNum(st.outlets)}곳</b> · RSS ${fmtNum(st.feeds_ok)}/${fmtNum(st.feeds_total)}개 정상 · 최근 48시간 기사 <b>${fmtNum(st.items)}건</b>`
    + (state.updatedAt ? ` · 마지막 수집 ${fmtTime(state.updatedAt)}` : '');
  $('#guide-outlets').textContent = `${fmtNum(st.outlets)}곳`;
}
function renderSiteAiStatus() {
  const b = state.brief;
  $('#site-ai-status').textContent = b ? `마지막 AI 브리핑: ${fmtTime(b.at)}` : '지금은 AI 브리핑이 없어요. (API 키를 등록하지 않았거나, 아직 만들 시간이 안 됐어요.)';
}

function applyAiStatus(st) {
  state.ai = st || { available: false, sdk: true };
  applyNaverStatus(state.ai.naver);
  let msg;
  if (!state.ai.sdk) msg = 'AI 라이브러리가 설치되지 않았어요. 뉴스보기.command로 실행하면 자동으로 설치돼요.';
  else if (!state.ai.available) msg = '아직 API 키가 없어요. 아래에 키를 넣으면 AI 브리핑·기사 해설·질문 기능이 켜져요.';
  else if (state.ai.source === 'config') msg = `사용 가능 · 모델 Claude Opus 5.5 · 저장된 키 ${state.ai.key_hint}`;
  else if (state.ai.source === 'env') msg = '사용 가능 · 환경변수 ANTHROPIC_API_KEY의 키를 쓰는 중';
  else msg = '사용 가능 · ant auth login 프로필을 쓰는 중';
  $('#ai-status-text').textContent = msg;
}

/* ───────────────────────── 알림 ───────────────────────── */
function notifyBreaking(items) {
  if (!S.notify || !('Notification' in window) || Notification.permission !== 'granted') return;
  items.filter((it) => it.tags.includes('속보') || it.tags.includes('단독')).slice(0, 3).forEach((it) => {
    const kind = it.tags.includes('속보') ? '속보' : '단독';
    const n = new Notification(`[${kind}] ${it.source}`, { body: it.title, icon: 'static/icon.svg', tag: it.id });
    n.onclick = () => { window.open(safeUrl(it.link), '_blank', 'noopener,noreferrer'); n.close(); };
  });
}

/* ───────────────────────── 화면 이동 ───────────────────────── */
function parseHash() {
  const h = decodeURIComponent(location.hash.replace(/^#\/?/, ''));
  if (h === '전체' || ALL_CATS.includes(h)) return h;
  return 'home';
}
function setView(view, { push = false } = {}) {
  if (view !== 'home' && view !== '전체' && !ALL_CATS.includes(view)) view = 'home';
  const changed = view !== state.view || state.cluster;
  state.view = view;
  state.cluster = null;
  state.tab = 'list';
  state.limit = 100;
  state.q = '';
  state.expanded.clear();
  $('#search').value = '';
  if (push) {
    const url = view === 'home' ? location.pathname + location.search : '#' + encodeURIComponent(view);
    if (url !== location.pathname + location.search + location.hash) history.pushState(null, '', url);
  }
  render();
  revealChip();
  if (changed) window.scrollTo({ top: 0 });
  if (state.mode === 'server' && state.ai.available) runBrief({ cachedOnly: true });
}
function openCluster(h) {
  if (!h) return;
  if (state.view === 'home') {
    state.view = '전체';
    history.pushState(null, '', '#' + encodeURIComponent('전체'));
  }
  state.cluster = { ids: h.ids, title: h.title };
  state.limit = 100;
  state.tab = 'list';
  render();
  window.scrollTo({ top: 0 });
}

function markVisited(id) {
  if (!id) return;
  state.visited.add(id);
  writeLS('nr.visited', JSON.stringify(Array.from(state.visited).slice(-3000)));
  $$(`.news[data-id="${CSS.escape(id)}"]`).forEach((row) => {
    row.classList.add('visited');
    const dot = $('.new-dot', row);
    if (dot) dot.remove();
  });
}

/* ───────────────────────── 이벤트 연결 ───────────────────────── */
function bindEvents() {
  // 분류 고르기 (왼쪽 목록 · 위쪽 분류 줄 · 첫 화면 '더 보기' · 로고)
  document.addEventListener('click', (e) => {
    const b = e.target.closest('button[data-view], a[data-view]');
    if (!b || e.metaKey || e.ctrlKey || e.shiftKey) return;
    e.preventDefault();
    setView(b.dataset.view, { push: true });
  });

  // 기사 목록 (가운데 전체)
  const onNewsClick = (e) => {
    const sib = e.target.closest('.sibs a');
    if (sib) { markVisited(sib.dataset.id); return; }
    const row = e.target.closest('.news');
    if (!row) return;
    const id = row.dataset.id;
    const act = e.target.closest('[data-act]');
    if (act) {
      e.preventDefault();
      const it = state.items.get(id);
      if (act.dataset.act === 'speak' && it) Speech.speak([{ text: `${it.source}. ${it.title}` }], { label: it.title });
      else if (act.dataset.act === 'ai') openAnalysis(id);
      else if (act.dataset.act === 'sibs') {
        if (state.expanded.has(id)) state.expanded.delete(id); else state.expanded.add(id);
        if (state.view === 'home' && !state.cluster) renderDigest(); else renderList();
      }
      return;
    }
    if (e.target.closest('.news-title')) markVisited(id);
  };
  $('#main').addEventListener('click', onNewsClick);
  $('#main').addEventListener('auxclick', (e) => {
    const sib = e.target.closest('.sibs a');
    if (sib) { markVisited(sib.dataset.id); return; }
    const row = e.target.closest('.news');
    if (row && e.target.closest('.news-title')) markVisited(row.dataset.id);
  });

  // 주요 뉴스 (오른쪽 · 첫 화면 위쪽)
  const onHot = (e) => {
    const b = e.target.closest('.hot-count');
    if (b) { openCluster(state.hot[Number(b.dataset.hot)]); return; }
    const a = e.target.closest('a[data-id]');
    if (a) markVisited(a.dataset.id);
  };
  $('#hot-list').addEventListener('click', onHot);
  $('#home-hot-list').addEventListener('click', onHot);

  $('#cluster-banner').addEventListener('click', (e) => {
    if (e.target.id === 'cluster-clear') { state.cluster = null; render(); }
  });

  // 탭 (모아본 뉴스 / 네이버 검색)
  $('#tabs').addEventListener('click', (e) => {
    const t = e.target.closest('.tab');
    if (!t || t.dataset.tab === state.tab) return;
    state.tab = t.dataset.tab;
    renderView();
    if (state.tab === 'naver') loadNaver(state.view);
  });
  $('#naver-card').addEventListener('click', (e) => {
    if (e.target.closest('[data-act="naver-retry"]')) loadNaver(state.view);
  });

  let searchT;
  $('#search').addEventListener('input', (e) => {
    clearTimeout(searchT);
    searchT = setTimeout(async () => {
      state.q = e.target.value.trim();
      state.limit = 100;
      if (state.q && state.mode === 'site') await ensureDesc(); // 기사 첫 문장까지 찾기
      renderList();
    }, 150);
  });
  $('#sort').addEventListener('change', (e) => { S[sortKey()] = e.target.value; saveSettings(); state.limit = 100; renderList(); });
  $('#more').addEventListener('click', () => { state.limit += 100; renderList(); });

  $('#btn-refresh').addEventListener('click', manualRefresh);
  $('#btn-listen').addEventListener('click', listenHeadlines);
  $('#btn-settings').addEventListener('click', () => openSettings());
  $('#player-stop').addEventListener('click', () => Speech.stop());
  $('#backdrop').addEventListener('click', closeDrawers);
  $$('[data-close]').forEach((b) => b.addEventListener('click', closeDrawers));

  // AI 카드
  $('#ai-brief-btn').addEventListener('click', () => runBrief({ force: $('#ai-brief-btn').dataset.force === '1' }));
  $('#ai-hours').addEventListener('change', () => {
    S.hours = Number($('#ai-hours').value);
    saveSettings();
    $('#ai-brief-btn').dataset.force = '';
    runBrief({ cachedOnly: true });
  });
  $('#ai-more').addEventListener('click', () => { $('#ai-body').classList.remove('collapsed'); $('#ai-more').hidden = true; });
  $('#ai-speak').addEventListener('click', () => {
    if (!brief.text) return;
    $('#ai-stop').hidden = false;
    Speech.speak([{ text: brief.text }], { label: 'AI 브리핑 듣는 중' });
  });
  $('#ai-stop').addEventListener('click', () => Speech.stop());
  $('#ai-copy').addEventListener('click', async () => {
    const plain = brief.text.replace(/\[(\d{1,3}(?:\s*[,，·]\s*\d{1,3})*)\]/g, '').replace(/\*\*/g, '');
    try { await navigator.clipboard.writeText(plain); toast('브리핑을 복사했어요.'); } catch { toast('복사하지 못했어요.'); }
  });
  $('#ai-setup-btn').addEventListener('click', () => openSettings('#key-input'));
  $('#ask-form').addEventListener('submit', (e) => {
    e.preventDefault();
    const q = $('#ask-input').value.trim();
    if (q) runAsk(q);
  });

  // 기사 해설 패널
  $('#an-retry').addEventListener('click', () => { if (analysisItem) openAnalysis(analysisItem.id, true); });
  $('#an-speak').addEventListener('click', () => { if (analysis.text) Speech.speak([{ text: analysis.text }], { label: 'AI 해설 듣는 중' }); });
  $('#an-body').addEventListener('click', (e) => { if (e.target.id === 'an-setup') openSettings('#key-input'); });
  $('#an-open').addEventListener('click', () => { if (analysisItem) markVisited(analysisItem.id); });
  $('#an-title').addEventListener('click', () => { if (analysisItem) markVisited(analysisItem.id); });

  document.addEventListener('keydown', (e) => {
    const typing = /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement.tagName);
    if (e.key === 'Escape') { closeDrawers(); Speech.stop(); if (typing) document.activeElement.blur(); return; }
    if (typing || e.metaKey || e.ctrlKey || e.altKey) return;
    if (e.key === '/') {
      e.preventDefault();
      if (state.view === 'home') setView('전체', { push: true });
      $('#search').focus();
    } else if (e.key === 'r' || e.key === 'R') manualRefresh();
    else if (e.key === 'h' || e.key === 'H') setView('home', { push: true });
  });

  window.addEventListener('popstate', () => setView(parseHash()));
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) { writeLS('nr.lastVisit', String(nowSec())); return; }
    state.unseenWhileHidden = 0;
    document.title = BASE_TITLE;
    if (state.loaded) (state.mode === 'server' ? pollServer() : checkSite()); // 다시 보면 바로 확인
  });
  window.addEventListener('pagehide', () => writeLS('nr.lastVisit', String(nowSec())));
}

/* ───────────────────────── 시작 ───────────────────────── */
async function init() {
  tickClock();
  setInterval(tickClock, 1000);
  setInterval(updateSync, 15000);
  state.mode = await detectMode();
  document.body.dataset.mode = state.mode;
  state.view = parseHash();
  $('#ai-hours').value = String(S.hours);
  $('#site-addr').textContent = location.host + location.pathname.replace(/index\.html$/, '');
  if (state.mode === 'site') $('#btn-refresh').title = '사이트에 올라온 최신 뉴스 다시 불러오기 (R)';
  bindEvents();
  bindSettings();
  setupCatDnD();
  render();
  if (!Speech.supported) $('#btn-listen').hidden = true;
  else {
    Speech.loadVoices();
    speechSynthesis.onvoiceschanged = () => Speech.loadVoices();
  }

  if (state.mode === 'server') {
    try { applyAiStatus(await (await fetch('api/ai/status')).json()); } catch { applyAiStatus(null); }
    await loadNews({ full: true });
    // 서버가 막 켜져 아직 모으는 중이면 잠깐 뒤 다시
    for (let i = 0; i < 10 && (state.refreshing || !state.sorted.length); i++) {
      await sleep(2000);
      await loadNews({ full: true });
    }
    runBrief({ cachedOnly: true });
  } else {
    const meta = await fetchMeta();
    await loadNews();
    if (S.showDesc) { await ensureDesc(); renderView(); }
    await loadBrief(!!(meta && meta.brief_at));
  }
  revealChip();
  setupPolling();
  if (location.hash === '#settings') openSettings();
}

init();
