"""
Shared helpers for the TRITON input scripts: machine-specific paths, DEM I/O,
lowest-cost channel path, connectivity.
"""

import heapq
import json
import os

import numpy as np

# Machine-specific paths are read from environment variables, falling back to
# local_paths.json in the project root (not versioned; see local_paths.example.json).
_LOCAL_PATHS = "local_paths.json"


def local_path(key):
    """Return a machine-specific path ('dem_root' or 'triton_hpc_dir')."""
    env = os.environ.get(key.upper())
    if env:
        return env
    if os.path.exists(_LOCAL_PATHS):
        with open(_LOCAL_PATHS) as f:
            paths = json.load(f)
        if key in paths:
            return paths[key]
    raise SystemExit(f"Set {key.upper()} or add '{key}' to {_LOCAL_PATHS} "
                     f"(template: local_paths.example.json).")


def huc8_dem(huc8):
    """Path of the 10 m HUC8-masked DEM."""
    return os.path.join(local_path("dem_root"),
                        f"bil_{huc8}", f"{huc8}_Dem", f"{huc8}_masked.tif")


def read_dem(path):
    hdr = {}
    with open(path) as f:
        for _ in range(6):
            k, v = f.readline().split()
            hdr[k.lower()] = float(v)
    z = np.loadtxt(path, skiprows=6)
    return hdr, z


def read_xy(path):
    return np.loadtxt(path, delimiter=",", comments="%", ndmin=2)


def lowest_path(z, start, goal_mask):
    """Dijkstra on 8-neighbours with cost exp(z - zmin); ends at first goal cell."""
    nr, nc = z.shape
    cost = np.exp(np.minimum(z - z.min(), 600.0))
    dist = np.full(z.shape, np.inf)
    prev = -np.ones(z.shape, dtype=np.int64)
    dist[start] = 0.0
    pq = [(0.0, start)]
    nb = [(-1, 0, 1.0), (1, 0, 1.0), (0, -1, 1.0), (0, 1, 1.0),
          (-1, -1, 1.414), (-1, 1, 1.414), (1, -1, 1.414), (1, 1, 1.414)]
    goal = None
    while pq:
        c, (i, j) = heapq.heappop(pq)
        if c > dist[i, j]:
            continue
        if goal_mask[i, j]:
            goal = (i, j)
            break
        for di, dj, w in nb:
            a, b = i + di, j + dj
            if 0 <= a < nr and 0 <= b < nc:
                n = c + cost[a, b] * w
                if n < dist[a, b]:
                    dist[a, b] = n
                    prev[a, b] = i * nc + j
                    heapq.heappush(pq, (n, (a, b)))
    path = [goal]
    while path[-1] != start:
        k = prev[path[-1]]
        path.append((int(k // nc), int(k % nc)))
    return path[::-1]


def path_length(path, res):
    p = np.array(path)
    return np.r_[0, np.cumsum(res * np.hypot(*np.diff(p, axis=0).T))]


def flood_connected(mask, start):
    """8-connected region of `mask` that contains `start`."""
    from scipy import ndimage
    lab, _ = ndimage.label(mask, structure=np.ones((3, 3)))
    return lab == lab[start]
