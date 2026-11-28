# 예상 효과 점수: 이 채널에 알리면 관심 있는 새 사람에게 얼마나 닿을까.
#   예상 효과 = 닿는 사람 × 맞는 정도 × 새로움 × 활동
#   - 닿는 사람: 최근 영상 10편 조회수의 중앙값 (구독자 수보다 지금의 힘을 잘 보여 준다)
#   - 맞는 정도 = 0.6 × 시청자 맞음 + 0.4 × 내용 맞음
#       시청자 맞음: 댓글 단 사람 중 (자기 말고) 1단계 채널에도 댓글 단 비율, 30%면 가득(1)
#       내용 맞음: 최근 영상 제목·채널 소개 중 주제 낱말(topics/*.json의 terms)이 든 비율
#   - 새로움: 점수 높은 채널부터 차례로 고르며, 앞서 고른 채널에서 이미 만난 시청자를 뺀 몫 (같은 사람에게 거듭 알리지 않게)
#   - 활동: 마지막 영상이 두 달 안이면 1, 1년까지 0.2로 줄고 그 뒤는 0.1 — 쉬는 채널은 옛 영상 조회수가 높아도 지금 제안할 수 없다
#   - 주의: 유튜브 채널 분류(topicDetails)에 정치·사회가 있으면 표시 — 앱의 인상에 흠이 될 수 있다
# 사용: YOUTUBE_API_KEY=… python3 youtube/score.py youtube/topics/theway.json youtube/theway.json
import json, os, statistics, sys, time, urllib.parse, urllib.request

KEY = os.environ['YOUTUBE_API_KEY']
API = 'https://youtube.googleapis.com/youtube/v3/'
CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cache')
used = 0
T = json.load(open(sys.argv[1])); F = sys.argv[2]
D = json.load(open(F)); N = D['nodes']
TERMS = [t.lower() for t in T.get('terms', [])]
RISK = {'Politics': '정치', 'Military': '군사'}   # 사회(Society)는 종교 채널에 거의 다 붙어 있어 뺐다
log = lambda *a: print(*a, file=sys.stderr, flush=True)

def get(m, **q):
    global used
    q['key'] = KEY
    for t in range(4):
        try:
            with urllib.request.urlopen(API + m + '?' + urllib.parse.urlencode(q), timeout=30) as r: used += 1; return json.load(r)
        except urllib.error.HTTPError as e:
            used += 1
            if 'quotaExceeded' in e.read().decode(): sys.exit('한도 초과')
            if e.code in (400, 403, 404): return {}
            time.sleep(2 ** t)
        except Exception: time.sleep(2 ** t)
    return {}

def cached(name, fn):
    f = os.path.join(CACHE, name + '.json')
    if os.path.exists(f): return json.load(open(f))
    v = fn(); json.dump(v, open(f, 'w')); return v

ids = [n[0] for n in N]
# 채널 분류 (50개씩)
def topics():
    out = {}
    for i in range(0, len(ids), 50):
        for it in get('channels', part='topicDetails', id=','.join(ids[i:i + 50])).get('items', []):
            out[it['id']] = [u.rsplit('/', 1)[-1] for u in it.get('topicDetails', {}).get('topicCategories', [])]
    return out
TOP = cached('topics-' + os.path.basename(F).rsplit('.', 1)[0], topics)

# 최근 영상 10편: 제목·조회수·올린 날
def recent(c):
    def run():
        ch = json.load(open(os.path.join(CACHE, 'ch-' + c + '.json')))
        it = get('playlistItems', part='snippet,contentDetails', playlistId=ch.get('up', ''), maxResults=10).get('items', []) if ch and ch.get('up') else []
        vs = [x['contentDetails']['videoId'] for x in it]
        st = {v['id']: int(v.get('statistics', {}).get('viewCount', 0) or 0) for v in get('videos', part='statistics', id=','.join(vs)).get('items', [])} if vs else {}
        return [dict(t=x['snippet']['title'], at=x['contentDetails'].get('videoPublishedAt', '')[:10], v=st.get(x['contentDetails']['videoId'], 0)) for x in it]
    return cached('rv-' + c, run)
RV = {}
for k, c in enumerate(ids):
    RV[c] = recent(c)
    if k % 50 == 0: log('최근 영상', k, '/', len(ids), '한도', used)

A = {c: set(json.load(open(os.path.join(CACHE, 'cm-' + c + '.json')))['a']) for c in ids}
s1 = [n[0] for n in N if n[11] == 1]
cnt1 = {}
for c in s1:
    for a in A[c]: cnt1[a] = cnt1.get(a, 0) + 1
has = lambda t: any(w in t.lower() for w in TERMS)
S = {}
for n in N:
    c = n[0]; a = A[c]
    own = 1 if c in s1 else 0   # 1단계 채널은 자기 몫 하나를 빼고 센다
    aud = sum(1 for x in a if cnt1.get(x, 0) - (own if x in a else 0) >= 1) / max(1, len(a))
    rv = RV[c]; vs = [x['v'] for x in rv if x['v']]
    texts = [x['t'] for x in rv] + [n[4]]
    con = sum(1 for t in texts if has(t)) / max(1, len(texts))
    fit = .6 * min(1, aud / .3) + .4 * con
    reach = statistics.median(vs) if vs else 0
    last = max([x['at'] for x in rv] or [''])
    days = (time.time() - time.mktime(time.strptime(last, '%Y-%m-%d'))) / 86400 if last else 9999
    act = 1 if days <= 60 else .2 + .8 * (365 - days) / 305 if days <= 365 else .1
    flag = sorted({RISK[t] for t in TOP.get(c, []) if t in RISK})
    S[c] = dict(reach=round(reach), aud=round(aud, 3), con=round(con, 2), fit=round(fit, 3), last=last, act=round(act, 2),
                cats=[t.replace('_', ' ') for t in TOP.get(c, [])][:4], flag=flag, base=reach * fit * act)
# 새로움: 높은 점수부터 차례로 고르며 이미 만난 시청자를 뺀다
seen, left, rank = set(), set(ids), 0
while left:
    for c in left: S[c]['nov'] = len(A[c] - seen) / max(1, len(A[c]))
    b = max(left, key=lambda c: S[c]['base'] * S[c]['nov'])
    rank += 1; S[b]['rank'] = rank; S[b]['ex'] = round(S[b]['base'] * S[b]['nov']); S[b]['nov'] = round(S[b]['nov'], 2)
    seen |= A[b]; left.remove(b)
for n in N:
    s = S[n[0]]; s.pop('base')
    n[14] = [x['t'] for x in RV[n[0]]][:5] or n[14]
    if len(n) > 15: n[15] = s
    else: n.append(s)
D['score'] = dict(at=time.strftime('%Y-%m-%d'), terms=T.get('terms', []))
json.dump(D, open(F, 'w'), ensure_ascii=False, separators=(',', ':'))
top = sorted(N, key=lambda n: n[15]['rank'])[:20]
for n in top: s = n[15]; log(f"{s['rank']:2d} {s['ex']:>7} 조회{s['reach']:>7} 맞음{s['fit']:.2f}(시청자{s['aud']:.0%}·내용{s['con']:.0%}) 새로움{s['nov']:.0%} 활동{s['act']:.0%} {n[11]}단계 {'⚠'+'·'.join(s['flag']) if s['flag'] else ''} {n[1]}")
log('주의 표시', sum(1 for n in N if n[15]['flag']), '쓴 한도', used)
