"""Compare significant wave height (HS) of two WW3 runs from their history files, on the same or different meshes.

usage: compare_ww3_hs.py A_HIST_DIR B_HIST_DIR POINTS_LIST [OUT.png]

Pairs the *.ww3.hi.*.nc files of the two directories by date stamp (YYYY-MM-DD-SSSSS) and reports B - A:
- on the same mesh, at every wet node: bias, RMS, p99 and max |B - A|, RMS / mean A, and RMS per day;
- on 0.5-degree cells (any meshes): mean HS of each mesh's wet nodes in a cell;
- at the points of POINTS_LIST (`lon lat name`, WW3's point list), nearest node of each mesh.
OUT.png maps the time-mean A and B - A on the cells.
"""
import glob
import os
import re
import sys

import netCDF4
import numpy as np
from scipy.spatial import cKDTree

R = 6371.0
CELL = 0.5


def files(d):
    out = {}
    for f in glob.glob(os.path.join(d, "*.ww3.hi.*.nc")):
        m = re.search(r"(\d{4}-\d{2}-\d{2}-\d{5})\.nc$", f)
        if m:
            out[m.group(1)] = f
    return out


def xyz(lon, lat):
    l, f = np.deg2rad(lon), np.deg2rad(lat)
    return np.c_[np.cos(f) * np.cos(l), np.cos(f) * np.sin(l), np.sin(f)] * R


def read(f, var="HS"):
    with netCDF4.Dataset(f) as nc:
        return np.ma.filled(nc[var][0].ravel().astype(np.float64), np.nan)


a_dir, b_dir, pts_file = sys.argv[1:4]
out = sys.argv[4] if len(sys.argv) > 4 else None
fa, fb = files(a_dir), files(b_dir)
keys = sorted(set(fa) & set(fb))
print(f"A {a_dir}: {len(fa)} files; B {b_dir}: {len(fb)} files; {len(keys)} paired, {keys[0]} to {keys[-1]}")
lon_a, lat_a = read(fa[keys[0]], "lon"), read(fa[keys[0]], "lat")
lon_b, lat_b = read(fb[keys[0]], "lon"), read(fb[keys[0]], "lat")
same = lon_a.size == lon_b.size and np.allclose(lon_a, lon_b) and np.allclose(lat_a, lat_b)
print(f"nodes A {lon_a.size:,}, B {lon_b.size:,}; same mesh: {same}")

nx, ny = int(360 / CELL), int(180 / CELL)
cell = lambda lo, la: (np.clip(((la + 90) / CELL).astype(int), 0, ny - 1) * nx
                       + np.clip(((lo + 180) % 360 / CELL).astype(int), 0, nx - 1))
ca, cb = cell(lon_a, lat_a), cell(lon_b, lat_b)
pts = [l.split() for l in open(pts_file) if l.strip()]
plon, plat = np.array([float(p[0]) for p in pts]), np.array([float(p[1]) for p in pts])
xp = xyz(plon, plat)

csum_a, csum_d, csum_d2, ccnt = (np.zeros(nx * ny) for _ in range(4))
ts_a, ts_b, node = [], [], []
day = {}
for k in keys:
    A, B = read(fa[k]), read(fb[k])
    if not node:  # nearest wet node of each mesh to each point
        for lo, la, H in ((lon_a, lat_a, A), (lon_b, lat_b, B)):
            w = np.flatnonzero(np.isfinite(H))
            d, i = cKDTree(xyz(lo[w], la[w])).query(xp)
            node.append((w[i], d))
    ts_a.append(A[node[0][0]]); ts_b.append(B[node[1][0]])
    ma = np.bincount(ca, np.nan_to_num(A), nx * ny) / np.maximum(np.bincount(ca, np.isfinite(A), nx * ny), 1)
    mb = np.bincount(cb, np.nan_to_num(B), nx * ny) / np.maximum(np.bincount(cb, np.isfinite(B), nx * ny), 1)
    ok = (np.bincount(ca, np.isfinite(A), nx * ny) > 0) & (np.bincount(cb, np.isfinite(B), nx * ny) > 0)
    d = np.where(ok, mb - ma, 0)
    csum_a += np.where(ok, ma, 0); csum_d += d; csum_d2 += d * d; ccnt += ok
    if same:
        dd = (B - A)[np.isfinite(A) & np.isfinite(B)]
        s = day.setdefault(k[:10], [0.0, 0.0, 0, 0.0, 0.0])
        s[0] += dd.sum(); s[1] += (dd * dd).sum(); s[2] += dd.size; s[3] += np.nansum(A); s[4] = max(s[4], np.abs(dd).max())
        if k == keys[-1] or k == keys[len(keys) // 2]:
            print(f"  {k}: p99 |B-A| {np.percentile(np.abs(dd), 99):.3f} m, max {np.abs(dd).max():.3f} m")

if same:
    print("\nall wet nodes, B - A (m):")
    tot = np.array([v[:4] for v in day.values()]).sum(0)
    print(f"  overall: bias {tot[0]/tot[2]:+.4f}, RMS {np.sqrt(tot[1]/tot[2]):.4f}, mean A {tot[3]/tot[2]:.3f}, "
          f"RMS / mean A {np.sqrt(tot[1]/tot[2]) / (tot[3]/tot[2]) * 100:.2f}%, max {max(v[4] for v in day.values()):.3f}")
    for dkey, v in day.items():
        print(f"  {dkey}: bias {v[0]/v[2]:+.4f}  RMS {np.sqrt(v[1]/v[2]):.4f}  max {v[4]:.3f}")

m = ccnt > 0
mean_a, mean_d = csum_a[m] / ccnt[m], csum_d[m] / ccnt[m]
rms = np.sqrt(csum_d2[m] / ccnt[m])
lat_c = -90 + CELL * (np.flatnonzero(m) // nx + 0.5)
w = np.cos(np.deg2rad(lat_c))
print(f"\n{CELL}-degree cells ({m.sum():,} with both): area-weighted mean HS A {np.average(mean_a, weights=w):.3f} m, "
      f"time-mean bias {np.average(mean_d, weights=w):+.4f} m, RMS {np.sqrt(np.average(rms**2, weights=w)):.4f} m; "
      f"cells with |time-mean B-A| > 5% of A: {np.average(np.abs(mean_d) > 0.05 * mean_a, weights=w) * 100:.1f}% of area")

ta, tb = np.array(ts_a), np.array(ts_b)
dist = np.maximum(node[0][1], node[1][1])
good = (dist < 15) & np.all(np.isfinite(ta) & np.isfinite(tb), axis=0)
bias = np.mean(tb - ta, axis=0)[good]
prms = np.sqrt(np.mean((tb - ta) ** 2, axis=0))[good]
rel = prms / np.mean(ta, axis=0)[good]
cor = np.array([np.corrcoef(ta[:, j], tb[:, j])[0, 1] for j in np.flatnonzero(good)])
print(f"\npoints: {good.sum()} of {len(pts)} with both nodes within 15 km. Across points (median, p10-p90):")
for lab, v in [("bias (m)", bias), ("RMS (m)", prms), ("RMS / mean A", rel), ("correlation", cor)]:
    print(f"  {lab:14} {np.median(v):+.4f}  ({np.percentile(v, 10):+.4f} to {np.percentile(v, 90):+.4f})")
worst = np.argsort(rel)[-5:][::-1]
names = [pts[j][2] if len(pts[j]) > 2 else str(j) for j in np.flatnonzero(good)]
print("  largest RMS / mean A: " + ", ".join(f"{names[j]} {rel[j]*100:.1f}%" for j in worst))

if out:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    MA = np.full(nx * ny, np.nan); MA[m] = mean_a
    MD = np.full(nx * ny, np.nan); MD[m] = mean_d
    fig, axs = plt.subplots(1, 2, figsize=(18, 5), constrained_layout=True)
    ext = [-180, 180, -90, 90]
    im = axs[0].imshow(MA.reshape(ny, nx), origin="lower", extent=ext, cmap="viridis")
    fig.colorbar(im, ax=axs[0], label="m"); axs[0].set_title(f"time-mean HS, A ({os.path.basename(a_dir.rstrip('/'))})")
    v = np.nanpercentile(np.abs(MD), 99)
    im = axs[1].imshow(MD.reshape(ny, nx), origin="lower", extent=ext, cmap="RdBu_r", vmin=-v, vmax=v)
    fig.colorbar(im, ax=axs[1], label="m"); axs[1].set_title("time-mean HS, B - A")
    for ax in axs:
        ax.set_ylim(-80, 90)
    fig.savefig(out, dpi=80)
    print(f"wrote {out}")
