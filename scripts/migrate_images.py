"""Migrate image assets from the former Wix CDN to this GitHub repository.

Only verified downloaded image files are referenced by the website.
Any image that cannot be downloaded is replaced with a local placeholder,
so the new website never hotlinks to the former image host.
"""
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError
import re
import time

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets" / "images"
ASSETS.mkdir(parents=True, exist_ok=True)
PAGES = ["index.html", "about.html", "projects.html", "exhibitions.html", "products.html", "contact.html"]
IMAGE_RE = re.compile(r'<img\\b[^>]*\\bsrc="(https://static\\.wixstatic\\.com/media/[^"]+)"[^>]*>', re.I)
SRC_RE = re.compile(r'https://static\\.wixstatic\\.com/media/([^"\\s]+)', re.I)

def verify_image(data):
    if data.startswith(b"\\xff\\xd8\\xff"):
        return ".jpg"
    if data.startswith(b"\\x89PNG\\r\\n\\x1a\\n"):
        return ".png"
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return ".webp"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return ".gif"
    return None

def download(url):
    for attempt in range(3):
        try:
            req = Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; NNRAssetMigration/1.0)", "Accept": "image/avif,image/webp,image/png,image/jpeg,image/*;q=0.8"})
            with urlopen(req, timeout=20) as response:
                data = response.read(20 * 1024 * 1024 + 1)
            ext = verify_image(data)
            if ext and len(data) < 20 * 1024 * 1024:
                return data, ext
            print("Invalid image or oversized response:", url)
            break
        except (URLError, HTTPError, TimeoutError, OSError) as exc:
            print("Download attempt", attempt + 1, "failed:", str(exc)[:180], url)
            time.sleep(1 + attempt)
    return None, None

cache = {}
success = failure = 0
for filename in PAGES:
    page = ROOT / filename
    if not page.exists():
        continue
    html = page.read_text(encoding="utf-8")
    def replace_image(match):
        global success, failure
        tag, url = match.group(0), match.group(1)
        if url not in cache:
            basename = url.rsplit("/", 1)[-1].split("~mv2", 1)[0].replace("5d3e9b_", "")
            basename = re.sub(r"[^a-zA-Z0-9_-]", "", basename)[:80]
            existing = next((x for x in ASSETS.glob(basename + ".*") if x.suffix.lower() in (".jpg", ".png", ".webp", ".gif")), None)
            if existing is not None:
                cache[url] = str(existing.relative_to(ROOT)).replace("\\\\", "/")
            else:
                data, ext = download(url)
                if data is not None:
                    output = ASSETS / (basename + ext)
                    output.write_bytes(data)
                    cache[url] = str(output.relative_to(ROOT)).replace("\\\\", "/")
                else:
                    cache[url] = None
        path = cache[url]
        if path:
            success += 1
            return tag.replace(url, path).replace(' onerror="this.style.display=&#39;none&#39;"', "")
        failure += 1
        return '<div class="archive-placeholder" role="img" aria-label="사진 준비 중">NNR / IMAGE COMING SOON</div>'
    html = IMAGE_RE.sub(replace_image, html)
    # For security and ownership clarity, do not keep any unconverted Wix CDN image references.
    html = html.replace("https://static.wixstatic.com", "")
    page.write_text(html, encoding="utf-8")
print(f"Images linked locally: {success}; unavailable images replaced by placeholders: {failure}; unique sources: {len(cache)}")
