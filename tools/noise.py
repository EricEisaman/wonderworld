"""Fast gradient noise for the terrain, in numba."""
import numpy as np
from numba import njit, prange

_r = np.random.default_rng(7)
PERM = np.concatenate([_r.permutation(512), np.zeros(0, dtype=np.int64)])
PERM = np.concatenate([PERM, PERM]).astype(np.int64)


@njit(cache=True, inline='always')
def _grad(h, x, y):
    a = (h & 15) * 0.39269908169872414
    return np.cos(a) * x + np.sin(a) * y


@njit(cache=True)
def gn(x, y, perm):
    """gradient noise, about -1..1"""
    xi = int(np.floor(x)); yi = int(np.floor(y))
    xf = x - xi; yf = y - yi
    X = xi & 511; Y = yi & 511
    u = xf * xf * xf * (xf * (xf * 6 - 15) + 10)
    v = yf * yf * yf * (yf * (yf * 6 - 15) + 10)
    aa = perm[perm[X] + Y]; ab = perm[perm[X] + Y + 1]
    ba = perm[perm[X + 1] + Y]; bb = perm[perm[X + 1] + Y + 1]
    n0 = _grad(aa, xf, yf) * (1 - u) + _grad(ba, xf - 1, yf) * u
    n1 = _grad(ab, xf, yf - 1) * (1 - u) + _grad(bb, xf - 1, yf - 1) * u
    return (n0 * (1 - v) + n1 * v) * 1.5


@njit(cache=True, parallel=True)
def _fbm(X, Y, perm, oct_, lac, gain):
    out = np.empty(X.size)
    xs = X.ravel(); ys = Y.ravel()
    for i in prange(xs.size):
        x = xs[i]; y = ys[i]; a = 0.5; s = 0.0
        for o in range(oct_):
            s += a * gn(x, y, perm)
            x, y = (0.8 * x - 0.6 * y) * lac + 17.3, (0.6 * x + 0.8 * y) * lac + 5.1
            a *= gain
        out[i] = s
    return out


@njit(cache=True, parallel=True)
def _ridged(X, Y, perm, oct_, lac, gain):
    out = np.empty(X.size)
    xs = X.ravel(); ys = Y.ravel()
    for i in prange(xs.size):
        x = xs[i]; y = ys[i]; a = 0.5; s = 0.0; w = 1.0
        for o in range(oct_):
            n = 1.0 - abs(gn(x, y, perm))
            n = n * n * w
            w = min(max(n * 2.0, 0.0), 1.0)
            s += a * n
            x, y = (0.8 * x - 0.6 * y) * lac + 3.7, (0.6 * x + 0.8 * y) * lac + 29.9
            a *= gain
        out[i] = s
    return out


def fbm(x, y, oct_=5, lac=2.03, gain=0.5):
    x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
    return _fbm(np.ascontiguousarray(x), np.ascontiguousarray(y), PERM, oct_, lac, gain).reshape(x.shape)


def ridged(x, y, oct_=6, lac=2.07, gain=0.52):
    x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
    return _ridged(np.ascontiguousarray(x), np.ascontiguousarray(y), PERM, oct_, lac, gain).reshape(x.shape)


def smooth(a, b, x):
    u = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return u * u * (3 - 2 * u)
