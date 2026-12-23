import json,re,html,hashlib,unicodedata
from pathlib import Path
from urllib.parse import urljoin,urlparse
import requests
from bs4 import BeautifulSoup
BASE='https://www.neneroart.com'
root=Path('assets/archive'); root.mkdir(parents=True,exist_ok=True)
session=requests.Session(); session.headers['User-Agent']='Mozilla/5.0'
def soup(url):
 r=session.get(url,timeout=35);r.raise_for_status();return BeautifulSoup(r.content,'html.parser')
def norm(s):return ''.join(c.lower() for c in unicodedata.normalize('NFKC',html.unescape(s)) if c.isalnum()).replace('展','')
def local_image(url):
 if not url or 'static.wixstatic.com/media/' not in url:return None
 url=url.split('/v1/')[0].split('?')[0]
 ext=Path(urlparse(url).path).suffix.lower()
 if ext not in ['.jpg','.jpeg','.png','.webp','.gif']:return None
 path=root/(hashlib.sha256(url.encode()).hexdigest()[:24]+ext)
 if not path.exists():
  r=session.get(url,timeout=35);r.raise_for_status()
  if not r.headers.get('Content-Type','').startswith('image/'):return None
  path.write_bytes(r.content)
 return str(path)
def migrate(kind,listing,var):
 path=Path(kind+'-detail.html'); src=path.read_text()
 items=json.loads(re.search(r'const '+var+r'=(\[.*?\]);',src).group(1))
 out=root/(kind+'.json'); records=json.loads(out.read_text()) if out.exists() else {}
 links=set()
 if kind=='project':
  from urllib.parse import quote
  for it in items:
   title=html.unescape(it['title']).lower().replace(' ','-')
   links.add(BASE+listing+'/'+quote(title,safe='-_'))
  links.add(BASE+'/jobs/'+quote('원_더랜드-큐브-2기',safe='-_'))
 try:listing_soup=soup(BASE+listing)
 except Exception:listing_soup=BeautifulSoup('', 'html.parser')
 for a in listing_soup.select('a[href]'):
  u=urljoin(BASE,a['href']); q=urlparse(u)
  if q.netloc.endswith('neneroart.com') and q.path.startswith(listing+'/'):links.add(u.split('?')[0])
 try:
  sm=soup(BASE+'/sitemap.xml')
  maps=[x.get_text(strip=True) for x in sm.find_all('loc')]
  for u in maps:
   if u.endswith('.xml'):
    try:
     links.update(x.get_text(strip=True) for x in soup(u).find_all('loc') if urlparse(x.get_text(strip=True)).path.startswith(listing+'/'))
    except Exception:pass
   elif urlparse(u).path.startswith(listing+'/'):links.add(u)
 except Exception:pass
 for u in sorted(links):
  try:
   doc=soup(u); main=doc.select_one('main, #PAGES_CONTAINER, [data-testid="sitePages"]') or doc.body
   if not main:continue
   heads=[h.get_text(' ',strip=True) for h in main.select('h1,h2,h3')]
   matches=[it for it in items if any(norm(it['title'])==norm(h) or (len(norm(it['title']))>8 and norm(it['title']) in norm(h)) for h in heads)]
   if not matches:
    from urllib.parse import unquote
    slug=norm(unquote(urlparse(u).path.split('/')[-1]))
    matches=[it for it in items if norm(it['title'])==slug]
   if not matches:continue
   it=matches[0]; key=str(it['id'])
   blocks=[]; seen=set()
   for el in main.select('h1,h2,h3,h4,h5,h6,p,li,img'):
    if el.name=='img':
     try:
      im=local_image(el.get('src') or el.get('data-src'))
      if im and im not in seen:blocks.append({'image':im,'alt':el.get('alt','')});seen.add(im)
     except Exception as exc:print('image error',exc)
    else:
     t=el.get_text(' ',strip=True)
     if t and t not in seen and norm(t)!=norm(it['title']):blocks.append({'text':t});seen.add(t)
   if blocks:records[key]=blocks;print(kind,key,len(blocks))
  except Exception as exc:print('page error',u,exc)
 out.write_text(json.dumps(records,ensure_ascii=False,indent=2))
 print(kind,'matched',len(records),'of',len(items))
for args in [('exhibition','/news','exhibitions'),('project','/jobs','projects')]:
 try:migrate(*args)
 except Exception as exc:print('migration error',args,exc)
