# 주제 하나로 유튜브 우주를 그린다 (주제와 상관없이 쓰는 일반판).
#  1단계: 검색어로 채널을 모으고 채널마다 최근 댓글 작성자를 모은다.
#  2단계: 1단계 채널 둘 이상에 댓글 단 '열성 시청자'의 공개 구독 목록을 따라 새 채널을 찾고,
#         그 채널 댓글 작성자 중 1단계에도 댓글 단 사람의 비율(겹침 비율)로 거른다.
#         낱말로 거르지 않으니 어떤 주제든 쓸 수 있고, 누구와도 조금씩 겹치는 큰 방송사 채널은 비율이 낮아 빠진다.
#  잇기: 두 채널 모두에 댓글 단 사람 수(MIN_SHARE 이상)가 선의 굵기.
# 사용: YOUTUBE_API_KEY=… python3 youtube/universe.py youtube/topics/theway.json youtube/theway.json
# 댓글 작성자 목록은 캐시(youtube/cache/, 저장소에 올리지 않음)에만 두고 결과 파일에는 숫자만 싣는다.
import json, os, sys, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from itertools import combinations

KEY = os.environ['YOUTUBE_API_KEY']
API = 'https://youtube.googleapis.com/youtube/v3/'
HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, 'cache')
os.makedirs(CACHE, exist_ok=True)
COST = {'search': 100}
used = 0

T = json.load(open(sys.argv[1]))
OUT = sys.argv[2]
P = dict(pages=3, minSubs=2000, minShare=2, fans=1500, fanMin=3, cand=250, minRel=0.04, minRelShared=4, region='KR', lang='ko')
P.update(T.get('params', {}))
log = lambda *a: print(*a, file=sys.stderr, flush=True)

def get(m, **q):
    global used
    q['key'] = KEY
    u = API + m + '?' + urllib.parse.urlencode(q)
    for t in range(4):
        try:
            with urllib.request.urlopen(u, timeout=30) as r:
                used += COST.get(m, 1); return json.load(r)
        except urllib.error.HTTPError as e:
            used += COST.get(m, 1)
            body = e.read().decode()[:300]
            if 'quotaExceeded' in body or 'dailyLimit' in body: sys.exit('한도 초과 — 내일 다시 돌리면 캐시에서 이어 간다')
            if e.code in (400, 403, 404): return {}   # 댓글 막힘·구독 비공개·채널 없음
            time.sleep(2 ** t)
        except Exception:
            time.sleep(2 ** t)
    return {}

def cached(name, fn):
    f = os.path.join(CACHE, name + '.json')
    if os.path.exists(f): return json.load(open(f))
    v = fn(); json.dump(v, open(f, 'w')); return v

# ---- 채널 정보 (50개씩) ----
def info(ids):
    out = {}
    need = [c for c in ids if not os.path.exists(os.path.join(CACHE, 'ch-' + c + '.json'))]
    for i in range(0, len(need), 50):
        d = get('channels', part='snippet,statistics,contentDetails', id=','.join(need[i:i + 50]), maxResults=50)
        got = set()
        for it in d.get('items', []):
            s, st = it['snippet'], it.get('statistics', {})
            v = dict(id=it['id'], t=s['title'], h=s.get('customUrl', ''), d=(s.get('description') or '')[:200].replace('\n', ' '),
                     img=s['thumbnails'].get('default', {}).get('url', ''), subs=int(st.get('subscriberCount', 0) or 0),
                     views=int(st.get('viewCount', 0) or 0), vids=int(st.get('videoCount', 0) or 0),
                     up=it.get('contentDetails', {}).get('relatedPlaylists', {}).get('uploads', ''), country=s.get('country', ''))
            json.dump(v, open(os.path.join(CACHE, 'ch-' + it['id'] + '.json'), 'w')); got.add(it['id'])
        for c in need[i:i + 50]:
            if c not in got: json.dump(None, open(os.path.join(CACHE, 'ch-' + c + '.json'), 'w'))
    for c in ids:
        v = json.load(open(os.path.join(CACHE, 'ch-' + c + '.json')))
        if v: out[c] = v
    return out

def ok(v): return v['subs'] >= P['minSubs'] and not v['t'].endswith(' - Topic')

# ---- 댓글 작성자 (채널 전체 댓글, 100개씩) ----
def authors(cid):
    def run():
        a, tok, last = set(), None, ''
        for p in range(P['pages']):
            q = dict(part='snippet', allThreadsRelatedToChannelId=cid, maxResults=100, textFormat='plainText')
            if tok: q['pageToken'] = tok
            d = get('commentThreads', **q)
            for it in d.get('items', []):
                sn = it['snippet']['topLevelComment']['snippet']
                v = sn.get('authorChannelId', {}).get('value')
                if v and v != cid: a.add(v)
                last = max(last, sn.get('publishedAt', ''))
            tok = d.get('nextPageToken')
            if not tok: break
        return dict(a=sorted(a), last=last[:10])
    return cid, cached('cm-' + cid, run)

def many(fn, xs, label):
    res = {}
    with ThreadPoolExecutor(8) as ex:
        for k, (x, v) in enumerate(ex.map(fn, xs)):
            res[x] = v
            if k % 50 == 0: log(label, k, '/', len(xs), '한도', used)
    return res

# ---- 최근 영상 제목 (추천 근거) ----
def recent(c):
    up = CH[c].get('up')
    if not up: return c, []
    return c, cached('vid-' + c, lambda: [it['snippet']['title'] for it in get('playlistItems', part='snippet', playlistId=up, maxResults=5).get('items', [])])

# ===== 1단계 =====
found = {}
for q in T['queries']:
    d = cached('q-' + P['region'] + '-' + q.replace('/', '_'), lambda: get('search', part='snippet', q=q, type='channel', maxResults=50, regionCode=P['region'], relevanceLanguage=P['lang']))
    for it in d.get('items', []): found.setdefault(it['snippet']['channelId'], q)
    log('검색', q, len(found), '한도', used)
CH = info(list(found))
s1 = [c for c in found if c in CH and ok(CH[c])]
CM = many(authors, s1, '1단계 댓글')
s1 = [c for c in s1 if len(CM[c]['a']) >= 5]
log('1단계 채널', len(s1))

# ===== 2단계 =====
core = {}
for c in s1:
    for a in CM[c]['a']: core[a] = core.get(a, 0) + 1
fans = sorted([a for a, k in core.items() if k >= 2], key=lambda a: -core[a])[:P['fans']]
log('열성 시청자', len(fans))
def subs(a):
    return a, cached('sub-' + a, lambda: [it['snippet']['resourceId']['channelId'] for it in get('subscriptions', part='snippet', channelId=a, maxResults=50).get('items', [])])
SUB = many(subs, fans, '공개 구독')
pub = sum(1 for a in fans if SUB[a])
cnt = {}
for a in fans:
    for c in SUB[a]:
        if c not in found: cnt[c] = cnt.get(c, 0) + 1
cand = sorted([c for c, k in cnt.items() if k >= P['fanMin']], key=lambda c: -cnt[c])
CH.update(info(cand))
cand = [c for c in cand if c in CH and ok(CH[c])][:P['cand']]
log('2단계 후보', len(cand), '(공개 구독', pub, '/', len(fans), ')')
CM.update(many(authors, cand, '2단계 댓글'))
coreSet = set(core)
s2, dropped = [], []
for c in cand:
    a = CM[c]['a']
    if len(a) < 5: continue
    sh = sum(1 for x in a if x in coreSet)
    CH[c]['rel'] = round(sh / len(a), 3); CH[c]['fans'] = cnt[c]
    (s2 if CH[c]['rel'] >= P['minRel'] and sh >= P['minRelShared'] else dropped).append(c)
log('2단계 남김', len(s2), '뺌', len(dropped))
for c in s1: CH[c]['rel'] = 1.0; CH[c]['fans'] = 0

# ===== 잇기 =====
keep = s1 + s2
VID = many(recent, keep, '최근 영상')
idx = {c: i for i, c in enumerate(keep)}
by = {}
for c in keep:
    for a in CM[c]['a']: by.setdefault(a, []).append(idx[c])
pair, multi = {}, 0
for a, lst in by.items():
    if len(lst) < 2: continue
    multi += 1
    for x, y in combinations(sorted(lst), 2): pair[(x, y)] = pair.get((x, y), 0) + 1
edges = [[x, y, w] for (x, y), w in pair.items() if w >= P['minShare']]
st = lambda c: 1 if c in s1 else 2
nodes = [[CH[c]['id'], CH[c]['t'], CH[c]['subs'], len(CM[c]['a']), CH[c]['d'][:140], CH[c]['h'], CH[c]['img'], CH[c]['views'], CH[c]['vids'],
          found.get(c, ''), CM[c]['last'], st(c), CH[c]['rel'], CH[c]['fans'], VID.get(c, [])] for c in keep]
drop = [[CH[c]['t'], CH[c]['subs'], CH[c]['rel']] for c in sorted(dropped, key=lambda c: -cnt[c])[:40]]
out = dict(kind='youtube', topic=T['name'], about=T.get('about', ''), at=time.strftime('%Y-%m-%d'), queries=T['queries'],
           people=len(by), multi=multi, fans=len(fans), fansPublic=pub, dropped=drop, nodes=nodes, edges=edges)
json.dump(out, open(OUT, 'w'), ensure_ascii=False, separators=(',', ':'))
log('채널', len(nodes), '(1단계', len(s1), '· 2단계', len(s2), ') 선', len(edges), '쓴 한도', used)
