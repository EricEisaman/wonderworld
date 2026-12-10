"""Renders chosen moments through the real page:  python stills.py 0,2.6,18.2 [--w 1920] [--spp 4] [--sheet name.jpg] [--js "..."]"""
import argparse, base64, io, os, sys, time
from playwright.sync_api import sync_playwright
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import serve

ap = argparse.ArgumentParser()
ap.add_argument('times')
ap.add_argument('--w', type=int, default=1280)
ap.add_argument('--spp', type=int, default=2)
ap.add_argument('--sheet', default='sheet.jpg')
ap.add_argument('--cols', type=int, default=3)
ap.add_argument('--tw', type=int, default=640)
ap.add_argument('--js', default=''); ap.add_argument('--q', default='')
ap.add_argument('--out', default=os.path.join(serve.ROOT, 'work', 'look'))
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
times = [float(x) for x in a.times.split(',')]
s, url = serve.start()
with sync_playwright() as pw:
    t0 = time.time()
    b, pg = serve.open_film(pw, url, a.w, a.spp, q=a.q)
    print('loaded in %.1fs on %s' % (time.time() - t0, pg.evaluate('film.gpu')))
    if a.js:
        print(pg.evaluate('(() => { %s })()' % a.js))
    shots = []
    for t in times:
        t1 = time.time()
        data = pg.evaluate('f => { film.showFrame(f); film.finish(); return film.png(); }', round(t * 60))
        im = Image.open(io.BytesIO(base64.b64decode(data.split(',')[1]))).convert('RGB')
        im.save(os.path.join(a.out, 't%05.2f.png' % t))
        shots.append((t, im))
        print('t=%.2f %.2fs' % (t, time.time() - t1))
    b.close()
s.shutdown()
cols = min(a.cols, len(shots))
th = a.tw * 9 // 16
sheet = Image.new('RGB', (cols * a.tw + (cols - 1) * 4, -(-len(shots) // cols) * (th + 4) - 4), (40, 40, 40))
for i, (t, im) in enumerate(shots):
    thumb = im.resize((a.tw, th), Image.LANCZOS)
    d = ImageDraw.Draw(thumb); d.rectangle([0, 0, 52, 16], fill=(0, 0, 0)); d.text((4, 3), '%.2f' % t, fill=(255, 255, 255))
    sheet.paste(thumb, ((i % cols) * (a.tw + 4), (i // cols) * (th + 4)))
path = os.path.join(a.out, a.sheet)
sheet.save(path, quality=92)
print(path)
