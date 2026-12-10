"""The only clock. Camera, black hole, and every event -> web/beats.json.  python timeline.py"""
import os, sys, json
import numpy as np
from scipy.interpolate import CubicSpline, PchipInterpolator, RegularGridInterpolator
from scipy.ndimage import gaussian_filter1d, maximum_filter1d, maximum_filter

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from worlddef import *

DUR = 50.0
T0 = -3.0                     # the dawn shot runs from before the first frame so the film loops
HZ = 120
t = T0 + np.arange(int(round((DUR - T0) * HZ)) + 1) / HZ

Td = dict(DUR=DUR, falls=6.2, arch=9.35, autumn=11.6, snow=15.2, cloud=18.75, volcano=19.9, erupt=20.7, lagoon=23.4,
          rim=26.45, eye=30.1, blink=30.35, reveal=33.0, pull=36.0, grip=36.6, spag0=40.4, spag1=45.9, black=46.25,
          dawn=47.75)

# ---------------------------------------------------------------- the ground under the flight
tz = np.load(os.path.join(ROOT, 'work', 'terrain.npz'))
relief = tz['relief']
zs = ZMIN + np.arange(NZ) * CELL
xs = XMIN + np.arange(NX) * CELL
envelope = maximum_filter(relief, size=11)          # about 20 m either side
G = RegularGridInterpolator((zs, xs), envelope, bounds_error=False, fill_value=0.0)
G0 = RegularGridInterpolator((zs, xs), relief, bounds_error=False, fill_value=0.0)
path_x = PchipInterpolator(tz['path_z'], tz['path_x'])
weights = {k: RegularGridInterpolator((zs, xs), tz[k], bounds_error=False, fill_value=0.0) for k in ('wj', 'wd', 'wa', 'ws', 'wv', 'wl')}


def ground(x, z, env=False):
    f = G if env else G0
    return dome(x, z) + np.maximum(f(np.stack([z, x], -1)), 0.0)


def gy(x, z, agl):
    return float(ground(np.array([x]), np.array([z]))[0] + agl)


def dy(x, z, rel):
    return float(dome(x, z) + rel)


# ---------------------------------------------------------------- flight keys: t, z, ('agl'|'rel', value), x
flight = [
    (-3.0, 3800, 'agl', 455), (0.0, 3300, 'agl', 352), (1.6, 2985, 'agl', 125), (3.0, 2690, 'agl', 34), (4.4, 2330, 'agl', 26),
    (5.35, 2060, 'agl', 58), (6.2, 1885, 'rel', 168), (6.95, 1680, 'rel', 238), (8.2, 1250, 'agl', 30), (9.35, 800, 'rel', 238),
    (10.3, 480, 'agl', 45), (11.4, 110, 'agl', 62), (12.55, -300, 'agl', 22), (13.9, -735, 'agl', 26), (15.0, -1060, 'agl', 55),
    (16.3, -1420, 'agl', 66), (17.6, -1830, 'agl', 74), (18.9, -2235, 'agl', 50), (19.9, -2500, 'agl', 105), (21.2, -2865, 'rel', 360),
    (22.5, -3200, 'agl', 120), (23.8, -3600, 'agl', 24), (25.2, -3960, 'agl', 15), (26.3, -4205, 'agl', 24)]
keys = []
for k in flight:
    kt, kz, mode, v = k
    kx = float(path_x(kz))
    y = gy(kx, kz, v) if mode == 'agl' else dy(kx, kz, v)
    keys.append((kt, kx, y, float(kz)))

HEAD = np.array([0.0, 2250.0, -5500.0])
EYE = np.array([408.0, 2362.0, -5840.0])
CENTER = np.array([0.0, 350.0, -1100.0])
keys += [
    (27.25, 170.0, -5.0, -4575.0), (28.2, 960.0, 335.0, -5130.0), (29.15, 1330.0, 1760.0, -5660.0), (30.15, 925.0, 2372.0, -5985.0),
    (31.15, 1170.0, 2455.0, -6370.0), (32.4, 3900.0, 3200.0, -6500.0), (33.8, 8900.0, 4700.0, -3200.0), (35.3, 9000.0, 6200.0, 5600.0),
    (37.0, 3500.0, 6300.0, 13600.0), (39.0, 2100.0, 5900.0, 13300.0), (41.0, 1400.0, 5300.0, 12300.0), (43.0, 800.0, 4400.0, 10400.0),
    (44.8, 300.0, 3300.0, 7400.0), (46.3, -100.0, 2200.0, 2600.0), (48.0, -300.0, 1500.0, -1500.0), (50.0, -450.0, 900.0, -5000.0)]

kk = np.array(keys)
# position: shape-keeping cubic, then eased in time so no key can be felt
pos = np.stack([PchipInterpolator(kk[:, 0], kk[:, i])(t) for i in (1, 2, 3)], -1)
pos_a = gaussian_filter1d(pos, 0.16 * HZ, axis=0, mode='nearest')
pos_b = gaussian_filter1d(pos, 0.55 * HZ, axis=0, mode='nearest')
wide = np.clip((t - 26.0) / 2.0, 0, 1) * (1 - np.clip((t - 29.0) / 0.8, 0, 1)) * 0.5 + np.clip((t - 31.2) / 1.5, 0, 1)
pos = pos_a * (1 - wide[:, None]) + pos_b * wide[:, None]

# never through the ground
on_shell = (t < 26.6)
g = ground(pos[:, 0], pos[:, 2], env=True)
need = np.where(on_shell, g + 9.0, -1e9)
lift = np.maximum(need - pos[:, 1], 0)
lift = maximum_filter1d(lift, int(0.5 * HZ))
lift = gaussian_filter1d(lift, 0.18 * HZ)
pos[:, 1] += lift
print('largest terrain lift %.1f m at t=%.2f' % (lift.max(), t[lift.argmax()]))

vel = np.gradient(pos, 1 / HZ, axis=0)
speed = np.linalg.norm(vel, axis=1)


# ---------------------------------------------------------------- where the camera looks
def nz_(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def ss(a, b, x):
    u = np.clip((x - a) / (b - a), 0, 1)
    return u * u * (3 - 2 * u)


ahead = np.stack([np.interp(t + 0.85, t, pos[:, i]) for i in range(3)], -1)
vdir = nz_(ahead - pos + vel * 0.02)
# keep the horizon on screen: the flight direction's pitch is only half followed
flat = vdir.copy(); flat[:, 1] *= 0.55
fwd = nz_(flat)


def aim(target, a, b, c, d, weight=1.0):
    global fwd
    w = (ss(a, b, t) * (1 - ss(c, d, t)) * weight)[:, None]
    tg = target(t) if callable(target) else np.broadcast_to(target, pos.shape)
    fwd = nz_(fwd * (1 - w) + nz_(tg - pos) * w)


aim(np.array([320.0, 1550.0, -5300.0]), -3.0, -2.9, 0.4, 2.9, 0.86)                      # the hook: head and hole ahead
aim(np.array([110.0, dy(110, 1800, 175), 1800.0]), 3.4, 4.7, 5.7, 6.5, 0.75)            # up the falls
aim(np.array([ARCH[0], dy(ARCH[0], ARCH[1], 232), ARCH[1] - 40]), 7.7, 8.5, 9.0, 9.45, 0.9)
aim(np.array([0.0, 2000.0, -5400.0]), 10.2, 10.9, 11.2, 12.1, 0.4)
aim(np.array([VOLCANO[0], dy(VOLCANO[0], VOLCANO[1], 400), VOLCANO[1]]), 19.2, 20.2, 21.3, 22.6, 0.72)
aim(lambda u: np.broadcast_to(np.array([40.0, 250.0, -4400.0]), pos.shape), 22.6, 23.4, 24.9, 25.9, 0.35)
aim(np.array([0.0, 1200.0, -5300.0]), 26.7, 27.6, 28.3, 29.1, 0.85)
aim(np.array([300.0, 2250.0, -5650.0]), 28.2, 28.9, 29.0, 29.6, 0.92)
aim(EYE, 29.0, 29.65, 31.25, 32.3, 1.0)
aim(np.array([0.0, 880.0, -2700.0]), 31.4, 32.9, 34.0, 35.2, 1.0)
aim(CENTER, 33.9, 35.2, 38.0, 41.0, 1.0)

# the black hole: far off at first, then the whole of the future
D0 = BH_DIR
cam37 = np.array([3500.0, 6300.0, 13600.0])
f37 = nz_(CENTER - cam37)
right = nz_(np.cross(f37, [0, 1, 0])); up = np.cross(right, f37)
d37 = nz_(f37 + right * 0.10 + up * 0.20)
PBH = cam37 + d37 * 46000.0
aim(lambda u: pos + nz_(nz_(CENTER - pos) * 0.55 + nz_(PBH - pos) * 0.45), 37.6, 39.8, 41.4, 43.4, 1.0)
aim(np.broadcast_to(PBH, pos.shape).copy() if False else PBH, 41.6, 44.0, 60.0, 61.0, 1.0)

fwd = nz_(gaussian_filter1d(fwd, 0.17 * HZ, axis=0, mode='nearest'))

# bank into turns, then the spin of the fall
yaw = np.unwrap(np.arctan2(fwd[:, 0], -fwd[:, 2]))
yawrate = gaussian_filter1d(np.gradient(yaw, 1 / HZ), 0.3 * HZ)
roll = np.clip(yawrate * 0.55, -0.32, 0.32) * (1 - ss(31.5, 33.0, t))
roll += 0.04 * np.sin(t * 0.7) * (t < 26) * ss(0.5, 2.0, t)
roll += ss(41.5, 46.4, t) ** 2 * 2.6 - 0.07 * ss(36.0, 39.0, t) * (1 - ss(41.5, 43, t))


def quat_from(f, roll):
    up = np.broadcast_to([0.0, 1.0, 0.0], f.shape)
    r = nz_(np.cross(f, up)); u = np.cross(r, f)
    c, s = np.cos(roll)[:, None], np.sin(roll)[:, None]
    r2 = r * c + u * s; u2 = u * c - r * s
    # camera basis: x=r, y=u, z=-f
    m = np.stack([r2, u2, -f], -1)
    from scipy.spatial.transform import Rotation
    q = Rotation.from_matrix(m).as_quat()
    for i in range(1, len(q)):
        if np.dot(q[i], q[i - 1]) < 0:
            q[i] = -q[i]
    return q


quat = quat_from(fwd, roll)

fov = PchipInterpolator(
    [-3, 0, 2.5, 5, 6.2, 7.2, 9.35, 11, 14, 18.5, 20.5, 23, 25.2, 26.6, 28, 29.4, 30.2, 31.3, 33, 36, 40.5, 43, 45, 46.3, 50],
    [60, 60, 66, 70, 72, 68, 74, 66, 70, 66, 60, 66, 72, 70, 62, 46, 40, 44, 54, 48, 50, 62, 82, 104, 104])(t)

# ---------------------------------------------------------------- the black hole in the sky
bh_r = PchipInterpolator([-3, 0, 26, 31, 36, 38.5, 41, 43, 44.6, 45.6, 46.3, 50], [112, 108, 82, 76, 52, 40, 28, 17, 9.5, 5.0, 2.6, 2.6])(t)
w_free = ss(30.8, 35.8, t)[:, None]
bh_dir = nz_(np.broadcast_to(D0, pos.shape) * (1 - w_free) + nz_(PBH - pos) * w_free)

# ---------------------------------------------------------------- scalars
spag = np.interp(t, [Td['spag0'], 41.4, 43.0, 44.6, Td['spag1']], [0, 0.07, 0.33, 0.70, 1.0])
grip = ss(36.6, 41.5, t)
black = ss(45.75, Td['black'], t) * (1 - ss(Td['dawn'], Td['dawn'] + 0.05, t))
shake = (0.10 * (t < 26.3) * ss(0.0, 1.0, t) + 0.25 * np.exp(-((t - 6.4) / 0.5) ** 2) + 0.2 * np.exp(-((t - 9.35) / 0.2) ** 2)
         + 0.55 * np.exp(-((t - Td['erupt'] - 0.25) / 0.55) ** 2) + 0.12 * np.exp(-((t - 26.5) / 0.4) ** 2)
         + 0.14 * grip * (t < 46.3) + 1.1 * ss(40.5, 45.8, t) * (t < 46.3))
blink = np.interp(t, [Td['blink'] - 0.05, Td['blink'] + 0.28, Td['blink'] + 0.40, Td['blink'] + 0.85], [0, 1, 1, 0])
agl = pos[:, 1] - ground(pos[:, 0], pos[:, 2])
bi = {k: np.where(t < 27.0, f(np.stack([pos[:, 2], pos[:, 0]], -1)), 0.0) for k, f in weights.items()}
bi = {k: gaussian_filter1d(v, 0.35 * HZ) for k, v in bi.items()}


def rnd(a, n=3):
    return np.round(np.asarray(a, float), n).tolist()


track = dict(camx=rnd(pos[:, 0], 2), camy=rnd(pos[:, 1], 2), camz=rnd(pos[:, 2], 2),
             qx=rnd(quat[:, 0], 6), qy=rnd(quat[:, 1], 6), qz=rnd(quat[:, 2], 6), qw=rnd(quat[:, 3], 6),
             fov=rnd(fov), speed=rnd(speed, 1), agl=rnd(agl, 1), spag=rnd(spag, 4), grip=rnd(grip, 4), black=rnd(black, 4),
             shake=rnd(shake, 4), blink=rnd(blink, 4), bhr=rnd(bh_r, 3),
             bhx=rnd(bh_dir[:, 0], 5), bhy=rnd(bh_dir[:, 1], 5), bhz=rnd(bh_dir[:, 2], 5))
for k, v in bi.items():
    track[k] = rnd(v, 3)

out = dict(dur=DUR, fps=60, n=int(DUR * 60), t0=T0, hz=HZ, T=Td, track=track, head=HEAD.tolist(), eye=EYE.tolist(),
           center=CENTER.tolist(), pbh=PBH.tolist(), sun=SUN.tolist(), bh0=D0.tolist())
os.makedirs(os.path.join(ROOT, 'web'), exist_ok=True)
os.makedirs(os.path.join(ROOT, 'work'), exist_ok=True)
json.dump(out, open(os.path.join(ROOT, 'web', 'beats.json'), 'w'))
np.save(os.path.join(ROOT, 'work', 'campath.npy'), np.column_stack([t, pos]))

for q in (0, 1.6, 3, 4.4, 6.2, 8.2, 9.35, 12.55, 17.6, 18.9, 21.2, 25.2, 26.4, 28.2, 30.15, 33.8, 37, 41, 44.8):
    i = int(round((q - T0) * HZ))
    print('t=%5.2f  pos %7.0f %6.0f %7.0f  agl %6.0f  speed %6.0f  fov %.0f' % (q, *pos[i], agl[i], speed[i], fov[i]))
