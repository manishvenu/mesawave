"""How fast element size changes across several meshes ("is one smoother?").

usage: grading_compare.py OUT.png NAME=MESH.msh [NAME=MESH.msh ...]

h at a node = mean length of its edges (km). The grade is |grad h| in km of h per km of distance: the size
function's `g`, 0.15 in wu025r005 (each element up to ~15% larger than its neighbour). Node-level h is noisy,
so the grade is taken on 0.5-degree cells: median h of the nodes in each cell, then centred differences.
Prints, per mesh, the share of the ocean (cell area) by grade and by h, for all cells and for cells more than
300 km from the mesh boundary (coasts); OUT.png maps h and the grade.
"""
import sys

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

R = 6371.0
CELL = 0.5
GRADES = [0, 0.02, 0.05, 0.10, 0.20, np.inf]
HBINS = [0, 6, 10, 15, 20, 24, np.inf]


def read_msh(path):
    with open(path) as f:
        for line in f:
            if line.startswith("$Nodes"):
                nn = int(next(f))
                break
    p = pd.read_csv(path, sep=r"\s+", skiprows=5, nrows=nn, header=None).values[:, 1:3].astype(float)
    e = pd.read_csv(path, sep=r"\s+", skiprows=5 + nn + 3, header=None, usecols=[1, 6, 7, 8], comment="$").values
    return p, e[e[:, 0] == 2, 1:].astype(np.int64) - 1


def xyz(lon, lat):
    l, f = np.deg2rad(lon), np.deg2rad(lat)
    return np.c_[np.cos(f) * np.cos(l), np.cos(f) * np.sin(l), np.sin(f)] * R


def cells(p, t):
    n = len(p)
    x = xyz(p[:, 0], p[:, 1])
    e = np.sort(np.r_[t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]], axis=1)
    ue, cnt = np.unique(e, axis=0, return_counts=True)
    L = np.linalg.norm(x[ue[:, 0]] - x[ue[:, 1]], axis=1)
    h = np.bincount(ue.ravel(), np.repeat(L, 2), n) / np.bincount(ue.ravel(), minlength=n)
    bnd = np.unique(ue[cnt == 1])
    dbnd, _ = cKDTree(x[bnd]).query(x, workers=4)
    nx, ny = int(360 / CELL), int(180 / CELL)
    ix = np.clip(((p[:, 0] + 180) % 360 / CELL).astype(int), 0, nx - 1)
    iy = np.clip(((p[:, 1] + 90) / CELL).astype(int), 0, ny - 1)
    df = pd.DataFrame({"k": iy * nx + ix, "h": h, "d": dbnd}).groupby("k").median()
    H = np.full(ny * nx, np.nan); H[df.index] = df["h"]
    D = np.full(ny * nx, np.nan); D[df.index] = df["d"]
    H, D = H.reshape(ny, nx), D.reshape(ny, nx)
    lat = -90 + CELL * (np.arange(ny) + 0.5)
    dy = R * np.deg2rad(CELL)
    dx = (R * np.cos(np.deg2rad(lat)) * np.deg2rad(CELL))[:, None]
    gx = (np.roll(H, -1, 1) - np.roll(H, 1, 1)) / (2 * dx)
    gy = np.full_like(H, np.nan)
    gy[1:-1] = (H[2:] - H[:-2]) / (2 * dy)
    G = np.hypot(gx, gy)
    A = np.broadcast_to(np.cos(np.deg2rad(lat))[:, None], H.shape)
    return H, G, D, A, lat, n


def shares(v, A, edges):
    ok = np.isfinite(v)
    s = np.histogram(v[ok], edges, weights=A[ok])[0]
    return s / s.sum() * 100


out = sys.argv[1]
meshes = [a.split("=", 1) for a in sys.argv[2:]]
res = {}
for name, path in meshes:
    res[name] = cells(*read_msh(path))
    H, G, D, A, lat, n = res[name]
    print(f"\n{name}: {n:,} nodes ({path})")
    for lab, m in [("all ocean", np.isfinite(G)), ("> 300 km from coast", np.isfinite(G) & (D > 300))]:
        g = np.where(m, G, np.nan)
        hh = np.where(m, H, np.nan)
        sg = shares(g, A, GRADES)
        sh = shares(hh, A, HBINS)
        print(f"  {lab:22} grade " + "  ".join(f"{GRADES[i]:g}-{GRADES[i+1]:g}: {sg[i]:4.1f}%" for i in range(len(sg)))
              + f" | median {np.nanmedian(g):.3f}, p90 {np.nanpercentile(g, 90):.3f}, p99 {np.nanpercentile(g, 99):.3f}")
        print(f"  {'':22} h(km) " + "  ".join(f"{HBINS[i]:g}-{HBINS[i+1]:g}: {sh[i]:4.1f}%" for i in range(len(sh))))

fig, axs = plt.subplots(2, len(meshes), figsize=(9 * len(meshes), 9), constrained_layout=True, squeeze=False)
ext = [-180, 180, -90, 90]
for j, (name, _) in enumerate(meshes):
    H, G = res[name][0], res[name][1]
    im0 = axs[0, j].imshow(H, origin="lower", extent=ext, cmap="viridis", vmin=4, vmax=27)
    im1 = axs[1, j].imshow(G, origin="lower", extent=ext, cmap="magma_r", vmin=0, vmax=0.2)
    axs[0, j].set_title(f"{name}: median h per {CELL} deg cell (km)")
    axs[1, j].set_title(f"{name}: grade |grad h| (km per km)")
    for ax in axs[:, j]:
        ax.set_ylim(-80, 90)
fig.colorbar(im0, ax=axs[0, :].tolist(), shrink=0.8)
fig.colorbar(im1, ax=axs[1, :].tolist(), shrink=0.8)
fig.savefig(out, dpi=80)
print(f"\nwrote {out}")
