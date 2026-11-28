# 주제 만들기: 제품 이름·주소·한 줄 소개만 넣으면 검색어·주제 낱말·제안 문구를 AI가 만든다 (손으로 쓰던 topics/*.json).
# 첫 화면 글을 읽어 소개를 보탠다.
# 사용: GEMINI_API_KEY=… python3 youtube/topic.py <이름> <주소> "<한 줄 소개>" youtube/topics/<id>.json [--region KR --lang ko]
import json, re, sys, urllib.request
sys.path.insert(0, __import__('os').path.dirname(__file__))
from ai import ask

args = sys.argv[1:]
opt = {}
while '--region' in args or '--lang' in args:
    i = next(i for i, a in enumerate(args) if a in ('--region', '--lang')); opt[args[i][2:]] = args[i + 1]; del args[i:i + 2]
name, url, about, out = args
region, lang = opt.get('region', 'KR'), opt.get('lang', 'ko')
page = ''
try:
    req = urllib.request.Request(url, headers={'user-agent': 'Mozilla/5.0 (sky-map topic)'})
    html = urllib.request.urlopen(req, timeout=20).read().decode('utf-8', 'ignore')
    html = re.sub(r'(?s)<(script|style)[^>]*>.*?</\1>', ' ', html)
    page = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', html))[:4000]
except Exception as e:
    print('첫 화면을 못 읽음:', e, file=sys.stderr)

P = f"""너는 마케터다. 아래 제품을 유튜브에서 알리려 한다. 이 제품에 관심 가질 시청자가 모인 유튜브 채널을 찾는 데 쓸 재료를 만든다.
나라: {region}, 언어: {lang}
제품 이름: {name}
주소: {url}
소개: {about}
첫 화면 글(일부): {page}

만들 것:
- about: 이 제품을 한 문장으로 (제안 메일의 '저는 ___을 만들고 있습니다'에 들어갈 꼴, 끝에 제품 이름은 넣지 말 것)
- offer: 채널 운영자에게 줄 수 있는 것 한두 문장 (무료 사용, 자료 제공 등 — 제품에 실제로 있을 법한 것만, 과장 금지)
- queries: 유튜브 채널 검색어 12개. 사람들이 채널 이름·소개에 실제로 쓰는 짧은 말(2~4어절). 제품을 직접 가리키는 말 4개, 같은 관심사의 이웃 주제 5개, 이 제품을 쓸 사람의 생활·고민 쪽 3개. 서로 겹치지 않게.
- terms: 영상 제목에 나오면 '이 제품과 맞는 영상'이라 볼 낱말 25개 안팎 (짧은 이름씨, 고유명사·전문어 위주, 너무 흔한 말 금지)"""
T = ask(P, '{"about": str, "offer": str, "queries": [str], "terms": [str]}')
T = dict(name=name, about=T['about'], queries=T['queries'][:12], terms=T['terms'],
         product=dict(name=name, url=url.rstrip('/') + '/?from={from}', about=T['about'], offer=T['offer']),
         params=dict(region=region, lang=lang))
json.dump(T, open(out, 'w'), ensure_ascii=False, indent=2)
print(json.dumps(T, ensure_ascii=False, indent=1))
