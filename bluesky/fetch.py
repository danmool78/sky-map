import json, urllib.request, urllib.parse, concurrent.futures as cf, sys
API='https://public.api.bsky.app/xrpc/'
def get(m, **q):
    for _ in range(3):
        try:
            with urllib.request.urlopen(API+m+'?'+urllib.parse.urlencode(q, doseq=True), timeout=30) as r: return json.load(r)
        except Exception as e: err=e
    print('fail', m, q.get('actor'), err, file=sys.stderr); return {}
def follows(actor, pages):
    out, cur = [], None
    for _ in range(pages):
        q = dict(actor=actor, limit=100)
        if cur: q['cursor'] = cur
        d = get('app.bsky.graph.getFollows', **q)
        out += d.get('follows', []); cur = d.get('cursor')
        if not cur: break
    return out
seed = sys.argv[1]
sp = get('app.bsky.actor.getProfile', actor=seed)
fl = follows(seed, 10)
dids = [f['did'] for f in fl]
prof = {sp['did']: sp}
for i in range(0, len(dids), 25):
    for p in get('app.bsky.actor.getProfiles', actors=dids[i:i+25]).get('profiles', []): prof[p['did']] = p
nodes = [sp['did']] + [d for d in dids if d in prof]
idx = {d: i for i, d in enumerate(nodes)}
edges = set()
def job(d): return d, follows(d, 5)
with cf.ThreadPoolExecutor(8) as ex:
    for d, fs in ex.map(job, nodes[1:]):
        for f in fs:
            if f['did'] in idx: edges.add((idx[d], idx[f['did']]))
for d in nodes[1:]: edges.add((0, idx[d]))
N = [[prof[d]['handle'], prof[d].get('displayName') or '', prof[d].get('followersCount', 0), prof[d].get('followsCount', 0), (prof[d].get('description') or '')[:140]] for d in nodes]
json.dump({'seed': seed, 'at': '2026-11-28', 'nodes': N, 'edges': sorted(edges)}, open('sky.json', 'w'), ensure_ascii=False, separators=(',', ':'))
print(len(N), len(edges))
