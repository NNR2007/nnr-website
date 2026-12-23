import json,requests
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
root=Path('assets/archive/projects');root.mkdir(parents=True,exist_ok=True)
data=json.loads(Path('assets/archive/project-cms.json').read_text())
names=set(n for p in data for n in p['images'])
def download(n):
 p=root/n
 if p.exists():return True
 try:
  r=requests.get('https://static.wixstatic.com/media/'+n,timeout=45);r.raise_for_status()
  if not r.headers.get('Content-Type','').startswith('image/'):return False
  p.write_bytes(r.content);return True
 except Exception as e:print(n,e);return False
with ThreadPoolExecutor(max_workers=6) as pool:results=list(pool.map(download,names))
print('Downloaded',sum(results),'of',len(names))
