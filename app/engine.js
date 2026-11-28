// 검색어 하나로 유튜브 우주를 만드는 엔진 (브라우저에서 돈다 — 키는 중계 서버 /api 에만).
//  0. 핵심어와 유튜브 자동완성으로 검색어를 넓힌다 (AI 없이 — 돈이 들지 않게)
//  1. 검색어로 채널을 찾고, 채널마다 최근 댓글 작성자를 모은다
//  2. 두 채널 이상에 댓글 단 '열성 시청자'의 공개 구독을 따라 넓히고, 겹침 비율로 거른다
//  3. 같은 사람이 댓글 단 채널끼리 잇는다
//  4. 예상 효과 = 닿는 사람 × 맞는 정도 × 새로움 × 활동, 정치 분류는 주의
//  5. 채널마다 맞춘 영상·방법·추적 주소 (제안문 글은 화면이 보내는 사람 이름으로 만든다)
// 만든 결과는 화면이 그리는 꼴 그대로(nodes 배열) — youtube/*.py 와 같은 규칙.
export const P = {
  queries: 5,        // 검색은 한 번에 100단위라 가장 비싸다
  pages: 2,          // 채널마다 댓글 100개씩 몇 쪽
  minSubs: 1000, minShare: 2,
  stage1: 70,        // 1단계에서 댓글을 읽을 채널 수
  fans: 300, fanMin: 3, cand: 50, minRel: .04, minRelShared: 3,
  region: 'KR', lang: 'ko',
};

const yt = async (m, q) => {
  const r = await fetch('/api/yt/' + m + '?' + new URLSearchParams(q));
  const d = await r.json().catch(() => ({}));
  if (r.status === 429) throw new Error(d.error || '유튜브 한도 초과');
  return d;
};
async function pool(list, n, fn) { let i = 0; await Promise.all(Array.from({ length: n }, async () => { while (i < list.length) { const k = i++; try { await fn(list[k], k); } catch (e) { if (/한도/.test(e.message)) throw e; } } })); }
const median = (a) => { if (!a.length) return 0; const s = a.slice().sort((x, y) => x - y), h = s.length >> 1; return s.length % 2 ? s[h] : (s[h - 1] + s[h]) / 2; };

/* 0. 상품 → 재료 (AI 없이 — 돈이 들지 않게)
   검색어: 사용자가 준 핵심어 + 유튜브 자동완성(사람들이 실제로 치는 말)으로 넓힌다
   주제 낱말: 1단계 채널들의 이름·소개에 자주 나오는 낱말(뒤에서 tokens로)과 검색어 낱말 */
const STOP = new Set('채널 구독 영상 유튜브 youtube 좋아요 알림 설정 문의 이메일 email 함께 우리 여러분 모든 그리고 있는 하는 합니다 입니다 됩니다 대한 위한 통해 이야기 오늘 매일 정보 공유 소개 운영 콘텐츠 www com http https 감사 많은 부탁 드립니다 kr net instagram blog 제휴 비즈니스 business contact 협업 있습니다 안녕하세요 위해 얼마나 가장 아니라 제공 쉽고 대한민국 다양한 공식 이상 알아야 쉽게 진짜 지금 바로 모두 누구나 여러 이제 정말 항상 그냥 the and for you with'.split(' '));
export function words(t) {
  return (String(t).toLowerCase().match(/[가-힣]{2,}|[a-z][a-z0-9]{2,}/g) || [])
    .map((w) => w.replace(/(에서|으로|에게|까지|부터|이라|하는|하고|입니다|합니다|들의|들이|들을|에|의|을|를|은|는|이|가|와|과|도|로|들)$/, ''))
    .filter((w) => w.length >= 2 && !STOP.has(w) && !/(니다|세요|어요|아요|해요|적인|스러운|[한운린은던는될할])$/.test(w));
}
const suggest = async (q) => { try { const r = await fetch('/api/suggest?' + new URLSearchParams({ q, hl: P.lang })); return (await r.json())[1] || []; } catch (e) { return []; } };
export async function plan(what, url, keys, name, offer) {
  let core = (keys || '').split(/[,·\n]/).map((x) => x.trim()).filter(Boolean);
  if (!core.length) core = [...new Set(words(what))].slice(0, 3);   // 핵심어가 없으면 설명의 앞쪽 이름씨
  const sug = [];
  for (const k of core.slice(0, 4)) (await suggest(k)).slice(1).forEach((x) => { if (!sug.includes(x)) sug.push(x); });
  // 자동완성은 '노후자금 3억'처럼 숫자·한 낱말만 다른 것이 많다 — 둘째 낱말이 서로 다른 것만, 숫자 든 것은 뺀다
  const seen = new Set(core.map((x) => x.split(' ').slice(-1)[0])), more = [];
  sug.forEach((x) => { if (/\d/.test(x)) return; const tail = x.split(' ').slice(-1)[0]; if (seen.has(tail)) return; seen.add(tail); more.push(x); });
  const queries = core.concat(more).slice(0, P.queries);
  return { name: name || core[0] || what.slice(0, 20), about: what.replace(/[.。]\s*$/, ''), offer: offer || '', queries, terms: [...new Set(core.flatMap(words).concat(queries.flatMap(words)))], core, url: url || '', autoTerms: true };
}

/* 채널 정보 (50개씩, 분류·업로드 목록 함께) */
async function info(ids, CH) {
  const need = ids.filter((c) => !CH.has(c));
  for (let i = 0; i < need.length; i += 50) {
    const d = await yt('channels', { part: 'snippet,statistics,contentDetails,topicDetails', id: need.slice(i, i + 50).join(','), maxResults: 50 });
    (d.items || []).forEach((it) => { const s = it.snippet, st = it.statistics || {};
      CH.set(it.id, { id: it.id, t: s.title, h: s.customUrl || '', d: (s.description || '').slice(0, 200).replace(/\n/g, ' '), img: (s.thumbnails.default || {}).url || '',
        subs: +st.subscriberCount || 0, views: +st.viewCount || 0, vids: +st.videoCount || 0, up: (it.contentDetails || {}).relatedPlaylists?.uploads || '',
        cats: ((it.topicDetails || {}).topicCategories || []).map((u) => u.split('/').pop()) }); });
  }
}
const okCh = (v) => v && v.subs >= P.minSubs && !/ - Topic$/.test(v.t);

async function authors(cid) {
  const a = new Set(); let tok = null, last = '';
  for (let p = 0; p < P.pages; p++) {
    const q = { part: 'snippet', allThreadsRelatedToChannelId: cid, maxResults: 100, textFormat: 'plainText' }; if (tok) q.pageToken = tok;
    const d = await yt('commentThreads', q);
    (d.items || []).forEach((it) => { const sn = it.snippet.topLevelComment.snippet, v = sn.authorChannelId?.value; if (v && v !== cid) a.add(v); if ((sn.publishedAt || '') > last) last = sn.publishedAt; });
    tok = d.nextPageToken; if (!tok) break;
  }
  return { a, last: last.slice(0, 10) };
}

/* 1~5 전부 — on(단계, 글, 중간 결과)로 진행을 알린다 */
export async function build(T, on) {
  const CH = new Map(), CM = new Map(), found = new Map();
  // 1단계
  for (const [k, q] of T.queries.entries()) {
    on('search', `채널 찾는 중 — '${q}' (${k + 1}/${T.queries.length})`);
    const d = await yt('search', { part: 'snippet', q, type: 'channel', maxResults: 50, regionCode: P.region, relevanceLanguage: P.lang });
    (d.items || []).forEach((it) => { if (!found.has(it.snippet.channelId)) found.set(it.snippet.channelId, q); });
  }
  await info([...found.keys()], CH);
  let s1 = [...found.keys()].filter((c) => okCh(CH.get(c))).sort((a, b) => CH.get(b).subs - CH.get(a).subs).slice(0, P.stage1);
  let done = 0;
  await pool(s1, 8, async (c) => { CM.set(c, await authors(c)); done++; if (done % 5 === 0) on('comments', `시청자 모으는 중 — ${done}/${s1.length}개 채널`); });
  s1 = s1.filter((c) => CM.has(c) && CM.get(c).a.size >= 5);
  if (T.autoTerms) {   // 1단계 채널 셋 이상의 이름·소개에 나온 낱말 = 이 주제의 말
    const df = new Map(); s1.forEach((c) => new Set(words(CH.get(c).t + ' ' + CH.get(c).d)).forEach((w) => df.set(w, (df.get(w) || 0) + 1)));
    const top = [...df].filter(([, k]) => k >= 3).sort((a, b) => b[1] - a[1]).slice(0, 30).map(([w]) => w);
    T.terms = [...new Set(T.terms.concat(top))];
  }
  on('stage1', `1단계 채널 ${s1.length}개`, assemble(T, CH, CM, found, s1, [], false));
  // 2단계
  const core = new Map(); s1.forEach((c) => CM.get(c).a.forEach((a) => core.set(a, (core.get(a) || 0) + 1)));
  const fans = [...core].filter(([, k]) => k >= 2).sort((a, b) => b[1] - a[1]).slice(0, P.fans).map(([a]) => a);
  const cnt = new Map(); let pub = 0; done = 0;
  await pool(fans, 8, async (a) => { const d = await yt('subscriptions', { part: 'snippet', channelId: a, maxResults: 50 }); const l = (d.items || []).map((it) => it.snippet.resourceId.channelId);
    if (l.length) pub++; l.forEach((c) => { if (!found.has(c)) cnt.set(c, (cnt.get(c) || 0) + 1); }); done++; if (done % 20 === 0) on('subs', `열성 시청자 ${fans.length}명의 구독 따라가는 중 — ${done}`); });
  let cand = [...cnt].filter(([, k]) => k >= P.fanMin).sort((a, b) => b[1] - a[1]).map(([c]) => c);
  await info(cand.slice(0, P.cand * 2), CH);
  cand = cand.filter((c) => okCh(CH.get(c))).slice(0, P.cand);
  done = 0;
  await pool(cand, 8, async (c) => { CM.set(c, await authors(c)); done++; if (done % 5 === 0) on('comments2', `넓힌 채널 확인 중 — ${done}/${cand.length}`); });
  const s2 = [];
  cand.forEach((c) => { const a = CM.get(c)?.a; if (!a || a.size < 5) return; let sh = 0; a.forEach((x) => { if (core.has(x)) sh++; });
    const v = CH.get(c); v.rel = sh / a.size; v.fans = cnt.get(c); if (v.rel >= P.minRel && sh >= P.minRelShared) s2.push(c); });
  // 4·5: 최근 영상과 점수
  const keep = s1.concat(s2); done = 0;
  await pool(keep, 8, async (c) => { const v = CH.get(c); if (!v.up) { v.rv = []; return; }
    const it = (await yt('playlistItems', { part: 'snippet,contentDetails', playlistId: v.up, maxResults: 10 })).items || [];
    const ids = it.map((x) => x.contentDetails.videoId), st = new Map();
    if (ids.length) ((await yt('videos', { part: 'statistics', id: ids.join(',') })).items || []).forEach((x) => st.set(x.id, +(x.statistics || {}).viewCount || 0));
    v.rv = it.map((x) => ({ t: x.snippet.title, at: (x.contentDetails.videoPublishedAt || '').slice(0, 10), v: st.get(x.contentDetails.videoId) || 0 }));
    done++; if (done % 10 === 0) on('score', `점수 매기는 중 — ${done}/${keep.length}`); });
  on('done', '다 그렸어요');
  return assemble(T, CH, CM, found, s1, s2, true);
}

// 정부·공공기관·기업 공식 채널: 홍보 제안을 받지 않고, 댓글이 경품 이벤트 참여자라 겹침도 믿기 어렵다
const ORG = /(부|청|처|위원회|공단|공사|재단|협회|진흥원|연구원|시청|군청|구청|도청|은행|증권|보험|그룹|전자|건설|이노텍|E&A|티비|TV공식)$|\(주\)|주식회사|공식\s*(채널|유튜브)|official|Innotek|Samsung|LG |Hyundai|SK /i;
/* 화면이 그리는 꼴로 묶기 (1단계만 끝났을 때도 미리 보여 준다) */
function assemble(T, CH, CM, found, s1, s2, full) {
  const keep = s1.concat(s2), idx = new Map(keep.map((c, i) => [c, i])), by = new Map();
  keep.forEach((c) => CM.get(c).a.forEach((a) => { let l = by.get(a); if (!l) by.set(a, l = []); l.push(idx.get(c)); }));
  const pair = new Map(); let multi = 0;
  by.forEach((l) => { if (l.length < 2) return; multi++; for (let x = 0; x < l.length; x++) for (let y = x + 1; y < l.length; y++) { const k = l[x] < l[y] ? l[x] * 1e4 + l[y] : l[y] * 1e4 + l[x]; pair.set(k, (pair.get(k) || 0) + 1); } });
  const edges = []; pair.forEach((w, k) => { if (w >= P.minShare) edges.push([Math.floor(k / 1e4), k % 1e4, w]); });
  const s1set = new Set(s1), cnt1 = new Map(); s1.forEach((c) => CM.get(c).a.forEach((a) => cnt1.set(a, (cnt1.get(a) || 0) + 1)));
  const terms = T.terms.map((t) => t.toLowerCase()), has = (t) => terms.some((w) => t.toLowerCase().includes(w));
  const S = new Map();
  if (full) {
    keep.forEach((c) => { const v = CH.get(c), a = CM.get(c).a, own = s1set.has(c) ? 1 : 0;
      let au = 0; a.forEach((x) => { if ((cnt1.get(x) || 0) - own >= 1) au++; }); const aud = au / Math.max(1, a.size);
      const texts = (v.rv || []).map((x) => x.t).concat([v.d]), con = texts.filter(has).length / Math.max(1, texts.length);
      // 맞는 정도는 곱셈: 내용이 주제와 안 맞으면 시청자가 겹쳐도 낮다 (경품 이벤트 댓글러가 기관·기업 채널을 돌며 겹침을 부풀렸다)
      const org = ORG.test(v.t), fit = Math.sqrt(Math.min(1, aud / .3)) * (.15 + .85 * con) * (org ? .3 : 1), reach = Math.min(median((v.rv || []).map((x) => x.v).filter(Boolean)), v.subs * 5 + 1000);   // 광고로 부푼 조회수(구독 3만에 조회 120만)는 구독의 5배까지만
      const last = (v.rv || []).reduce((m, x) => x.at > m ? x.at : m, ''), days = last ? (Date.now() - Date.parse(last)) / 864e5 : 9999;
      const act = days <= 60 ? 1 : days <= 365 ? .2 + .8 * (365 - days) / 305 : .1;
      const flag = [...new Set(v.cats.map((t) => ({ Politics: '정치', Military: '군사' }[t])).filter(Boolean))]; if (org) flag.push('기관·기업');
      S.set(c, { reach: Math.round(reach), aud: +aud.toFixed(3), con: +con.toFixed(2), fit: +fit.toFixed(3), last, act: +act.toFixed(2), flag, cats: v.cats.slice(0, 4), base: reach * fit * act * (flag.length ? .2 : 1) * (con ? 1 : .2) }); });   // 주의 채널·내용이 하나도 안 맞는 채널은 지도에만, 추천 위쪽에는 오르지 않게
    const seen = new Set(), left = new Set(keep); let rank = 0;
    while (left.size) { let b = null, bv = -1;
      left.forEach((c) => { const a = CM.get(c).a; let nw = 0; a.forEach((x) => { if (!seen.has(x)) nw++; }); const nov = nw / Math.max(1, a.size); S.get(c).nov = nov; const val = S.get(c).base * nov; if (val > bv) { bv = val; b = c; } });
      const s = S.get(b); s.rank = ++rank; s.ex = Math.round(bv); s.nov = +s.nov.toFixed(2); CM.get(b).a.forEach((x) => seen.add(x)); left.delete(b); }
  }
  const purl = T.url ? T.url.replace(/\/$/, '') + (T.url.includes('?') ? '&' : '/?') + 'from={from}' : '';
  const nodes = keep.map((c) => { const v = CH.get(c), st = s1set.has(c) ? 1 : 2, s = S.get(c);
    const n = [v.id, v.t, v.subs, CM.get(c).a.size, v.d.slice(0, 140), v.h, v.img, v.views, v.vids, found.get(c) || '', CM.get(c).last, st, st === 1 ? 1 : +(v.rel || 0).toFixed(3), v.fans || 0, (v.rv || []).map((x) => x.t).slice(0, 5)];
    if (s) { delete s.base; n.push(s); n.push(propose(T, v, s, purl)); }
    return n; });
  return { kind: 'youtube', topic: T.name, at: new Date().toISOString().slice(0, 10), queries: T.queries, people: by.size, multi, nodes, edges,
    product: { name: T.name, url: purl, about: T.about, offer: T.offer }, terms: T.terms, partial: !full };
}

/* 5. 제안 재료: 주제 낱말이 가장 많이 든 최근 영상(같으면 조회수), 방법, 추적 표시 */
function propose(T, v, s, purl) {
  const h = (v.h || '').replace(/^@/, ''), fr = /^[A-Za-z0-9._-]+$/.test(h) ? h : 'yt-' + v.id.slice(-8);
  const terms = T.terms.map((t) => t.toLowerCase());
  const scored = (v.rv || []).map((x) => ({ x, hit: terms.filter((w) => x.t.toLowerCase().includes(w)) })).sort((a, b) => b.hit.length - a.hit.length || b.x.v - a.x.v);
  const url = purl ? purl.replace('{from}', fr) : '';
  const items = scored.filter((o) => o.hit.length).slice(0, 3).map((o) => ({ title: T.name, sub: '', group: '', where: '', url, fit: o.hit.length, hit: o.hit, video: o.x.t }));
  if (!items.length && scored.length) items.push({ title: T.name, group: '', where: '', url, fit: 0, hit: [], video: scored.sort((a, b) => b.x.v - a.x.v)[0].x.t });
  const m = s.act < .3 ? 'hold' : s.flag.length ? 'caution' : v.subs >= 100000 ? 'feature' : v.subs < 30000 ? 'collab' : 'resource';
  return { items, method: m, frm: fr };
}
