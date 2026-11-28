# 2단계 시험: 큰 채널 30개의 댓글 작성자 중 두 채널 이상에 단 사람 → 공개 구독 목록 비율과 새로 찾은 채널
import json, os, sys, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
K = os.environ['YOUTUBE_API_KEY']; used = 0
def get(m, **q):
    global used; q['key'] = K
    try:
        with urllib.request.urlopen('https://youtube.googleapis.com/youtube/v3/' + m + '?' + urllib.parse.urlencode(q), timeout=30) as r: used += 1; return json.load(r)
    except urllib.error.HTTPError as e: used += 1; return {'_err': e.code, '_why': e.read().decode()[:160]}
d = json.load(open('yt.json')); N = d['nodes']; have = {n[0] for n in N}
deg = {}
for a, b, w in d['edges']: deg[a] = deg.get(a, 0) + w; deg[b] = deg.get(b, 0) + w
top = sorted(deg, key=lambda i: -deg[i])[:30]
def authors(i):
    s = set(); tok = None
    for p in range(3):
        q = dict(part='snippet', allThreadsRelatedToChannelId=N[i][0], maxResults=100)
        if tok: q['pageToken'] = tok
        r = get('commentThreads', **q)
        for it in r.get('items', []):
            v = it['snippet']['topLevelComment']['snippet'].get('authorChannelId', {}).get('value')
            if v: s.add(v)
        tok = r.get('nextPageToken')
        if not tok: break
    return s
cnt = {}
with ThreadPoolExecutor(8) as ex:
    for s in ex.map(authors, top):
        for a in s: cnt[a] = cnt.get(a, 0) + 1
fans = [a for a, c in cnt.items() if c >= 2]
print('열성 시청자(2채널+)', len(fans), file=sys.stderr)
sample = fans[:150]
def subs(a):
    r = get('subscriptions', part='snippet', channelId=a, maxResults=50)
    if '_err' in r: return a, None
    return a, [(it['snippet']['resourceId']['channelId'], it['snippet']['title']) for it in r.get('items', [])]
pub = 0; found = {}
with ThreadPoolExecutor(8) as ex:
    for a, l in ex.map(subs, sample):
        if l is None: continue
        pub += 1
        for cid, t in l:
            if cid in have: continue
            found.setdefault(cid, [t, 0]); found[cid][1] += 1
print('공개 구독', pub, '/', len(sample), '새 채널', len(found), '3명 이상이 구독', sum(1 for v in found.values() if v[1] >= 3), '쓴 한도', used, file=sys.stderr)
for cid, (t, c) in sorted(found.items(), key=lambda x: -x[1][1])[:30]: print(c, t)
