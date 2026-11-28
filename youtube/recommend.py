# 채널마다 제안 재료를 고른다: 어떤 영상에 맞춰, 무엇을(자료 목록의 어느 항목을), 어떤 방법으로.
#   - 짝짓기: 최근 영상 10편 제목마다 자료 목록(catalog)의 낱말 무게를 더해 가장 잘 맞는 (영상, 항목)을 고른다.
#     확실한 낱말(인물·장소·다른 이름)이 하나는 맞아야 하고, 흔한 낱말은 무게를 낮춘다. 후보는 셋까지(화면에서 바꿔 고른다).
#     맞는 것이 없으면 제품 첫 주소로.
#   - 방법: 쉬는 채널 → 보류, 정치 분류 → 조심, 구독 10만 이상 → 소개 부탁, 3만 미만 → 협업, 그 사이 → 자료 제공
#   - 추적: 주소의 {from}에 채널 핸들을 넣어 어디서 왔는지 잰다
# 제안문 글은 화면(index.html)이 보내는 사람 이름·연락처를 넣어 만든다 — 누구 이름으로든 보낼 수 있게.
# 사용: python3 youtube/recommend.py youtube/topics/theway.json youtube/theway.json
import json, os, re, sys, urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
T = json.load(open(sys.argv[1])); F = sys.argv[2]
D = json.load(open(F)); N = D['nodes']
CAT = json.load(open(os.path.join(HERE, T['catalog'])))['items'] if T.get('catalog') else []
PROD = T['product']

# 여러 항목에 흔히 나오는 낱말(모세·바울·책 이름)은 무게를 낮춘다
import math
DF = {}
for it in CAT:
    for k in it['keys']: DF[k] = DF.get(k, 0) + 1
IDF = {k: math.log(1 + len(CAT) / v) / math.log(1 + len(CAT)) for k, v in DF.items()}

def matches(title):
    # 확실한 낱말(인물·장소·다른 이름)이 하나는 맞아야 짝 — 제목 낱말만 겹치면 '가지'·'여왕' 같은 우연이 많다
    out = []
    for it in CAT:
        hit = [k for k in it['keys'] if re.search(r'(?<![가-힣])' + re.escape(k), title) and not any(x in title for x in it.get('not_', {}).get(k, []))]   # 앞에 다른 글자가 붙으면 다른 낱말 (사마리아 속 마리아)
        if not any(k in it.get('strong', []) for k in hit): continue
        out.append((round(sum(it['keys'][k] * IDF[k] for k in hit), 2), it, hit))
    return sorted(out, key=lambda x: -x[0])

for n in N:
    c, sc = n[0], n[15]
    rv = json.load(open(os.path.join(HERE, 'cache', 'rv-' + c + '.json')))
    # 추적 표시: 영문 핸들은 그대로, 한글 핸들은 주소에서 길게 풀리므로 채널 id 끝 8자 (yt-…)
    h = (n[5] or '').lstrip('@')
    fr = h if re.fullmatch(r'[A-Za-z0-9._-]+', h) else 'yt-' + c[-8:]
    cands = {}
    for v in rv:
        for sc_, it, hit in matches(v['t'])[:3]:
            key = it['id']
            if key not in cands or (sc_, v['v']) > (cands[key][0], cands[key][1]['v']): cands[key] = (sc_, v, it, hit)
    best = sorted(cands.values(), key=lambda x: (-x[0], -x[1]['v']))[:3]
    if best:
        v = best[0][1]
        items = [dict(title=it['title'], sub=it['sub'], group=it['jname'], where=it['where'], url=it['url'].replace('{from}', fr), fit=sc_, hit=hit, video=vv['t'])
                 for sc_, vv, it, hit in best]
    else:
        v = max(rv, key=lambda x: x['v']) if rv else dict(t='', v=0, at='')
        items = [dict(title=PROD['name'], sub='', group='', where='', url=PROD['url'].replace('{from}', fr), fit=0, hit=[], video=v['t'])]
    act, subs = sc.get('act', 1), n[2]
    m = 'hold' if act < .3 else 'caution' if sc['flag'] else 'feature' if subs >= 100000 else 'collab' if subs < 30000 else 'resource'
    rec = dict(items=items, method=m, frm=fr)   # frm → 채널: 방문 통계에서 거꾸로 찾는다
    if len(n) > 16: n[16] = rec
    else: n.append(rec)
D['product'] = PROD
json.dump(D, open(F, 'w'), ensure_ascii=False, separators=(',', ':'))
for n in sorted(N, key=lambda n: n[15]['rank'])[:15]:
    r = n[16]; print(f"{n[15]['rank']:2d} {r['method']:8s} {n[1][:14]:14s} | " + ' / '.join(f"{i['video'][:28]} → {i['group']} {i['title']} {i['hit']}" for i in r['items'][:2]), file=sys.stderr)
