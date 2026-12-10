"""Builds the world on the turtle's back: relief over the dome, biome weights, lava, water, baked sun
shadow and ambient occlusion.   python terrain.py   ->  assets/terrain_*.bin, work/terrain.png"""
import os, sys, json, time
import numpy as np
from numba import njit, prange
from scipy.ndimage import gaussian_filter, map_coordinates

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from worlddef import *
from noise import fbm, ridged, smooth

t0 = time.time()
x = XMIN + np.arange(NX) * CELL
z = ZMIN + np.arange(NZ) * CELL
X, Z = np.meshgrid(x, z)              # [iz, ix]
R = np.sqrt((X / A) ** 2 + (Z / B) ** 2)

# flight corridor in x as a function of z (the camera clock uses the same table)
PATH_Z = np.array([-4400, -3900, -3400, -2900, -2500, -2200, -1700, -1250, -900, -600, -300, 100, 400, 800, 1200, 1500, 1800, 2150, 2500, 2900, 3300, 3900, 4400], float)
PATH_X = np.array([0, 0, -50, 40, 90, 140, 60, -120, None, None, None, -170, -130, -60, 10, 80, 110, None, None, None, -40, -20, 0], dtype=object)
for i, pz in enumerate(PATH_Z):
    if PATH_X[i] is None:
        PATH_X[i] = float(river_x(pz)) if pz > 0 else float(autumn_river_x(pz))
PATH_X = PATH_X.astype(float)
from scipy.interpolate import PchipInterpolator
path_x = PchipInterpolator(PATH_Z, PATH_X)
PX = path_x(Z)
D_PATH = np.abs(X - PX)

# ---------------------------------------------------------------- biome weights
near_path = 0.35 + 0.65 * smooth(60, 700, D_PATH)
warp = (620 * fbm(X / 1050 + 3.1, Z / 1050) + 260 * fbm(X / 340, Z / 340 + 9.4) + 70 * fbm(X / 90 + 2, Z / 90, 4)) * near_path
ZW = Z + warp
# the jungle ends in a sharp escarpment at the falls
wall = np.exp(-((X - WATERFALL[0]) / 620.0) ** 2)
ZJ = ZW * (1 - wall) + (Z + 22 * fbm(X / 90, Z / 90) + 55 * fbm(X / 260 + 5, 0.3 + X * 0) * smooth(60, 260, np.abs(X - WATERFALL[0]))) * wall


def above(zz, border, w):
    return smooth(border - w, border + w, zz)


wj = above(ZJ, Z_JD, 110 - 92 * wall)
wd = above(ZW, Z_DA, 130) * (1 - wj)
wa = above(ZW, Z_AS, 130) * (1 - wj) * (1 - above(ZW, Z_DA, 130))
ws = above(ZW, Z_SV, 130) * (1 - above(ZW, Z_AS, 130)) * (1 - wj)
wv = above(ZW, Z_VL, 120) * (1 - above(ZW, Z_SV, 130)) * (1 - wj)
wl = (1 - above(ZW, Z_VL, 120)) * (1 - wj)
tot = wj + wd + wa + ws + wv + wl
wj, wd, wa, ws, wv, wl = [w / tot for w in (wj, wd, wa, ws, wv, wl)]
print('weights', time.time() - t0)

# ---------------------------------------------------------------- relief per biome
# jungle: steep green hills
hj = 55 + 120 * fbm(X / 620, Z / 620, 6) + 130 * (ridged(X / 540 + 7, Z / 540, 6) - 0.35) + 14 * fbm(X / 90, Z / 90, 4)
hj = np.maximum(hj, 6 + 6 * fbm(X / 70, Z / 70, 3))

# desert: a high plateau with dunes and flat-topped buttes
wx_ = X + 120 * fbm(X / 520, Z / 520, 4); wz_ = Z + 120 * fbm(X / 520 + 4, Z / 520 + 8, 4)


def dune_field(wavelength, ang, seed):
    u = (wx_ * np.cos(ang) + wz_ * np.sin(ang)) / wavelength + 1.3 * fbm(X / (wavelength * 1.7) + seed, Z / (wavelength * 1.7), 3)
    f = u - np.floor(u)
    crest = 0.74
    prof = np.where(f < crest, (f / crest) ** 1.6, ((1 - f) / (1 - crest)) ** 1.15)
    return prof


amp = np.clip(0.75 + 0.9 * fbm(X / 700 + 11, Z / 700, 3), 0.25, 1.4)
dunes = 46 * dune_field(270.0, 1.32, 0.0) * amp + 9 * dune_field(78.0, 1.9, 3.0) * amp
hd = 185 + 28 * fbm(X / 900, Z / 900, 4) + dunes
mesa_n = fbm(X / 430 + 31, Z / 430 + 2, 5)
mesa = smooth(0.17, 0.23, mesa_n + 0.03 * fbm(X / 60, Z / 60, 4)) * smooth(150, 330, D_PATH)
mesa_h = 120 + 90 * smooth(0.28, 0.34, mesa_n) + 8 * fbm(X / 40, Z / 40, 3)
hd = hd * (1 - mesa) + (185 + mesa_h) * mesa

# autumn: soft hills round a river
ha = 62 + 95 * fbm(X / 480 + 1, Z / 480 + 3, 6) + 70 * (ridged(X / 700, Z / 700 + 11, 5) - 0.35)
ha = np.maximum(ha, 9.0)

# snow: sharp ranges
m = ridged(X / 760 + 2.2, Z / 760 + 8.8, 7)
big = smooth(0.0, 0.55, 0.5 + fbm(X / 1300, Z / 1300 + 5, 3))
hs = 90 + 640 * np.clip(m - 0.18, 0, None) ** 1.25 * (0.55 + 0.6 * big) + 26 * fbm(X / 130, Z / 130, 4)
# two great peaks flanking the pass
for (px_, pz_, hh, rr) in ((-640.0, -1900.0, 420.0, 520.0), (820.0, -1650.0, 360.0, 480.0), (-480.0, -2420.0, 230.0, 330.0)):
    d = np.hypot(X - px_, Z - pz_) / rr
    cone = np.clip(1 - d, 0, 1) ** 1.35 * hh * (0.75 + 0.5 * ridged(X / 190 + pz_, Z / 190, 5))
    hs = np.maximum(hs, 70 + cone)

# volcanic: black plains and the cone
hv = 55 + 30 * fbm(X / 260, Z / 260, 5) + 20 * (ridged(X / 150 + 9, Z / 150, 5) - 0.4)
dv = np.hypot(X - VOLCANO[0], Z - VOLCANO[1])
ang = np.arctan2(Z - VOLCANO[1], X - VOLCANO[0])
gully = ridged(ang * 7.0 + 0.6 * fbm(X / 220, Z / 220, 3), dv / 900.0, 4)
cone = 520 * np.clip(1 - dv / 700.0, 0, 1) ** 1.55 * (1 - 0.16 * gully * smooth(80, 260, dv))
crater_r = 105.0
cone = np.where(dv < crater_r, cone - 95 * (1 - (dv / crater_r) ** 2), cone)
cone += 14 * np.exp(-((dv - crater_r) / 26.0) ** 2) * (1 + fbm(ang * 9.0, dv / 50, 3))
hv_all = hv + cone

# lagoon: turquoise shallows, reefs and green islets
hl = -7.5 + 11 * fbm(X / 230 + 3, Z / 230, 5) + 2.2 * fbm(X / 40, Z / 40, 3)
isl = fbm(X / 330 + 50, Z / 330 + 9, 5)
hl = hl + smooth(0.13, 0.36, isl) * 55 * smooth(70, 210, D_PATH)
# karst towers standing out of the shallows, placed where the flight can pass between them
STACKS = [(-165, -3570, 52, 118), (135, -3650, 40, 84), (-290, -3770, 82, 150), (215, -3835, 54, 112), (-118, -3925, 30, 52),
          (350, -3690, 88, 96), (-440, -3600, 96, 126), (150, -4025, 34, 66), (-215, -4065, 44, 78), (430, -3905, 68, 100),
          (-560, -3880, 78, 92), (620, -3760, 90, 110)]
warpx = X + 22 * fbm(X / 60 + 7, Z / 60, 4); warpz = Z + 22 * fbm(X / 60, Z / 60 + 31, 4)
for sx, sz, sr, sh_ in STACKS:
    d = np.hypot(warpx - sx, warpz - sz)
    apron = -1.0 + 4.2 * smooth(sr * 2.3, sr * 1.25, d)
    hl = np.where(d < sr * 2.3, np.maximum(hl, apron), hl)
    top = sh_ * (0.86 + 0.28 * fbm(X / 34 + sx, Z / 34, 4)) * smooth(sr * 1.12, sr * 0.66, d) ** 0.75
    hl = np.where(d < sr * 1.12, np.maximum(hl, 2.0 + top), hl)
reef = np.exp(-((R - 0.915) / 0.012) ** 2)
hl = np.maximum(hl, reef * (-1.2 + 4.5 * fbm(X / 55, Z / 55, 4)) + (1 - reef) * (-60))

relief = wj * hj + wd * hd + wa * ha + ws * hs + wv * hv_all + wl * hl
relief += wj * 0  # (kept explicit: each biome owns its own base height)
print('relief', time.time() - t0)

# the volcano keeps its shape across the border blend
relief = np.where(dv < 700, np.maximum(relief, 55 + cone * smooth(700, 480, dv)), relief)
claim = smooth(640, 430, dv)
wv = np.maximum(wv, claim)
rest = (wj + wd + wa + ws + wl)
scale_rest = np.clip(1 - wv, 0, 1) / np.maximum(rest, 1e-6)
wj, wd, wa, ws, wl = [w * np.where(claim > 0, scale_rest, 1.0) for w in (wj, wd, wa, ws, wl)]


# ---------------------------------------------------------------- hydraulic erosion (droplets)
@njit(cache=True)
def erode(h, mask, n, seed, ins, cap_k, dep_k, ero_k, evap, maxlife):
    np.random.seed(seed)
    nz, nx = h.shape
    dep_map = np.zeros_like(h)
    for it in range(n):
        px = np.random.random() * (nx - 3) + 1
        pz = np.random.random() * (nz - 3) + 1
        if np.random.random() > mask[int(pz), int(px)]:
            continue
        dx = 0.0; dz = 0.0; vel = 1.0; water = 1.0; sed = 0.0
        for life in range(maxlife):
            ix = int(px); iz = int(pz); fx = px - ix; fz = pz - iz
            h00 = h[iz, ix]; h10 = h[iz, ix + 1]; h01 = h[iz + 1, ix]; h11 = h[iz + 1, ix + 1]
            gx = (h10 - h00) * (1 - fz) + (h11 - h01) * fz
            gz = (h01 - h00) * (1 - fx) + (h11 - h10) * fx
            hold = h00 * (1 - fx) * (1 - fz) + h10 * fx * (1 - fz) + h01 * (1 - fx) * fz + h11 * fx * fz
            dx = dx * ins - gx * (1 - ins); dz = dz * ins - gz * (1 - ins)
            ln = np.sqrt(dx * dx + dz * dz)
            if ln < 1e-9:
                break
            dx /= ln; dz /= ln
            px += dx; pz += dz
            if px < 1 or px >= nx - 2 or pz < 1 or pz >= nz - 2:
                break
            jx = int(px); jz = int(pz); gx_ = px - jx; gz_ = pz - jz
            hnew = h[jz, jx] * (1 - gx_) * (1 - gz_) + h[jz, jx + 1] * gx_ * (1 - gz_) + h[jz + 1, jx] * (1 - gx_) * gz_ + h[jz + 1, jx + 1] * gx_ * gz_
            dh = hnew - hold
            cap = max(-dh, 0.05) * vel * water * cap_k
            if sed > cap or dh > 0:
                amt = min(dh, sed) if dh > 0 else (sed - cap) * dep_k
                sed -= amt
                h[iz, ix] += amt * (1 - fx) * (1 - fz); h[iz, ix + 1] += amt * fx * (1 - fz)
                h[iz + 1, ix] += amt * (1 - fx) * fz; h[iz + 1, ix + 1] += amt * fx * fz
                dep_map[iz, ix] += amt
            else:
                amt = min((cap - sed) * ero_k, -dh)
                for oz in range(-1, 3):
                    for ox in range(-1, 3):
                        qz = iz + oz; qx = ix + ox
                        if 0 <= qz < nz and 0 <= qx < nx:
                            wx = max(0.0, 1.6 - np.hypot(ox - fx, oz - fz))
                            h[qz, qx] -= amt * wx * 0.2326
                sed += amt
            vel = np.sqrt(max(vel * vel - dh * 0.8, 0.01))
            vel = min(vel, 6.0)
            water *= (1 - evap)
    return dep_map


# work in cell units so slopes mean something
hh = (relief / CELL).copy()
emask = np.clip(wj * 0.9 + ws * 1.0 + wa * 0.55 + wv * 0.45 + wd * 0.06, 0, 1) * smooth(1.02, 0.97, R)
before = hh.copy()
dep = erode(hh, emask, 1_500_000, 3, 0.07, 3.2, 0.22, 0.32, 0.018, 64)
delta = gaussian_filter(hh - before, 0.6)
relief = (before + delta) * CELL
dep = gaussian_filter(dep, 1.5)
print('erosion', time.time() - t0, 'range', relief.min(), relief.max())

# ---------------------------------------------------------------- carved things (after erosion, so they stay clean)
water_mask = np.zeros_like(relief)


def carve(center_x, zlo, zhi, half, bank, depth, fadez=90.0):
    """a river: bed below sea level (relief 0), soft banks"""
    global relief, water_mask
    d = np.abs(X - center_x) + 9 * fbm(X / 45, Z / 45 + 2, 3)
    along = smooth(zlo - fadez, zlo + fadez, Z) * smooth(zhi + 1, zhi - fadez * 0.25, Z)
    k = smooth(half + bank, half, d) * along
    shore = np.minimum(relief, 2.0 + np.clip(d - half, 0, None) * 0.55)
    relief = relief * (1 - k) + shore * k
    k2 = smooth(half + 3, half - 14, d) * along
    relief = relief * (1 - k2) + (-depth) * k2
    water_mask = np.maximum(water_mask, k2)


# jungle river and plunge pool
carve(river_x(Z), 2000.0 - 150, 4300.0, 34.0, 120.0, 5.0, 60.0)
carve(river_x(Z), 1850.0, 2120.0, 34.0, 90.0, 5.0, 40.0)
pool = np.hypot((X - WATERFALL[0]), (Z - (WATERFALL[1] + 105)) * 1.15) + 10 * fbm(X / 40, Z / 40, 3)
k = smooth(125, 95, pool)
relief = relief * (1 - k) + np.minimum(relief, -7.0) * k
water_mask = np.maximum(water_mask, k)
# keep the cliff foot and lip crisp
lip = smooth(240, 90, np.abs(X - WATERFALL[0]))
cliffz = Z - WATERFALL[1]
face_lo = smooth(26, 4, cliffz) * smooth(-420, -300, cliffz) * lip
top = np.maximum(relief, 188 + 6 * fbm(X / 50, Z / 50, 3))
relief = relief * (1 - face_lo) + top * face_lo
foot = smooth(12, 40, cliffz) * smooth(300, 140, cliffz) * smooth(170, 90, np.abs(X - WATERFALL[0]))
relief = relief * (1 - foot) + np.minimum(relief, 10.0 - 15 * smooth(60, 35, np.abs(X - WATERFALL[0]))) * foot

# oasis stream feeding the falls: sits on the plateau, so its water is a mask, not sea level
oasis_x = WATERFALL[0] + 45 * np.sin((Z - WATERFALL[1]) / 120.0)
od = np.abs(X - oasis_x)
oalong = smooth(1380, 1480, Z) * smooth(WATERFALL[1] + 3, WATERFALL[1] - 8, Z)
k = smooth(70, 20, od) * oalong
relief = relief * (1 - k) + np.minimum(relief, 182.0 + np.clip(od - 20, 0, None) * 0.4) * k
oasis = smooth(24, 15, od) * oalong
relief = relief * (1 - oasis) + 181.0 * oasis

# autumn river and a lake
carve(autumn_river_x(Z), -1160.0, -150.0, 28.0, 140.0, 4.0, 90.0)
lake = np.hypot((X + 520) * 0.8, Z + 560) + 45 * fbm(X / 160, Z / 160 + 3, 4)
k = smooth(300, 210, lake)
relief = relief * (1 - k) + np.minimum(relief, -6.0) * k
water_mask = np.maximum(water_mask, k)

# the corridor the camera flies: nothing may stand in it
floor_z = np.array([-4400, -3700, -3300, -2950, -2560, -2300, -2050, -1750, -1400, -1100, -200, 100, 500, 800, 1200, 1480], float)
floor_h = np.array([0, 5, 70, 110, 120, 335, 300, 205, 120, 70, 100, 190, 205, 200, 196, 196], float)
floor = np.interp(Z, floor_z, floor_h)
cap = floor + np.clip(D_PATH - 70, 0, None) * 0.85 + 6 * fbm(X / 60, Z / 60, 3)
corr = smooth(-3500, -3200, Z) * smooth(1650, 1450, Z)
relief = relief * (1 - corr) + np.minimum(relief, cap) * corr
# the pass itself is a saddle: raise a floor so the ridge exists to crest
ridge = smooth(260, 60, np.abs(Z + 2300)) * smooth(900, 200, D_PATH)
relief = np.maximum(relief, ridge * (296 + 40 * ridged(X / 120, Z / 120, 4)) - (1 - ridge) * 100)

# the arch stands on flat sand
dar = np.hypot(X - ARCH[0], (Z - ARCH[1]) * 1.6)
k = smooth(260, 140, dar)
relief = relief * (1 - k) + (192 + 4 * fbm(X / 90, Z / 90, 3)) * k

# lava: a lake in the crater and rivers that run down
lava = smooth(crater_r * 0.74, crater_r * 0.60, dv)
crater_floor = relief[int((VOLCANO[1] - ZMIN) / CELL), int((VOLCANO[0] - XMIN) / CELL)]
relief = np.where(dv < crater_r * 0.74, crater_floor + 6, relief)
relief_s = gaussian_filter(relief, 3.0)
rng = np.random.default_rng(11)
gz_, gx_ = np.gradient(relief_s)
lava_pts = []
starts = [2.2, 2.95, 4.1, 1.35, 0.35, 5.3, 4.9, 0.95]
for si, a0 in enumerate(starts):
    px_ = (VOLCANO[0] + np.cos(a0) * (crater_r + 6) - XMIN) / CELL
    pz_ = (VOLCANO[1] + np.sin(a0) * (crater_r + 6) - ZMIN) / CELL
    vx, vz = np.cos(a0), np.sin(a0)
    for step in range(900):
        ix, iz = int(px_), int(pz_)
        if not (2 < ix < NX - 3 and 2 < iz < NZ - 3):
            break
        gx = gx_[iz, ix]; gz = gz_[iz, ix]
        gl = np.hypot(gx, gz) + 1e-9
        wob = 1.25 * float(fbm(np.array(px_ / 17.0 + si * 3.1), np.array(pz_ / 17.0), 3))
        vx = 0.74 * vx - 0.2 * gx / gl + 0.16 * np.cos(a0 + 3.2 * wob) + rng.normal(0, 0.12)
        vz = 0.74 * vz - 0.2 * gz / gl + 0.16 * np.sin(a0 + 3.2 * wob) + rng.normal(0, 0.12)
        l = np.hypot(vx, vz) + 1e-9
        vx /= l; vz /= l
        px_ += vx; pz_ += vz
        wz_here = wv[iz, ix] + wl[iz, ix] * 0.0
        if wz_here < 0.35 and np.hypot(px_ * CELL + XMIN - VOLCANO[0], pz_ * CELL + ZMIN - VOLCANO[1]) > 450:
            break
        lava_pts.append((pz_, px_, min(1.0 + step / 120.0, 3.2) * (1.15 if si < 4 else 0.8)))
for pz_, px_, w in lava_pts:
    r = int(w * 2.2) + 1
    iz, ix = int(round(pz_)), int(round(px_))
    zz, xx = np.mgrid[iz - r:iz + r + 1, ix - r:ix + r + 1]
    ok = (zz >= 0) & (zz < NZ) & (xx >= 0) & (xx < NX)
    d = np.hypot(zz - pz_, xx - px_)
    v = np.clip(1.4 - d / w, 0, 1)
    np.maximum.at(lava, (zz[ok], xx[ok]), v[ok])
# lava pools on the plain
pools = smooth(0.30, 0.40, fbm(X / 150 + 77, Z / 150 + 1, 4)) * wv * smooth(520, 700, dv) * smooth(60, 120, D_PATH)
lava = np.maximum(lava, pools)
lava = np.clip(gaussian_filter(lava, 0.7), 0, 1)
relief -= 3.5 * lava * smooth(crater_r, crater_r * 1.2, dv)

# sea level water: wherever the land dips below the shell's own surface
sea = smooth(0.4, -0.6, relief)
water_mask = np.maximum(water_mask * smooth(1.0, -0.5, relief), sea)
water_mask = np.maximum(water_mask, oasis)

# the lip of the shell: rock, and notches where the lagoon spills over
rim_h = 5 + 9 * fbm(X / 90, Z / 90 + 4, 4)
theta = np.arctan2(Z / B, X / A)
spill = smooth(0.0, 0.30, fbm(theta * 6.0 + 0.4 * fbm(X / 200, Z / 200, 3), 0.37 + theta * 0, 3)) * wl
spill = np.maximum(spill, smooth(130, 60, D_PATH) * smooth(-3000, -3600, Z))
rim_h = np.where(spill > 0.5, -1.2, rim_h)
k = smooth(0.945, 0.985, R)
relief = relief * (1 - k) + rim_h * k
water_mask = np.where(k > 0.5, (relief < 0) * 1.0, water_mask)
print('carved', time.time() - t0)

relief = relief.astype(np.float32)
D = dome(X, Z)
H = D + relief


# ---------------------------------------------------------------- baked sun shadow and ambient occlusion
@njit(cache=True, parallel=True)
def sun_shadow(h, sx, sy, sz, cell):
    nz, nx = h.shape
    out = np.ones((nz, nx))
    hl = np.hypot(sx, sz)
    dx = sx / hl; dz = sz / hl; slope = sy / hl
    for iz in prange(nz):
        for ix in range(nx):
            y0 = h[iz, ix] + 3.0
            s = 1.0; t = cell * 1.5
            for k in range(160):
                px = ix + dx * t / cell; pz = iz + dz * t / cell
                if px < 0 or px >= nx - 1 or pz < 0 or pz >= nz - 1:
                    break
                jx = int(px); jz = int(pz); fx = px - jx; fz = pz - jz
                hh_ = h[jz, jx] * (1 - fx) * (1 - fz) + h[jz, jx + 1] * fx * (1 - fz) + h[jz + 1, jx] * (1 - fx) * fz + h[jz + 1, jx + 1] * fx * fz
                c = (y0 + slope * t - hh_) / (t * 0.045)
                if c < s:
                    s = c
                    if s <= 0:
                        s = 0.0
                        break
                t += max(cell, t * 0.035)
                if t > 3200:
                    break
            out[iz, ix] = s
    return out


@njit(cache=True, parallel=True)
def ambient(h, cell):
    nz, nx = h.shape
    out = np.ones((nz, nx))
    for iz in prange(nz):
        for ix in range(nx):
            y0 = h[iz, ix] + 0.5
            acc = 0.0
            for d in range(10):
                a = d * 0.62831853 + 0.17
                dx = np.cos(a); dz = np.sin(a)
                best = 0.0
                t = cell
                for k in range(12):
                    jx = int(round(ix + dx * t / cell)); jz = int(round(iz + dz * t / cell))
                    if jx < 0 or jx >= nx or jz < 0 or jz >= nz:
                        break
                    s = (h[jz, jx] - y0) / t
                    if s > best:
                        best = s
                    t *= 1.45
                acc += best / np.sqrt(1 + best * best)
            out[iz, ix] = 1.0 - acc / 10.0
    return out


shadow = sun_shadow(H.astype(np.float64), SUN[0], SUN[1], SUN[2], CELL)
ao = ambient(H.astype(np.float64), CELL)
shadow = gaussian_filter(shadow, 0.8)
print('light', time.time() - t0)

# ---------------------------------------------------------------- write
out = os.path.join(ROOT, 'assets')
os.makedirs(out, exist_ok=True)
os.makedirs(os.path.join(ROOT, 'work'), exist_ok=True)
np.ascontiguousarray(relief, np.float32).tofile(os.path.join(out, 'terrain_relief.bin'))


def rgba(a, b, c, d):
    return (np.clip(np.stack([a, b, c, d], -1), 0, 1) * 255 + 0.5).astype(np.uint8)


rgba(wj, wd, wa, ws).tofile(os.path.join(out, 'terrain_ma.bin'))
rgba(wv, wl, lava, water_mask).tofile(os.path.join(out, 'terrain_mb.bin'))
dep_n = np.clip(gaussian_filter(dep, 1.0) / (np.percentile(dep, 99.3) + 1e-9), 0, 1)
rgba(shadow, ao, dep_n, np.clip(spill * smooth(0.9, 0.96, R), 0, 1)).tofile(os.path.join(out, 'terrain_light.bin'))
json.dump(dict(nx=NX, nz=NZ, xmin=XMIN, zmin=ZMIN, cell=CELL, a=A, b=B, hd=HD, sun=SUN.tolist()),
          open(os.path.join(out, 'terrain.json'), 'w'))
np.savez_compressed(os.path.join(ROOT, 'work', 'terrain.npz'), relief=relief, wj=wj.astype(np.float32), wd=wd.astype(np.float32),
                    wa=wa.astype(np.float32), ws=ws.astype(np.float32), wv=wv.astype(np.float32), wl=wl.astype(np.float32),
                    lava=lava.astype(np.float32), water=water_mask.astype(np.float32), path_z=PATH_Z, path_x=PATH_X)

# ---------------------------------------------------------------- a map to look at
from PIL import Image
cols = np.array([[34, 92, 38], [214, 164, 92], [178, 90, 32], [228, 234, 244], [50, 40, 40], [40, 170, 170]], float)
rgb = sum(w[..., None] * c for w, c in zip((wj, wd, wa, ws, wv, wl), cols))
gzz, gxx = np.gradient(H, CELL)
nrm = np.dstack([-gxx, np.ones_like(H), -gzz]); nrm /= np.linalg.norm(nrm, axis=2, keepdims=True)
lam = np.clip(nrm @ SUN, 0, 1)
rgb = rgb * (0.28 + 0.95 * lam[..., None] * shadow[..., None]) * (0.5 + 0.5 * ao[..., None])
rgb = np.where(water_mask[..., None] > 0.5, np.array([30, 110, 160.0]), rgb)
rgb = rgb * (1 - lava[..., None]) + lava[..., None] * np.array([255, 110, 20.0])
rgb = np.where(R[..., None] > 1.0, 12.0, rgb)
img = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8))
from PIL import ImageDraw
dr = ImageDraw.Draw(img)
dr.line([((px - XMIN) / CELL, (pz - ZMIN) / CELL) for px, pz in zip(path_x(np.linspace(-4200, 3500, 300)), np.linspace(-4200, 3500, 300))], fill=(255, 255, 255), width=2)
img.resize((NX // 2, NZ // 2), Image.LANCZOS).save(os.path.join(ROOT, 'work', 'terrain.png'))
print('done', time.time() - t0)
