"""Tiling noise volumes for the world: assets/n3.bin (128^3 RGBA8) and assets/n2.bin (1024^2 RGBA8).
   python tools/gen_noise.py"""
import os, math
import numpy as np
from numba import njit, prange

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@njit(cache=True)
def _h(i, j, k, s):
    h = (i * 374761393 + j * 668265263 + k * 1442695041 + s * 951274213) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    h ^= h >> 16
    return h


@njit(cache=True)
def _grad(h, x, y, z):
    g = h % 12
    if g == 0: return x + y
    if g == 1: return -x + y
    if g == 2: return x - y
    if g == 3: return -x - y
    if g == 4: return x + z
    if g == 5: return -x + z
    if g == 6: return x - z
    if g == 7: return -x - z
    if g == 8: return y + z
    if g == 9: return -y + z
    if g == 10: return y - z
    return -y - z


@njit(cache=True)
def perlin(x, y, z, p, s):
    xi, yi, zi = int(math.floor(x)), int(math.floor(y)), int(math.floor(z))
    xf, yf, zf = x - xi, y - yi, z - zi
    u = xf * xf * xf * (xf * (xf * 6 - 15) + 10)
    v = yf * yf * yf * (yf * (yf * 6 - 15) + 10)
    w = zf * zf * zf * (zf * (zf * 6 - 15) + 10)
    acc = 0.0
    for a in range(2):
        for b in range(2):
            for c in range(2):
                g = _grad(_h((xi + a) % p, (yi + b) % p, (zi + c) % p, s), xf - a, yf - b, zf - c)
                acc += g * (u if a else 1 - u) * (v if b else 1 - v) * (w if c else 1 - w)
    return acc


@njit(cache=True)
def worley(x, y, z, p, s):
    xi, yi, zi = int(math.floor(x)), int(math.floor(y)), int(math.floor(z))
    best = 9.0
    for a in range(-1, 2):
        for b in range(-1, 2):
            for c in range(-1, 2):
                h = _h((xi + a) % p, (yi + b) % p, (zi + c) % p, s)
                px = xi + a + (h & 1023) / 1024.0
                py = yi + b + ((h >> 10) & 1023) / 1024.0
                pz = zi + c + ((h >> 20) & 1023) / 1024.0
                d = (px - x) ** 2 + (py - y) ** 2 + (pz - z) ** 2
                if d < best:
                    best = d
    return min(math.sqrt(best), 1.0)


@njit(parallel=True, cache=True)
def volume(n):
    out = np.zeros((n, n, n, 4), np.float32)
    for k in prange(n):
        for j in range(n):
            for i in range(n):
                x, y, z = i / n, j / n, k / n
                pf = 0.0; a = 0.5; f = 4
                for o in range(4):
                    pf += a * perlin(x * f, y * f, z * f, f, 1 + o)
                    a *= 0.55; f *= 2
                w4 = 1 - worley(x * 4, y * 4, z * 4, 4, 11)
                w8 = 1 - worley(x * 8, y * 8, z * 8, 8, 12)
                w16 = 1 - worley(x * 16, y * 16, z * 16, 16, 13)
                w32 = 1 - worley(x * 32, y * 32, z * 32, 32, 14)
                wa = w4 * .625 + w8 * .25 + w16 * .125
                wb = w8 * .625 + w16 * .25 + w32 * .125
                pb = 0.0; a = 0.5; f = 8
                for o in range(3):
                    pb += a * perlin(x * f, y * f, z * f, f, 31 + o)
                    a *= 0.6; f *= 2
                pn = min(max(pf * 1.1 + .5, 0.0), 1.0)
                out[k, j, i, 0] = min(max((pn - (1 - wa) * .55) / .62 * .8 + .05, 0.0), 1.0)
                out[k, j, i, 1] = wb
                out[k, j, i, 2] = min(max(pb * 1.25 + .5, 0.0), 1.0)
                out[k, j, i, 3] = wa
    return out


@njit(parallel=True, cache=True)
def plane(n):
    out = np.zeros((n, n, 4), np.float32)
    for j in prange(n):
        for i in range(n):
            x, y = i / n, j / n
            f1 = 0.0; a = 0.5; f = 8
            for o in range(6):
                f1 += a * perlin(x * f, y * f, 0.37, f, 41 + o)
                a *= 0.55; f *= 2
            f2 = 0.0; a = 0.5; f = 16
            for o in range(5):
                f2 += a * perlin(x * f, y * f, 0.61, f, 57 + o)
                a *= 0.62; f *= 2
            # rounded cells for pouches: distance to the nearest point, 2D
            best = 9.0
            c = 16
            cx, cy = x * c, y * c
            xi, yi = int(math.floor(cx)), int(math.floor(cy))
            for u in range(-1, 2):
                for v in range(-1, 2):
                    h = _h((xi + u) % c, (yi + v) % c, 3, 77)
                    px = xi + u + .15 + .7 * (h & 1023) / 1024.0
                    py = yi + v + .15 + .7 * ((h >> 10) & 1023) / 1024.0
                    rad = .55 + .45 * ((h >> 20) & 1023) / 1024.0
                    d = math.sqrt((px - cx) ** 2 + (py - cy) ** 2) / rad
                    if d < best:
                        best = d
            f3 = 0.0; a = 0.5; f = 64
            for o in range(3):
                f3 += a * perlin(x * f, y * f, 0.13, f, 91 + o)
                a *= 0.6; f *= 2
            out[j, i, 0] = min(max(f1 * 1.15 + .5, 0.0), 1.0)
            out[j, i, 1] = min(max(f2 * 1.05 + .5, 0.0), 1.0)
            out[j, i, 2] = math.sqrt(max(1 - best * best, 0.0))
            out[j, i, 3] = min(max(f3 * 1.2 + .5, 0.0), 1.0)
    return out


def stretch(a):
    for c in range(a.shape[-1]):
        lo, hi = np.percentile(a[..., c], (.4, 99.6))
        a[..., c] = np.clip((a[..., c] - lo) / (hi - lo), 0, 1)
    return a


os.makedirs(os.path.join(ROOT, 'assets'), exist_ok=True)
v = volume(128)
v[..., :3] = stretch(v[..., :3])
v[..., 3] = stretch(v[..., 3:4])[..., 0]
(v * 255 + .5).astype(np.uint8).tofile(os.path.join(ROOT, 'assets', 'n3.bin'))
p = plane(1024)
q = stretch(p.copy())
q[..., 2] = p[..., 2]
(q * 255 + .5).astype(np.uint8).tofile(os.path.join(ROOT, 'assets', 'n2.bin'))
print('n3 means', v.reshape(-1, 4).mean(0).round(3), ' n2 means', q.reshape(-1, 4).mean(0).round(3))
