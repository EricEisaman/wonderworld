"""Counts flashes the way the broadcast guidance does: a rise and fall of at least 0.1 in relative luminance
(darker state under 0.8), on at least a quarter of the picture, no more than three in any one second.
    python flashscan.py video.mp4 [--plot out.png]"""
import sys, subprocess, numpy as np

path = sys.argv[1]
W, H = 192, 108
r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=r_frame_rate', '-of', 'csv=p=0', path], capture_output=True, text=True)
a, b = r.stdout.strip().strip(',').split('/')
fps = float(a) / float(b)
raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-vf', 'scale=%d:%d:flags=area' % (W, H), '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True, check=True).stdout
x = np.frombuffer(raw, np.uint8).reshape(-1, H, W, 3).astype(np.float32) / 255.0
lin = np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)
L = lin @ np.array([0.2126, 0.7152, 0.0722], np.float32)
n = len(L)

# per pixel: follow the last turning point; a transition is a move of 0.1 or more away from it
ref = L[0].copy()
dirn = np.zeros((H, W), np.int8)
up = np.zeros((n, H, W), bool); dn = np.zeros((n, H, W), bool)
for i in range(1, n):
    cur = L[i]
    u = (cur - ref >= 0.1) & (np.minimum(cur, ref) < 0.8) & (dirn != 1)
    d = (ref - cur >= 0.1) & (np.minimum(cur, ref) < 0.8) & (dirn != -1)
    up[i] = u; dn[i] = d
    dirn[u] = 1; dirn[d] = -1
    ref = np.where(u | d, cur, ref)
    ref = np.where(dirn == 1, np.maximum(ref, cur), ref)
    ref = np.where(dirn == -1, np.minimum(ref, cur), ref)
fu = up.reshape(n, -1).mean(1); fd = dn.reshape(n, -1).mean(1)
# an event: the share of the picture making the same move within three frames reaches a quarter
events = []
k = max(1, int(round(0.05 * fps)))
for sign, f in ((1, fu), (-1, fd)):
    roll = np.convolve(f, np.ones(k), 'same')
    i = 0
    while i < n:
        if roll[i] >= 0.25:
            j = i
            while j < n and roll[j] >= 0.25:
                j += 1
            events.append((i + int(np.argmax(roll[i:j])), sign, float(roll[i:j].max())))
            i = j
        else:
            i += 1
events.sort()
flashes = []
last = None
for e in events:
    if last is not None and last[1] == 1 and e[1] == -1:
        flashes.append(last[0] / fps); last = None
    elif e[1] == 1:
        last = e
worst = 0; at = 0
for t in flashes:
    c = sum(1 for s in flashes if t <= s < t + 1.0)
    if c > worst:
        worst, at = c, t
print('%d frames at %.0f fps' % (n, fps))
print('large-area flashes at:', ', '.join('%.2f' % t for t in flashes))
print('most in any one second: %d (from %.2f s)  %s' % (worst, at, 'OK' if worst <= 3 else 'TOO MANY'))
m = L.reshape(n, -1).mean(1)
print('mean luminance: median %.4f, max %.3f at %.2f s' % (np.median(m), m.max(), m.argmax() / fps))
if '--plot' in sys.argv:
    from PIL import Image, ImageDraw
    img = Image.new('RGB', (1700, 300), (10, 10, 14)); d = ImageDraw.Draw(img)
    pts = [(i * 1700 / n, 290 - min(m[i] / 0.6, 1) * 280) for i in range(n)]
    d.line(pts, fill=(200, 220, 255))
    for t in flashes:
        d.line([(t * fps * 1700 / n, 0), (t * fps * 1700 / n, 12)], fill=(255, 80, 60))
    img.save(sys.argv[sys.argv.index('--plot') + 1])
