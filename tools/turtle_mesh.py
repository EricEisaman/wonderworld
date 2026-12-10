"""Sculpt the head and neck as a distance field and pull a mesh out of it.   -> assets/turtle.bin/.json"""
import os, sys, json, time
import numpy as np
from skimage.measure import marching_cubes

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
EYE = np.array([408.0, 2362.0, -5840.0])
EYE_R = 122.0
H = 8.0
t0 = time.time()


def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b + (a - b) * h - k * h * (1 - h)


def smax(a, b, k):
    return -smin(-a, -b, k)


def ellipsoid(x, y, z, c, r):
    px, py, pz = x - c[0], y - c[1], z - c[2]
    k0 = np.sqrt((px / r[0]) ** 2 + (py / r[1]) ** 2 + (pz / r[2]) ** 2)
    k1 = np.sqrt((px / r[0] ** 2) ** 2 + (py / r[1] ** 2) ** 2 + (pz / r[2] ** 2) ** 2)
    return k0 * (k0 - 1) / np.maximum(k1, 1e-9)


def capsule(x, y, z, a, b, ra, rb, sx=1.0):
    """a round cone; sx > 1 widens it sideways"""
    a = np.array(a, float); b = np.array(b, float)
    d = b - a
    px, py, pz = (x - a[0]) / sx, y - a[1], z - a[2]
    dx = d[0] / sx
    t = np.clip((px * dx + py * d[1] + pz * d[2]) / (dx * dx + d[1] ** 2 + d[2] ** 2), 0, 1)
    return np.sqrt((px - t * dx) ** 2 + (py - t * d[1]) ** 2 + (pz - t * d[2]) ** 2) - (ra + (rb - ra) * t)


# ---- the neck: a spline with a thickness, folded where it bends
NECK_P = np.array([(0, -560, -2800), (0, -760, -3500), (0, -880, -4350), (0, -360, -5000), (0, 700, -5160),
                   (0, 1650, -5010), (0, 2200, -5120), (0, 2260, -5500)], float)
NECK_R = np.array([760, 700, 520, 495, 478, 455, 425, 400], float)


def catmull(P, n):
    out = []
    Q = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    for i in range(1, len(Q) - 2):
        p0, p1, p2, p3 = Q[i - 1], Q[i], Q[i + 1], Q[i + 2]
        for k in range(n):
            u = k / n
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u * u + (-p0 + 3 * p1 - 3 * p2 + p3) * u ** 3))
    out.append(P[-1])
    return np.array(out)


NP = catmull(NECK_P, 10)
NR = np.interp(np.linspace(0, 1, len(NP)), np.linspace(0, 1, len(NECK_R)), NECK_R)
NS = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(NP, axis=0), axis=1))])


def neck(x, y, z):
    best = np.full(x.shape, 1e9, np.float32)
    s_at = np.zeros(x.shape, np.float32)
    zlo, zhi = float(z.min()), float(z.max())
    for i in range(len(NP) - 1):
        a, b = NP[i], NP[i + 1]
        r = max(NR[i], NR[i + 1])
        if min(a[2], b[2]) - r - 400 > zhi or max(a[2], b[2]) + r + 400 < zlo:
            continue
        d = b - a
        px, py, pz = x - a[0], y - a[1], z - a[2]
        t = np.clip((px * d[0] + py * d[1] + pz * d[2]) / (d @ d), 0, 1)
        dist = np.sqrt((px - t * d[0]) ** 2 + (py - t * d[1]) ** 2 + (pz - t * d[2]) ** 2) - (NR[i] + (NR[i + 1] - NR[i]) * t)
        m = dist < best
        best = np.where(m, dist, best)
        s_at = np.where(m, NS[i] + (NS[i + 1] - NS[i]) * t, s_at)
    # heavy folds of skin
    total = NS[-1]
    env = np.clip((s_at - 600) / 500, 0, 1) * np.clip((total - 250 - s_at) / 500, 0, 1)
    wob = s_at + 55 * np.sin(x / 190.0) + 40 * np.sin(y / 233.0 + z / 307.0)
    fold = np.abs(np.sin(wob / 118.0))
    best = best + (14 * (1 - fold ** 0.35) - 4) * env + 9 * np.sin(wob / 41.0 + x / 90) * env * np.clip((s_at - total * 0.45) / 600, 0, 1)
    return best


def head(x, y, z):
    """x must already be |x|"""
    d = ellipsoid(x, y, z, (0, 2300, -5380), (505, 430, 640))
    d = smin(d, capsule(x, y, z, (0, 2290, -5560), (0, 2190, -6080), 400, 190, 1.08), 150)
    # beak: a hooked point
    d = smin(d, capsule(x, y, z, (0, 2200, -6060), (0, 2140, -6250), 192, 104), 60)
    d = smin(d, capsule(x, y, z, (0, 2150, -6235), (0, 1985, -6335), 100, 22), 40)
    # lower jaw
    jaw = capsule(x, y, z, (0, 1990, -5200), (0, 1925, -6040), 345, 120, 1.18)
    d = smin(d, jaw, 90)
    d = smin(d, ellipsoid(x, y, z, (262, 2095, -5340), (240, 265, 430)), 160)
    # brow and the bone round the eye
    d = smin(d, capsule(x, y, z, (372, 2518, -5550), (318, 2482, -6010), 82, 70), 120)
    d = smin(d, capsule(x, y, z, (368, 2200, -5640), (325, 2230, -6000), 66, 50), 90)
    # a swelling of bone for the eye to sit in
    d = smin(d, ellipsoid(x, y, z, (362, 2366, -5838), (122, 218, 244)), 100)
    ex, ey, ez = x - EYE[0], y - EYE[1], z - EYE[2]
    ring = np.sqrt((np.sqrt(ey ** 2 + (ez * 0.88) ** 2) - 158) ** 2 + (ex - 34) ** 2) - 34
    d = smin(d, ring, 80)
    # the socket
    sock = np.sqrt(ex ** 2 + ey ** 2 + ez ** 2) - (EYE_R + 8)
    sock = np.minimum(sock, capsule(x, y, z, EYE, EYE + (260, 0, -10), EYE_R + 4, EYE_R + 26))
    d = smax(d, -sock, 26)
    # nostrils
    nos = np.sqrt((x - 62) ** 2 + (y - 2262) ** 2 + (z + 6238) ** 2) - 30
    d = smax(d, -nos, 18)
    # mouth: a long groove curling down at the front
    my = np.interp(z, [-6330, -6230, -6080, -5800, -5500, -5320, -5200], [1985, 2040, 2028, 2032, 2058, 2105, 2150])
    inz = np.clip((z + 5200) / -120.0, 0, 1)
    d = d + 30 * np.exp(-((y - my) / 15.0) ** 2) * inz - 9 * np.exp(-((y - my - 34) / 22.0) ** 2) * inz
    return d


def sdf(x, y, z):
    ax = np.abs(x)
    n = neck(ax, y, z)
    far = z > -4300
    if np.all(far):
        return n
    h = head(ax, y, z)
    return smin(n, h, 190)


# ---------------------------------------------------------------- march (half, then mirrored)
xs = np.arange(-H * 2, 820, H, np.float32)
ys = np.arange(-1620, 2840, H, np.float32)
zs = np.arange(-6420, -2760, H, np.float32)
vol = np.empty((len(zs), len(ys), len(xs)), np.float32)
Y, X = np.meshgrid(ys, xs, indexing='ij')
for k in range(0, len(zs), 8):
    zz = zs[k:k + 8][:, None, None]
    shape = (len(zz), len(ys), len(xs))
    vol[k:k + 8] = sdf(np.broadcast_to(X, shape), np.broadcast_to(Y, shape), np.broadcast_to(zz, shape).astype(np.float32))
    if k % 80 == 0:
        print('slab', k, '/', len(zs), round(time.time() - t0, 1), flush=True)

v, f, _, _ = marching_cubes(vol, 0.0, spacing=(H, H, H))
del vol
verts = np.stack([v[:, 2] + xs[0], v[:, 1] + ys[0], v[:, 0] + zs[0]], 1).astype(np.float32)
# keep x >= 0, pulling the cut edge onto the middle plane
keep = np.all(verts[f][:, :, 0] > -H * 0.999, axis=1)
f = f[keep]
verts[:, 0] = np.maximum(verts[:, 0], 0)
used = np.unique(f)
remap = -np.ones(len(verts), np.int64); remap[used] = np.arange(len(used))
verts = verts[used]; f = remap[f]
print('half mesh', len(verts), len(f), round(time.time() - t0, 1))

# ---- normals from the field, and how shut-in each point is
E = 3.0


def batch(fn, P, size=60000):
    out = np.empty(len(P), np.float32)
    order = np.argsort(P[:, 2])
    for i in range(0, len(P), size):
        ids = order[i:i + size]
        q = P[ids]
        out[ids] = fn(q[:, 0], q[:, 1], q[:, 2])
    return out


grad = np.stack([batch(sdf, verts + np.array(o, np.float32)) - batch(sdf, verts - np.array(o, np.float32))
                 for o in ((E, 0, 0), (0, E, 0), (0, 0, E))], 1)
nrm = grad / np.maximum(np.linalg.norm(grad, axis=1, keepdims=True), 1e-6)
ao = np.ones(len(verts), np.float32)
for h, w in ((30, 0.30), (90, 0.34), (240, 0.34)):
    d = batch(sdf, verts + nrm.astype(np.float32) * h)
    ao -= w * np.clip(1 - d / h, 0, 1)
ao = np.clip(ao, 0, 1)
hw = np.clip((1.12 - np.sqrt(((verts[:, 1] - 2260) / 760.0) ** 2 + ((verts[:, 2] + 5620) / 900.0) ** 2)) / 0.4, 0, 1)

# the face of the mesh must wind the way its normals point
tri = verts[f]
fn = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
if np.sum(np.einsum('ij,ij->i', fn, nrm[f[:, 0]]) > 0) < len(f) / 2:
    f = f[:, ::-1]

# mirror
mv = verts.copy(); mv[:, 0] *= -1
mn = nrm.copy(); mn[:, 0] *= -1
V = np.concatenate([verts, mv]); N = np.concatenate([nrm, mn])
AO = np.concatenate([ao, ao]); HW = np.concatenate([hw, hw])
F = np.concatenate([f, f[:, ::-1] + len(verts)])
data = np.concatenate([V, N, AO[:, None], HW[:, None]], 1).astype(np.float32)
os.makedirs(os.path.join(ROOT, 'assets'), exist_ok=True)
with open(os.path.join(ROOT, 'assets', 'turtle.bin'), 'wb') as fh:
    fh.write(data.tobytes())
    fh.write(F.astype(np.uint32).tobytes())
json.dump(dict(nv=len(V), nf=len(F), eye=EYE.tolist(), eyeR=EYE_R), open(os.path.join(ROOT, 'assets', 'turtle.json'), 'w'))
print('mesh', len(V), len(F), round(time.time() - t0, 1))

# ---- does the flight ever run into it?
campath = os.path.join(ROOT, 'work', 'campath.npy')
if os.path.exists(campath):
    cam = np.load(campath)
    cam = cam[(cam[:, 0] > 25) & (cam[:, 0] < 34)]
    d = sdf(cam[:, 1].astype(np.float32), cam[:, 2].astype(np.float32), cam[:, 3].astype(np.float32))
    i = int(np.argmin(d))
    print('closest approach %.0f m at t=%.2f' % (d[i], cam[i, 0]))
    for t in (26.5, 27.0, 27.4, 28.0, 28.6, 29.2, 30.15, 31.0):
        j = int(np.searchsorted(cam[:, 0], t))
        print('  t=%.2f pos %s clear %.0f' % (t, np.round(cam[j, 1:]).astype(int), d[j]))
