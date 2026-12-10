"""Where every tree, palm, cactus, boulder and snag stands.   python scatter.py  ->  assets/scatter.bin/.json"""
import os, sys, json
import numpy as np
from scipy.ndimage import map_coordinates, maximum_filter

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from worlddef import *
from noise import fbm, smooth

tz = np.load(os.path.join(ROOT, 'work', 'terrain.npz'))
relief = tz['relief']; water = tz['water']; lava = tz['lava']
light = np.fromfile(os.path.join(ROOT, 'assets', 'terrain_light.bin'), np.uint8).reshape(NZ, NX, 4) / 255.0
cam = np.load(os.path.join(ROOT, 'work', 'campath.npy'))
cam = cam[(cam[:, 0] > -3) & (cam[:, 0] < 27)]
rng = np.random.default_rng(5)

gz, gx = np.gradient(relief, CELL)
slope = np.hypot(gx, gz)
water_near = maximum_filter(water, size=15)
water_far = maximum_filter(water, size=45)


def samp(a, x, z, order=1):
    return map_coordinates(a, [(z - ZMIN) / CELL, (x - XMIN) / CELL], order=order, mode='nearest')


def jitter_grid(spacing, zlo=-4200, zhi=4200, xlo=-3000, xhi=3000):
    xs = np.arange(xlo, xhi, spacing); zs = np.arange(zlo, zhi, spacing * 0.866)
    X, Z = np.meshgrid(xs, zs)
    X = X + (np.arange(len(zs)) % 2)[:, None] * spacing * 0.5
    X = X.ravel() + rng.uniform(-0.42, 0.42, X.size) * spacing
    Z = Z.ravel() + rng.uniform(-0.42, 0.42, Z.size) * spacing
    r = np.sqrt((X / A) ** 2 + (Z / B) ** 2)
    keep = r < 0.972
    return X[keep], Z[keep]


W = {k: tz[k] for k in ('wj', 'wd', 'wa', 'ws', 'wv', 'wl')}
types = {}


def emit(name, X, Z, scale, tint, sink=0.3, height=0.0, half=0.0):
    """keep the flight clear, then record x y z scale yaw tint shadow ao"""
    y = dome(X, Z) + samp(relief, X, Z) - sink * scale
    ok = np.ones(len(X), bool)
    if height > 0:
        # anything tall and close under the camera's line is not planted
        for i in range(0, len(cam), 12):
            _, cx, cy, cz = cam[i]
            near = (np.abs(X - cx) < 14 + half * 1.6) & (np.abs(Z - cz) < 14 + half * 1.6)
            if near.any():
                hit = near & (np.hypot(X - cx, Z - cz) < 9 + half * scale) & (y + height * scale > cy - 7)
                ok &= ~hit
    X, y, Z, scale, tint = X[ok], y[ok], Z[ok], scale[ok], tint[ok]
    n = len(X)
    sh = samp(light[..., 0], X, Z); ao = samp(light[..., 1], X, Z)
    rec = np.stack([X, y, Z, scale, rng.uniform(0, 2 * np.pi, n), tint, sh, ao], 1).astype(np.float32)
    types[name] = np.concatenate([types.get(name, np.zeros((0, 8), np.float32)), rec])
    return n


def pick(X, Z, prob):
    return rng.random(len(X)) < np.clip(prob, 0, 1)


def land(X, Z, minrel=0.8, maxslope=1.4):
    return (samp(relief, X, Z) > minrel) & (samp(water, X, Z) < 0.25) & (samp(lava, X, Z) < 0.1) & (samp(slope, X, Z) < maxslope)


# ---- jungle: a closed canopy
X, Z = jitter_grid(9.6, 1300, 4200)
p = samp(W['wj'], X, Z) ** 2 * (0.97 - 0.5 * smooth(0.9, 1.5, samp(slope, X, Z)))
k = pick(X, Z, p) & land(X, Z, 1.0, 1.7)
X, Z = X[k], Z[k]
n1 = fbm(X / 260, Z / 260, 3)
s = np.exp(rng.normal(0, 0.18, len(X))) * (1.0 + 0.35 * n1)
tint = np.clip(0.5 + fbm(X / 120 + 9, Z / 120, 4) * 1.1 + rng.normal(0, 0.12, len(X)), 0, 0.999)
kind = rng.random(len(X))
near_w = samp(water_far, X, Z) > 0.5
palm = near_w & (kind < 0.13)
emer = (kind > 0.975)
for name, m in (('jungle_a', ~palm & ~emer & (rng.random(len(X)) < 0.55)),):
    pass
va = rng.random(len(X)) < 0.55
emit('broad_a', X[~palm & ~emer & va], Z[~palm & ~emer & va], s[~palm & ~emer & va], tint[~palm & ~emer & va], 0.8, 22, 7)
emit('broad_b', X[~palm & ~emer & ~va], Z[~palm & ~emer & ~va], s[~palm & ~emer & ~va], tint[~palm & ~emer & ~va], 0.8, 19, 8)
emit('emergent', X[emer & ~palm], Z[emer & ~palm], s[emer & ~palm], tint[emer & ~palm], 1.0, 38, 10)
emit('palm', X[palm], Z[palm], s[palm], tint[palm], 0.3, 17, 6)
# flowering crowns, a few
X, Z = jitter_grid(47, 1700, 4200)
k = pick(X, Z, samp(W['wj'], X, Z) * 0.35 * smooth(0.0, 0.25, fbm(X / 180, Z / 180 + 4, 3))) & land(X, Z)
emit('flower', X[k], Z[k], rng.uniform(0.9, 1.25, k.sum()), rng.random(k.sum()), 0.4, 25, 7)
# understory of ferns along the water, seen only close
X, Z = jitter_grid(4.2, 1750, 3500, -250, 520)
k = pick(X, Z, samp(W['wj'], X, Z) * 0.7 * (samp(water_far, X, Z) > 0.3)) & land(X, Z, 0.5)
emit('fern', X[k], Z[k], rng.uniform(0.7, 1.5, k.sum()), rng.random(k.sum()), 0.2)

# ---- the green that clings to the gorge walls: sown by the area of the face, not of the map
gzz, gxx = np.mgrid[0:NZ, 0:NX]
cx_ = XMIN + gxx * CELL; cz_ = ZMIN + gzz * CELL
wall = (slope > 1.0) & (W['wj'] > 0.3) & (water < 0.3) & (np.abs(cx_) < 700) & (cz_ > 1350) & (cz_ < 3400)
area = CELL * CELL * np.sqrt(1 + slope[wall] ** 2)
for name, per, lo, hi, sink in (('fern', 15.0, 1.2, 3.0, 0.5), ('broad_b', 62.0, 0.16, 0.42, 4.0)):
    n = rng.poisson(area / per)
    X = np.repeat(cx_[wall], n) + rng.uniform(-0.5, 0.5, n.sum()) * CELL
    Z = np.repeat(cz_[wall], n) + rng.uniform(-0.5, 0.5, n.sum()) * CELL
    clump = fbm(X / 34 + 2, Z / 34 + 7, 3) + fbm((X + samp(relief, X, Z)) / 13, Z / 13, 2) * 0.6
    fall_lane = (np.abs(X - WATERFALL[0]) < 30) & (Z > 1770) & (Z < 1880)
    k = pick(X, Z, smooth(-0.06, 0.2, clump)) & ~fall_lane
    emit(name, X[k], Z[k], rng.uniform(lo, hi, k.sum()), rng.uniform(0.1, 0.9, k.sum()), sink, 4 if name == 'fern' else 19, 3 if name == 'fern' else 8)

# ---- oasis palms and island palms
X, Z = jitter_grid(7.5, 1400, 1815, -80, 300)
k = pick(X, Z, 0.55 * (samp(water_near, X, Z) > 0.5)) & land(X, Z, 5.0) & (samp(water, X, Z) < 0.2)
emit('palm', X[k], Z[k], rng.uniform(0.65, 1.05, k.sum()), rng.random(k.sum()), 0.3, 17, 6)
X, Z = jitter_grid(11, -4200, -3200)
k = pick(X, Z, samp(W['wl'], X, Z) * 0.6) & land(X, Z, 1.6, 0.8) & (samp(relief, X, Z) < 26)
emit('palm', X[k], Z[k], rng.uniform(0.6, 1.1, k.sum()), rng.random(k.sum()), 0.3, 17, 6)
X, Z = jitter_grid(9, -4200, -3200)
k = pick(X, Z, samp(W['wl'], X, Z) * 0.92) & land(X, Z, 7.0, 2.6) & (samp(relief, X, Z) < 175)
emit('broad_b', X[k], Z[k], rng.uniform(0.38, 0.72, k.sum()), rng.uniform(0.2, 0.75, k.sum()), 0.8, 19, 8)

# ---- autumn wood
X, Z = jitter_grid(9.8, -1400, 400)
dens = smooth(-0.22, 0.12, fbm(X / 210 + 3, Z / 210, 4))
k = pick(X, Z, samp(W['wa'], X, Z) ** 1.5 * (0.34 + 0.66 * dens)) & land(X, Z, 1.2, 1.9)
X, Z = X[k], Z[k]
s = np.exp(rng.normal(-0.12, 0.2, len(X)))
tint = np.clip(0.5 + fbm(X / 85 + 19, Z / 85, 4) * 1.25 + rng.normal(0, 0.13, len(X)), 0, 0.999)
conif = (fbm(X / 150 + 40, Z / 150, 3) > 0.16)
emit('autumn', X[~conif], Z[~conif], s[~conif], tint[~conif], 0.6, 17, 6)
emit('pine', X[conif], Z[conif], s[conif] * 0.9, tint[conif] * 0.35, 0.8, 21, 4)

# ---- pines up into the snow
X, Z = jitter_grid(9.0, -2700, -900)
alt = samp(relief, X, Z)
dens = smooth(-0.05, 0.25, fbm(X / 190 + 13, Z / 190, 4))
k = pick(X, Z, samp(W['ws'], X, Z) * dens * smooth(330, 210, alt) * 0.9) & land(X, Z, 2.0, 1.15)
emit('snowpine', X[k], Z[k], np.exp(rng.normal(-0.15, 0.22, k.sum())), rng.random(k.sum()), 0.8, 21, 4)

# ---- desert: cactus, brush, boulders
X, Z = jitter_grid(34, -100, 1750)
k = pick(X, Z, samp(W['wd'], X, Z) * 0.34 * smooth(-0.1, 0.2, fbm(X / 240 + 1, Z / 240, 3))) & land(X, Z, 5, 0.55)
emit('cactus', X[k], Z[k], rng.uniform(0.6, 1.25, k.sum()), rng.random(k.sum()), 0.3, 13, 3)
X, Z = jitter_grid(11, -100, 1750)
k = pick(X, Z, samp(W['wd'], X, Z) * 0.16 * smooth(0.0, 0.25, fbm(X / 150 + 8, Z / 150, 3))) & land(X, Z, 5, 0.6)
emit('shrub', X[k], Z[k], rng.uniform(0.6, 1.6, k.sum()), rng.random(k.sum()), 0.25)
X, Z = jitter_grid(21, -200, 1750)
k = pick(X, Z, samp(W['wd'], X, Z) * (0.03 + 0.25 * smooth(0.25, 0.7, samp(slope, X, Z)))) & land(X, Z, 5, 1.6)
emit('rock_sand', X[k], Z[k], rng.pareto(2.4, k.sum()) * 1.4 + 1.0, rng.random(k.sum()), 0.35, 1.4, 1.4)

# ---- boulders elsewhere
X, Z = jitter_grid(17, -3500, 4200)
wr = samp(W['ws'], X, Z) * 0.07 + samp(W['wv'], X, Z) * 0.16 + samp(W['wa'], X, Z) * 0.05 + samp(W['wj'], X, Z) * 0.015
wr = wr + 0.5 * (samp(water_near, X, Z) > 0.5) * (samp(slope, X, Z) > 0.05)
k = pick(X, Z, wr) & (samp(water, X, Z) < 0.6) & (samp(lava, X, Z) < 0.05) & (samp(relief, X, Z) > -1.5)
sc = rng.pareto(2.2, k.sum()) * 1.3 + 0.9
emit('rock', X[k], Z[k], np.minimum(sc, 14), rng.random(k.sum()), 0.35, 1.4, 1.4)

# ---- charred snags by the fire
X, Z = jitter_grid(24, -3500, -2350)
k = pick(X, Z, samp(W['wv'], X, Z) * 0.22 * smooth(0.0, 0.2, fbm(X / 200 + 6, Z / 200, 3))) & land(X, Z, 3, 0.9)
emit('snag', X[k], Z[k], rng.uniform(0.6, 1.3, k.sum()), rng.random(k.sum()), 0.4, 15, 3)

# ---- write
off = 0
index = {}
blob = []
for name, a in types.items():
    index[name] = dict(off=off, n=len(a))
    off += len(a) * 32
    blob.append(a)
    print('%-10s %7d' % (name, len(a)))
os.makedirs(os.path.join(ROOT, 'assets'), exist_ok=True)
np.concatenate(blob).tofile(os.path.join(ROOT, 'assets', 'scatter.bin'))
json.dump(index, open(os.path.join(ROOT, 'assets', 'scatter.json'), 'w'))
print('total', off // 32)
