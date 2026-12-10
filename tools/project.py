"""Where does a world point land on screen?   python project.py x,y,z t1,t2,..."""
import json, os, sys
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
B = json.load(open(os.path.join(ROOT, 'web', 'beats.json')))
K, hz, t0 = B['track'], B['hz'], B['t0']


def at(n, t):
    return K[n][int(round((t - t0) * hz))]


def proj(t, P):
    c = np.array([at('camx', t), at('camy', t), at('camz', t)])
    x, y, z, w = (at(k, t) for k in ('qx', 'qy', 'qz', 'qw'))
    R = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                  [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                  [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
    v = R.T @ (np.array(P, float) - c)
    f = 1 / np.tan(np.radians(at('fov', t)) / 2)
    if v[2] >= 0:
        return None
    return (round(float(v[0] / -v[2] * f / (16 / 9) * .5 + .5), 3), round(float(.5 - v[1] / -v[2] * f * .5), 3), int(np.linalg.norm(np.array(P) - c)))


if __name__ == '__main__':
    P = [float(v) for v in sys.argv[1].split(',')]
    for t in (float(v) for v in sys.argv[2].split(',')):
        print(t, proj(t, P), 'fov', round(at('fov', t), 1))
