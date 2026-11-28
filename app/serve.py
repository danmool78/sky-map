# 시험용 중계 서버: 화면 파일을 내주고, 키를 숨긴 채 유튜브·Gemini를 대신 부른다 (나중에 Cloudflare Worker로 옮길 자리).
#   GET  /api/yt/<method>?…   유튜브 Data API (키는 여기서 붙임, 같은 요청은 디스크에 저장해 다시 쓰지 않는다)
#   GET  /api/suggest?q=       유튜브 자동완성 (무료) — AI 없이 검색어를 넓힌다
#   POST /api/ai {prompt}      Gemini, JSON으로만 답 (지금 앱은 쓰지 않는다)
#   GET  /api/quota            오늘 쓴 유튜브 한도
# 사용: YOUTUBE_API_KEY=… GEMINI_API_KEY=… python3 app/serve.py [포트]
import hashlib, http.server, json, os, sys, time, urllib.parse, urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'youtube'))
try: from ai import ask
except Exception: ask = None

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, 'cache'); os.makedirs(CACHE, exist_ok=True)
KEY = os.environ['YOUTUBE_API_KEY']
# 오늘 쓴 한도를 파일에 적어 서버를 다시 켜도 이어 센다
QF = os.path.join(CACHE, 'quota.json')
COST = {'search': 100}
LIMIT = 9000   # 하루 한도 10,000 가운데 넉넉히 남긴다
Q = json.load(open(QF)) if os.path.exists(QF) else {'day': '', 'used': 0}
OK = {'search', 'channels', 'commentThreads', 'subscriptions', 'playlistItems', 'videos'}
# 오래 두면 안 되는 것(검색)은 하루, 나머지는 이레 (유튜브 약관: 받은 자료는 때때로 새로 받거나 지운다)
TTL = {'search': 86400}

def yt(m, qs):
    day = time.strftime('%Y-%m-%d')
    if Q['day'] != day: Q.update(day=day, used=0)
    key = hashlib.sha1((m + '?' + qs).encode()).hexdigest()
    f = os.path.join(CACHE, m + '-' + key + '.json')
    if os.path.exists(f) and time.time() - os.path.getmtime(f) < TTL.get(m, 7 * 86400):
        return 200, open(f, 'rb').read()
    if Q['used'] + COST.get(m, 1) > LIMIT:
        return 429, json.dumps({'error': '오늘 유튜브 한도를 다 썼어요. 내일 다시 해 주세요.'}).encode()
    u = 'https://youtube.googleapis.com/youtube/v3/' + m + '?' + qs + '&key=' + KEY
    try:
        with urllib.request.urlopen(u, timeout=30) as r: body = r.read()
        Q['used'] += COST.get(m, 1); json.dump(Q, open(QF, 'w'))
        open(f, 'wb').write(body); return 200, body
    except urllib.error.HTTPError as e:
        Q['used'] += COST.get(m, 1)
        body = e.read()
        if e.code in (403, 404):   # 댓글 막힘·구독 비공개 → 빈 결과로 저장 (다시 부르지 않게)
            if b'quotaExceeded' in body: return 429, json.dumps({'error': '유튜브 한도 초과'}).encode()
            open(f, 'wb').write(b'{}'); return 200, b'{}'
        return e.code, body

class H(http.server.SimpleHTTPRequestHandler):
    def __init__(s, *a, **k): super().__init__(*a, directory=HERE, **k)
    def log_message(s, *a): pass
    def send(s, code, body, ct='application/json'):
        s.send_response(code); s.send_header('content-type', ct); s.send_header('cache-control', 'no-store'); s.end_headers(); s.wfile.write(body)
    def do_GET(s):
        p = urllib.parse.urlparse(s.path)
        if p.path.startswith('/api/yt/'):
            m = p.path[8:]
            if m not in OK: return s.send(400, b'{}')
            return s.send(*yt(m, p.query))
        if p.path == '/api/suggest':   # 유튜브 자동완성 (키·한도 없음)
            q = urllib.parse.parse_qs(p.query); f = os.path.join(CACHE, 'sug-' + hashlib.sha1(p.query.encode()).hexdigest() + '.json')
            if not os.path.exists(f):
                u = 'https://suggestqueries.google.com/complete/search?' + urllib.parse.urlencode({'client': 'firefox', 'ds': 'yt', 'q': q.get('q', [''])[0], 'hl': q.get('hl', ['ko'])[0]})
                try: open(f, 'wb').write(urllib.request.urlopen(u, timeout=15).read())
                except Exception: return s.send(200, b'["",[]]')
            return s.send(200, open(f, 'rb').read())
        if p.path == '/api/quota': return s.send(200, json.dumps({'used': Q['used'], 'limit': LIMIT}).encode())
        return super().do_GET()
    def do_POST(s):
        if s.path != '/api/ai': return s.send(404, b'{}')
        body = json.loads(s.rfile.read(int(s.headers.get('content-length', 0))) or b'{}')
        key = hashlib.sha1(body.get('prompt', '').encode()).hexdigest()
        f = os.path.join(CACHE, 'ai-' + key + '.json')
        if os.path.exists(f): return s.send(200, open(f, 'rb').read())
        try: out = json.dumps(ask(body['prompt'], body.get('hint', '')), ensure_ascii=False).encode()
        except SystemExit as e: return s.send(502, json.dumps({'error': str(e)}).encode())
        open(f, 'wb').write(out); s.send(200, out)

port = int(sys.argv[1]) if len(sys.argv) > 1 else 8800
print('http://localhost:%d' % port, file=sys.stderr)
http.server.ThreadingHTTPServer(('', port), H).serve_forever()
