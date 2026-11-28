import json, urllib.request, urllib.parse, sys
API='https://public.api.bsky.app/xrpc/'
def get(m, **q):
    try:
        with urllib.request.urlopen(API+m+'?'+urllib.parse.urlencode(q, doseq=True), timeout=30) as r: return json.load(r)
    except Exception as e: print('fail', m, q, e, file=sys.stderr); return {}
seen={}
for t in sys.argv[1:]:
    cur=None
    for _ in range(2):
        q=dict(q=t, limit=100); 
        if cur: q['cursor']=cur
        d=get('app.bsky.actor.searchActors', **q)
        for a in d.get('actors',[]): seen.setdefault(a['did'], (a['handle'], a.get('displayName',''), (a.get('description') or '')[:90].replace('\n',' '), t))
        cur=d.get('cursor')
        if not cur: break
    print(t, len(seen), file=sys.stderr)
json.dump(seen, open('search.json','w'), ensure_ascii=False)
