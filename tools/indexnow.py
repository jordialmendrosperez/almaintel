"""Tell Bing and other IndexNow search engines which pages changed.

Run after a deploy has gone live (the key file must already be served):
  python3 tools/indexnow.py                 # pages whose lastmod is today
  python3 tools/indexnow.py /en/ /es/       # these paths
"""
import datetime, json, os, re, sys, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, 'finalize.py')).read()
KEY = re.search(r"INDEXNOW_KEY = '([0-9a-f]+)'", src).group(1)
HOST = 'almaintel.ai'

paths = sys.argv[1:]
if not paths:
    today = datetime.date.today().isoformat()
    lastmods = json.load(open(os.path.join(HERE, 'lastmod.json')))
    paths = [p for p, v in lastmods.items() if v['date'] == today]
if not paths:
    sys.exit('nothing changed today')
body = json.dumps({'host': HOST, 'key': KEY, 'keyLocation': f'https://{HOST}/{KEY}.txt',
                   'urlList': [f'https://{HOST}{p}' for p in paths]}).encode()
req = urllib.request.Request('https://api.indexnow.org/indexnow', data=body,
                             headers={'Content-Type': 'application/json; charset=utf-8'})
with urllib.request.urlopen(req, timeout=30) as r:
    print(r.status, len(paths), 'urls sent')
