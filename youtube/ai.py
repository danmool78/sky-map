# Gemini 부르기: JSON으로만 답을 받는다. 하루 한도가 찬 모델은 다음 모델로.
import json, os, sys, time, urllib.request

KEY = os.environ.get('GEMINI_API_KEY', '')
MODELS = ['gemini-3-flash-preview', 'gemini-2.5-flash']

def ask(prompt, schema_hint=''):
    body = json.dumps({'contents': [{'parts': [{'text': prompt + ('\n\n답은 JSON 하나로만. ' + schema_hint if schema_hint else '')}]}],
                       'generationConfig': {'responseMimeType': 'application/json', 'temperature': 0.3}}).encode()
    last = None
    for m in MODELS:
        for t in range(3):
            try:
                req = urllib.request.Request(f'https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent', body,
                                             {'x-goog-api-key': KEY, 'content-type': 'application/json'})
                with urllib.request.urlopen(req, timeout=180) as r:
                    d = json.load(r)
                return json.loads(d['candidates'][0]['content']['parts'][0]['text'])
            except urllib.error.HTTPError as e:
                last = e.code, e.read().decode()[:200]
                if e.code == 429 or e.code == 404: break   # 한도·없는 모델 → 다음 모델
                time.sleep(2 ** t)
            except Exception as e:
                last = e; time.sleep(2 ** t)
    sys.exit('Gemini 실패: ' + str(last))
