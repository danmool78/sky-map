# 유튜브 우주 수집기: 주제 검색으로 채널을 모으고, 채널마다 최근 댓글 작성자를 모아
# 같은 사람이 댓글을 다는 채널끼리 잇는다 (구독 목록은 대부분 비공개라 댓글로 잰다).
# 쓰는 한도: 검색 100단위 × 검색어 수 + 채널 정보 1/50개 + 댓글 1/100개.
# 사용: YOUTUBE_API_KEY=… python3 collect.py out.json
import json, os, sys, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from itertools import combinations

KEY = os.environ['YOUTUBE_API_KEY']
API = 'https://youtube.googleapis.com/youtube/v3/'
QUERIES = ['설교', '찬양', '성경 공부', '말씀 묵상', '큐티', 'CCM', '예배 실황', '기독교', '목사 설교', '성경 통독', '워십', '간증']
PAGES = 3            # 채널마다 댓글 100개씩 몇 쪽
MIN_SUBS = 2000      # 너무 작은 채널은 댓글이 적어 잇는 선이 안 생긴다
MIN_SHARE = 2        # 두 채널에 함께 댓글 단 사람이 이만큼은 있어야 선
used = 0

def get(m, **q):
    global used
    q['key'] = KEY
    u = API + m + '?' + urllib.parse.urlencode(q)
    for t in range(4):
        try:
            with urllib.request.urlopen(u, timeout=30) as r:
                used += {'search': 100}.get(m, 1)
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (403, 404):   # 댓글 막힘·채널 없음
                body = e.read().decode()[:200]
                if 'quota' in body.lower(): sys.exit('한도 초과: ' + body)
                return {}
            time.sleep(2 ** t)
        except Exception:
            time.sleep(2 ** t)
    return {}

# 1. 검색으로 채널 모으기
found = {}
for q in QUERIES:
    d = get('search', part='snippet', q=q, type='channel', maxResults=50, regionCode='KR', relevanceLanguage='ko')
    for it in d.get('items', []):
        found.setdefault(it['snippet']['channelId'], q)
    print(q, len(found), file=sys.stderr)

# 2. 채널 정보
ch = {}
ids = list(found)
for i in range(0, len(ids), 50):
    d = get('channels', part='snippet,statistics', id=','.join(ids[i:i + 50]), maxResults=50)
    for it in d.get('items', []):
        s, st = it['snippet'], it.get('statistics', {})
        if s['title'].endswith(' - Topic'): continue   # 자동 생성 음악 채널은 댓글이 없다
        subs = int(st.get('subscriberCount', 0) or 0)
        if subs < MIN_SUBS: continue
        ch[it['id']] = dict(id=it['id'], t=s['title'], h=s.get('customUrl', ''), d=(s.get('description') or '')[:140].replace('\n', ' '),
                            img=s['thumbnails'].get('default', {}).get('url', ''), subs=subs, views=int(st.get('viewCount', 0) or 0),
                            vids=int(st.get('videoCount', 0) or 0), q=found[it['id']])
print('채널', len(ch), file=sys.stderr)

# 3. 채널마다 최근 댓글 작성자
def authors(cid):
    a, tok, last = set(), None, ''
    for p in range(PAGES):
        q = dict(part='snippet', allThreadsRelatedToChannelId=cid, maxResults=100, textFormat='plainText')
        if tok: q['pageToken'] = tok
        d = get('commentThreads', **q)
        for it in d.get('items', []):
            sn = it['snippet']['topLevelComment']['snippet']
            v = sn.get('authorChannelId', {}).get('value')
            if v and v != cid: a.add(v)
            last = sn.get('publishedAt', last)
        tok = d.get('nextPageToken')
        if not tok: break
    return cid, a, last

aud = {}
with ThreadPoolExecutor(8) as ex:
    for k, (cid, a, last) in enumerate(ex.map(authors, list(ch))):
        aud[cid] = a; ch[cid]['cm'] = len(a); ch[cid]['last'] = last[:10]
        if k % 25 == 0: print('댓글', k, len(ch), file=sys.stderr)

# 4. 함께 댓글 단 사람 수로 선 (사람 → 채널 목록으로 뒤집어 센다)
keep = [c for c in ch if ch[c]['cm'] >= 5]
idx = {c: i for i, c in enumerate(keep)}
by = {}
for c in keep:
    for a in aud[c]: by.setdefault(a, []).append(idx[c])
pair = {}
multi = 0
for a, lst in by.items():
    if len(lst) < 2: continue
    multi += 1
    for x, y in combinations(sorted(lst), 2): pair[(x, y)] = pair.get((x, y), 0) + 1
edges = [[x, y, w] for (x, y), w in pair.items() if w >= MIN_SHARE]
nodes = [[ch[c]['id'], ch[c]['t'], ch[c]['subs'], ch[c]['cm'], ch[c]['d'], ch[c]['h'], ch[c]['img'], ch[c]['views'], ch[c]['vids'], ch[c]['q'], ch[c]['last']] for c in keep]
out = dict(kind='youtube', topic='한국 설교·찬양·성경 채널', at=time.strftime('%Y-%m-%d'), queries=QUERIES,
           people=len(by), multi=multi, nodes=nodes, edges=edges)
json.dump(out, open(sys.argv[1], 'w'), ensure_ascii=False, separators=(',', ':'))
print('채널', len(nodes), '선', len(edges), '댓글 단 사람', len(by), '두 채널 이상', multi, '쓴 한도', used, file=sys.stderr)
