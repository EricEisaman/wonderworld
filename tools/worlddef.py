"""The shape of the world, shared by the terrain generator, the camera clock and (as numbers) the picture."""
import numpy as np

A, B, HD = 3000.0, 4200.0, 950.0          # shell half-width, half-length, dome height
XMIN, XMAX, ZMIN, ZMAX = -3200.0, 3200.0, -4400.0, 4400.0
CELL = 4.0
NX, NZ = int((XMAX - XMIN) / CELL) + 1, int((ZMAX - ZMIN) / CELL) + 1

SUN = np.array([-0.74, 0.40, -0.30]); SUN /= np.linalg.norm(SUN)
BH_DIR = np.array([0.30, 0.30, -0.905]); BH_DIR /= np.linalg.norm(BH_DIR)

# biome borders along z (the flight goes from +z to -z)
Z_JD, Z_DA, Z_AS, Z_SV, Z_VL = 1750.0, 0.0, -1150.0, -2450.0, -3380.0

WATERFALL = (110.0, 1800.0)               # lip of the jungle falls (x, z)
ARCH = (-60.0, 800.0)                     # the sandstone arch
VOLCANO = (430.0, -2920.0)                # crater centre


def dome(x, z):
    r2 = (np.asarray(x) / A) ** 2 + (np.asarray(z) / B) ** 2
    r = np.sqrt(r2)
    inside = HD * (1 - r2) * (1 + 0.35 * r2)
    return np.where(r < 1.0, inside, -2.7 * HD * (r - 1.0))


def river_x(z):
    """the jungle river's course"""
    z = np.asarray(z, float)
    base = WATERFALL[0] + 170 * np.sin((z - WATERFALL[1]) / 430.0) + 75 * np.sin((z - WATERFALL[1]) / 190.0)
    return base


def autumn_river_x(z):
    z = np.asarray(z, float)
    return -260 + 150 * np.sin(z / 260.0 + 1.3) + 60 * np.sin(z / 113.0)
