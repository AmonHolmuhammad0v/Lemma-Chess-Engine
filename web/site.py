#!/usr/bin/env python3
# Lemma, шахматный движок. Copyright (C) 2026 deserve
# SPDX-License-Identifier: GPL-3.0-or-later
# Свободная программа БЕЗ КАКИХ-ЛИБО ГАРАНТИЙ. Условия - в файле LICENSE.
"""Готовый сайт из web/lemma.html: web/site/ (загружается на любой хостинг статических страниц).

  web/build.sh && python3 web/site.py [https://ваш-домен]

Нужны интернет (шрифты) и node с playwright (значки).
"""
import hashlib
import json
import pathlib
import re
import shutil
import subprocess
import sys
import urllib.request

WEB = pathlib.Path(__file__).resolve().parent
OUT = WEB / "site"
URL = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else ""
TITLE, ABOUT = "Lemma – шахматы против движка", "Играйте в шахматы против движка Lemma, выбирайте дебюты и гамбиты, разбирайте свои партии. Без регистрации, работает прямо в браузере."

shutil.rmtree(OUT, ignore_errors=True)
OUT.mkdir()
s = (WEB / "lemma.html").read_text(encoding="utf-8")


def swap(old, new):
    global s
    assert s.count(old) == 1, old[:60]
    s = s.replace(old, new)


# шрифты кладём рядом: сайт не зависит от чужих серверов и работает без сети
link = re.search(r'<link rel="stylesheet" href="(https://fonts[^"]+)">', s)
agent = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"}
get = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers=agent)).read()
css, fonts = "", []
for name, face in re.findall(r"/\* ([\w-]+) \*/\s*(@font-face \{.*?\})", get(link[1].replace("&amp;", "&")).decode(), re.S):
    if name in ("cyrillic", "latin"):
        u = re.search(r"url\((https:[^)]+)\)", face)[1]
        f = f"font{len(fonts) + 1}.woff2"
        (OUT / f).write_bytes(get(u))
        fonts.append(f)
        css += face.replace(u, f) + "\n"
swap(link[0], "")
swap("<style>\n", "<style>\n" + css)

s = re.sub(r'<meta name="claude:search"[^>]*>\n', "", s)
swap("<title>Lemma</title>", f"<title>{TITLE}</title>")
swap('<meta name="viewport"', f'''<meta name="description" content="{ABOUT}">
<meta name="theme-color" content="#3d1022">
<link rel="manifest" href="manifest.webmanifest"><link rel="icon" href="icon-192.png"><link rel="apple-touch-icon" href="icon-180.png">
<meta name="apple-mobile-web-app-title" content="Lemma"><meta name="mobile-web-app-capable" content="yes">
<meta property="og:title" content="{TITLE}"><meta property="og:description" content="{ABOUT}"><meta property="og:type" content="website">
''' + (f'<meta property="og:url" content="{URL}/"><meta property="og:image" content="{URL}/preview.png"><link rel="canonical" href="{URL}/">\n' if URL else "") + '<meta name="viewport"')
swap("</body>", "<script>if('serviceWorker'in navigator&&location.protocol==='https:'||location.hostname==='localhost')navigator.serviceWorker.register('sw.js').catch(()=>{})</script></body>")

# многопоточный движок: папка названа по содержимому, чтобы новая страница не взяла из кэша старый
driver = re.search(r'<script type="text/plain" id="driver">(.*?)</script>', s, re.S)[1]
engine = {f.name: f.read_bytes() for f in sorted((WEB / "build/mt").iterdir())}
engine["run.js"] = f"""// Запуск многопоточного движка; число потоков в адресе: run.js?n=4
self.lemmaThreads = +new URL(location.href).searchParams.get('n');
self.lemmaPool = Math.max(1, self.lemmaThreads - 1);  // с пустым запасом модуль не запускается
self.lemmaOptions = {{mainScriptUrlOrBlob: new URL('engine.js', location.href).href}};
importScripts('engine.js');
{driver}""".encode()
MT = f"mt/{hashlib.sha256(b''.join(engine.values())).hexdigest()[:12]}/"
(OUT / MT).mkdir(parents=True)
for name, data in engine.items():
    (OUT / MT / name).write_bytes(data)
swap("const MT=''", f"const MT='{MT}'")
(OUT / "index.html").write_text(s, encoding="utf-8")
# страница бота для Lichess: те же фигуры, шрифты и движок
bot = (WEB / "bot.src.html").read_text(encoding="utf-8")
for old, new in (("/*FONTS*/", css), ("<!--PIECES-->", "".join(re.findall(r'<symbol id="p\w".*?</symbol>', s, re.S))), ("const MT=''", f"const MT='{MT}'")):
    assert bot.count(old) == 1, old
    bot = bot.replace(old, new)
(OUT / "bot.html").write_text(bot, encoding="utf-8")
# общая память, без которой нет потоков, доступна только странице с этими заголовками
(OUT / "_headers").write_text("/*\n  Cross-Origin-Opener-Policy: same-origin\n  Cross-Origin-Embedder-Policy: require-corp\n")

(OUT / "manifest.webmanifest").write_text(json.dumps({
    "name": TITLE, "short_name": "Lemma", "description": ABOUT, "lang": "ru", "start_url": "./", "scope": "./",
    "display": "standalone", "background_color": "#3d1022", "theme_color": "#3d1022",
    "icons": [{"src": f"icon-{n}.png", "sizes": f"{n}x{n}", "type": "image/png"} for n in (192, 512)]}, ensure_ascii=False, indent=1))

# значки и картинка для ссылок в мессенджерах
knight = re.search(r'<symbol id="pN".*?</symbol>', s, re.S)[0]
draw = '''const {chromium}=require('playwright');(async()=>{const b=await chromium.launch(),k=%s
for(const n of[180,192,512]){const p=await b.newPage({viewport:{width:n,height:n}});await p.setContent(`<body style="margin:0;background:#b85c43"><svg width="0" height="0"><defs>${k}</defs></svg><svg style="position:absolute;inset:10%%;width:80%%;height:80%%"><use href="#pN"/></svg>`);await p.screenshot({path:`${process.argv[2]}/icon-${n}.png`})}
const p=await b.newPage({viewport:{width:1200,height:630}});await p.goto('file://'+process.argv[2]+'/index.html');await p.waitForFunction(()=>/Ваш ход/.test(document.getElementById('status').textContent));await p.screenshot({path:process.argv[2]+'/preview.png'});await b.close()})()''' % json.dumps(knight)
subprocess.run(["node", "-", str(OUT)], input=draw, text=True, check=True)

files = ["./", "manifest.webmanifest", "icon-180.png", "icon-192.png", "icon-512.png"] + fonts + [MT + name for name in engine]
version = hashlib.sha256(b"".join((OUT / (f if f != "./" else "index.html")).read_bytes() for f in files)).hexdigest()[:12]
(OUT / "sw.js").write_text(f"""// Сайт без интернета. Страница берётся из сети, а если её нет - из сохранённой копии.
const CACHE = 'lemma-{version}', FILES = {json.dumps(files)};
// Заголовки для общей памяти на случай, если хостинг не учёл файл _headers.
const shared = r => {{
  if (!r || !r.ok || r.redirected || r.type === 'opaque') return r;
  const h = new Headers(r.headers);
  h.set('Cross-Origin-Opener-Policy', 'same-origin'); h.set('Cross-Origin-Embedder-Policy', 'require-corp');
  return new Response(r.body, {{ status: r.status, headers: h }});
}};
self.addEventListener('install', e => {{ self.skipWaiting(); e.waitUntil(caches.open(CACHE).then(c => c.addAll(FILES))) }});
self.addEventListener('activate', e => e.waitUntil(caches.keys().then(k => Promise.all(k.filter(x => x.startsWith('lemma-') && x !== CACHE).map(x => caches.delete(x)))).then(() => self.clients.claim())));
self.addEventListener('fetch', e => {{
  if (e.request.method !== 'GET' || new URL(e.request.url).origin !== location.origin) return;
  const get = e.request.mode === 'navigate' ? fetch(e.request).catch(() => caches.match('./'))
    : caches.match(e.request, {{ ignoreSearch: true }}).then(r => r || fetch(e.request));
  e.respondWith(get.then(shared));
}});
""")
# лицензия и исходный код этой же версии лежат рядом с движком (GPL-3.0, раздел 6)
import zipfile
ROOT = WEB.parent
shutil.copy(ROOT / "LICENSE", OUT / "license.txt")
shutil.copy(WEB / "third-party.txt", OUT / "third-party.txt")
KEEP = {".cpp", ".h", ".py", ".js", ".sh", ".html", ".txt", ".json", ".md"}
source = [ROOT / n for n in ("LICENSE", "THIRD_PARTY.md", "README.md", "Makefile", "requirements.txt")]
source += [f for d in ("src", "tests", "tools", "book") for f in sorted((ROOT / d).rglob("*")) if f.is_file() and f.suffix in KEEP]
source += [WEB / n for n in ("api.cpp", "index.src.html", "bot.src.html", "build.sh", "site.py", "third-party.txt")]
with zipfile.ZipFile(OUT / "lemma-src.zip", "w", zipfile.ZIP_DEFLATED) as z:
    for f in source:
        z.write(f, "lemma/" + f.relative_to(ROOT).as_posix())
print(*(f"{f.stat().st_size:8} {f.relative_to(OUT)}" for f in sorted(OUT.rglob("*")) if f.is_file()), sep="\n")
