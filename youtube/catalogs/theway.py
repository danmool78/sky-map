# 그 길의 '보여 줄 거리' 목록: 장면마다 주소와 짝짓기 낱말(책·장소·인물·제목)을 뽑는다.
# 다른 제품은 같은 꼴({title, url, journey, keys:{낱말: 무게}})의 목록만 만들면 recommend.py를 그대로 쓴다.
# 사용: python3 youtube/catalogs/theway.py <그 길 저장소 경로> youtube/catalogs/theway.json
import glob, json, os, re, sys

ROOT, OUT = sys.argv[1], sys.argv[2]
SITE = 'https://thewaymap.org'
BOOK = {'gen': '창세기', 'ex': '출애굽기', 'num': '민수기', 'deut': '신명기', 'josh': '여호수아', '1sam': '사무엘상', '2sam': '사무엘하',
        '1ki': '열왕기상', '2ki': '열왕기하', '1chr': '역대상', 'prov': '잠언', 'mt': '마태복음', 'mk': '마가복음', 'lk': '누가복음', 'jn': '요한복음',
        'acts': '사도행전', 'rom': '로마서', '2co': '고린도후서', 'gal': '갈라디아서', 'php': '빌립보서', 'col': '골로새서', '1ti': '디모데전서',
        '2ti': '디모데후서', 'tit': '디도서', 'phm': '빌레몬서'}
# 책 이름이 제목에 짧게 나오는 꼴 (마태오·마르코는 가톨릭 이름)
SHORT = {'창세기': ['창세기'], '출애굽기': ['출애굽'], '민수기': ['민수기'], '신명기': ['신명기'], '여호수아': ['여호수아'],
         '사무엘상': ['사무엘'], '사무엘하': ['사무엘'], '열왕기상': ['열왕기'], '열왕기하': ['열왕기'], '역대상': ['역대'], '잠언': ['잠언'],
         '마태복음': ['마태', '마태오'], '마가복음': ['마가', '마르코'], '누가복음': ['누가복음', '루카'], '요한복음': ['요한복음'],
         '사도행전': ['사도행전'], '로마서': ['로마서'], '고린도후서': ['고린도'], '갈라디아서': ['갈라디아'], '빌립보서': ['빌립보'],
         '골로새서': ['골로새'], '디모데전서': ['디모데'], '디모데후서': ['디모데'], '디도서': ['디도서'], '빌레몬서': ['빌레몬']}
# '누가'(누가 그랬나)·'바로'(곧바로)는 흔한 말과 겹쳐 뺐다
PEOPLE = ['모세', '아론', '미리암', '여호수아', '갈렙', '라합', '이드로', '다윗', '사울', '요나단', '골리앗', '사무엘', '밧세바', '압살롬', '나단',
          '솔로몬', '엘리야', '엘리사', '이세벨', '아합', '나아만', '요아스', '히스기야', '요시야', '이사야', '예레미야', '느부갓네살', '바울',
          '바나바', '실라', '디모데', '루디아', '베드로', '안드레', '마리아', '요셉', '삭개오', '나사로', '세례 요한', '니고데모', '빌라도',
          '헤롯', '박사', '목자', '사마리아', '가룟 유다', '도마', '막달라', '스데반', '아브라함', '이삭', '야곱', '하와', '아담']
# 영상에서 흔히 부르는 다른 이름 (그 길 장면의 말 → 영상 제목의 말)
ALIAS = {'갈대 바다': ['홍해'], '바다가 갈라': ['홍해'], '오천 명': ['오병이어'], '빈 들의 만찬': ['오병이어', '오천 명'], '오병이어': ['오병이어'], '탕자': ['탕자'], '돌아온 아들': ['탕자'], '시내산': ['십계명'], '돌판': ['십계명'], '골고다': ['십자가'], '부활': ['부활'], '나사렛': ['나자렛'], '갈릴리': ['갈릴래아'], '베드로': ['베드로']}
# 장소 이름을 낱말로 나눌 때 버리는 흔한 말 ('다메섹 가는 길'의 '가는', '우리 집'의 '우리')
PLACE_STOP = {'땅', '광야', '들판', '바다', '가는', '길', '우리', '집', '앞', '위', '성', '성의', '유대', '언덕', '골짜기', '맞은편', '높은', '근처', '부근'}
# 앞부분이 같은 다른 낱말 ('가나' ≠ '가나안')
NOT = {'가나': ['가나안'], '로마': ['로마서']}
JNAME = {'jesus': '예수의 발자취', 'moses': '모세와 여호수아', 'david': '다윗', 'kings': '열왕기', 'paul': '바울', 'proverbs': '잠언', 'goodnews': '돌아오는 길'}
out = []
for f in ['data.json'] + sorted(os.path.relpath(x, ROOT) for x in glob.glob(os.path.join(ROOT, 'j/*/data.json'))):
    d = json.load(open(os.path.join(ROOT, f)))
    j = 'jesus' if f == 'data.json' else f.split('/')[1]
    if j not in JNAME: continue   # 시편은 노래라 영상 짝짓기에서 뺀다
    places = d['places']
    for e in d['events']:
        k, strong, tw = {}, set(), set()
        add = lambda w, v: k.__setitem__(w, max(k.get(w, 0), v))
        for code in e.get('refs', {}):
            b = BOOK.get(code)
            if b: [add(s, 1) for s in SHORT[b]]
        pl = places.get(e.get('place'), {}).get('name', '')
        for w in re.split(r'[ ()·,]+', pl):
            if len(w) >= 2 and w not in PLACE_STOP: add(w, 3); strong.add(w)
        head, first, whole = e['title'] + ' ' + e.get('subtitle', ''), ' '.join(e.get('story', [])[:1]), ' '.join(e.get('story', []))
        for p in PEOPLE:   # 제목·부제에 나오면 3, 첫 문단 2, 이야기 어딘가 1
            if p in whole or p in head: add(p, 3 if p in head else 2 if p in first else 1); strong.add(p)
        for a, al in ALIAS.items():
            if a in head + first + pl: [add(x, 3) for x in al]; strong.update(al)   # 이야기 전체에서 찾으니 '십팔만 오천 명'도 오병이어가 됐다
        # 제목의 이름씨만 (토씨를 떼고, 움직씨·꾸밈씨 꼴은 뺀다 — 대충이지만 '발을·적신·바라본' 같은 것을 거른다)
        for w in re.findall(r'[가-힣]{2,}', e['title']):
            w = re.sub(r'(에서|으로|에게|로|을|를|의|은|는|이|가|와|과|도)$', '', w)
            if len(w) >= 2 and not re.search(r'[다운린본신한진난던된인친간갈른][\s]*$', w) and w not in ('하나님', '사람', '그분', '마지막', '마을', '가지', '날', '집'): add(w, 2); tw.add(w)
        out.append(dict(id=e['id'], journey=j, jname=JNAME[j], title=e['title'], sub=e.get('subtitle', ''), where=pl,
                        url=SITE + '/app.html?j=' + j + '&from={from}#' + e['id'], keys=k,
                        strong=sorted(strong - tw), not_={w: NOT[w] for w in NOT if w in k}, books=sorted({x for c in e.get('refs', {}) if c in BOOK for x in SHORT[BOOK[c]]})))
json.dump(dict(product='그 길', items=out), open(OUT, 'w'), ensure_ascii=False, indent=0)
print(len(out), '장면', file=sys.stderr)
