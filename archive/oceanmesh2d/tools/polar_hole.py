"""Cut a hole at the North Pole in a WW3 Gmsh mesh: drop every node north of LAT and every triangle touching one.

usage: polar_hole.py IN.msh OUT.msh [LAT [PLOT.png]]   (LAT default 88)

Why: WW3 does its triangle geometry in longitude-latitude and leaves the triangle around the pole as it is
(FIX_PERIODCITY in w3triamd.F90), and wave heights blow up there (docs/source/wave_mesh_in_cesm.md). CESM's tripole
wave grid wtx2_3v2 masks everything north of 88N for the same reason. To ww3_grid the hole is one more island: with
UGOBCAUTO = F, every boundary node is coast.

The new edge is made one simple loop: triangles at pinch points (boundary nodes with more than two boundary edges)
and triangles with three boundary edges are removed too, within 1 degree of LAT. Nodes left without triangles are
dropped and the rest renumbered in their old order; node lines are copied unchanged apart from the number.
PLOT.png shows the triangles north of LAT - 3 before and after, seen from above the pole.
"""
import sys

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

R = 6371.0
src, dst = sys.argv[1:3]
LAT = float(sys.argv[3]) if len(sys.argv) > 3 else 88.0
plot = sys.argv[4] if len(sys.argv) > 4 else None

lines = open(src).read().split("\n")
i = lines.index("$Nodes")
n = int(lines[i + 1])
nodes = lines[i + 2:i + 2 + n]
assert lines[i + 2 + n] == "$EndNodes"
j = lines.index("$Elements", i + 2 + n)
m = int(lines[j + 1])
E = np.array([l.split() for l in lines[j + 2:j + 2 + m]], dtype=np.int64)
assert lines[j + 2 + m] == "$EndElements"
assert (E[:, 1] == 2).all(), "only triangles expected"
xyz = np.array([l.split() for l in nodes], dtype=float)
assert (xyz[:, 0] == np.arange(1, n + 1)).all(), "node numbers must be 1..N"
lon, lat = xyz[:, 1], xyz[:, 2]
tri = E[:, 6:9] - 1
print(f"{src}: {n:,} nodes, {m:,} triangles; northernmost node {lat.max():.3f}N")


def boundary(t):
    """Boundary edges (node pairs used by one triangle) and, per triangle, how many of its edges are boundary."""
    e = np.sort(np.stack([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]], axis=1), axis=2)  # (ntri, 3, 2)
    key = e[..., 0] * n + e[..., 1]
    u, inv, c = np.unique(key.ravel(), return_inverse=True, return_counts=True)
    once = (c == 1)[inv].reshape(key.shape)
    return e[once], once.sum(1)


def area_km2(t):
    p = np.radians(np.stack([lon[t], lat[t]], axis=-1))
    v = np.stack([np.cos(p[..., 1]) * np.cos(p[..., 0]), np.cos(p[..., 1]) * np.sin(p[..., 0]), np.sin(p[..., 1])], -1)
    return 0.5 * np.linalg.norm(np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0]), axis=1) * R**2


zone = lat > LAT - 1.0
keep = ~(lat[tri] > LAT).any(1)
for it in range(100):
    be, nbe = boundary(tri[keep])
    per_node = np.bincount(be.ravel(), minlength=n)
    pinch = np.where((per_node > 2) & zone)[0]
    lone = np.flatnonzero(keep)[(nbe == 3) & zone[tri[keep]].any(1)]
    if not pinch.size and not lone.size:
        break
    print(f"  pass {it + 1}: {pinch.size} pinch nodes, {lone.size} loose triangles near the edge; removing")
    keep &= ~np.isin(tri, pinch).any(1)
    keep[lone] = False
else:
    sys.exit("the edge did not settle in 100 passes")

used = np.zeros(n, bool)
used[tri[keep]] = True
new = np.cumsum(used)  # 1-based new numbers for used nodes
t_new = new[tri[keep]]
print(f"removed {n - used.sum():,} nodes and {(~keep).sum():,} triangles ({area_km2(tri[~keep]).sum():,.0f} km2); "
      f"northernmost node now {lat[used].max():.3f}N")

be, _ = boundary(tri[keep])
edge = be[zone[be].all(1)]
ids = np.unique(edge)
g = coo_matrix((np.ones(len(edge)), (np.searchsorted(ids, edge[:, 0]), np.searchsorted(ids, edge[:, 1]))),
               shape=(ids.size, ids.size))
loops = connected_components(g, directed=False)[0]
print(f"new edge: {ids.size} boundary nodes, {loops} loop(s), latitude {lat[ids].min():.3f} to {lat[ids].max():.3f}N; "
      f"1/cos(lat) at most {1 / np.cos(np.radians(lat[ids].max())):.0f}")
outside = np.bincount(be.ravel(), minlength=n)
print(f"pinch nodes anywhere in the mesh: {np.sum(outside > 2)}")

with open(dst, "w") as f:
    f.write("$MeshFormat\n2 0 8\n$EndMeshFormat\n$Nodes\n%d\n" % used.sum())
    f.write("".join(f"{k}  {nodes[i].split(None, 1)[1]}\n" for k, i in enumerate(np.flatnonzero(used), 1)))
    f.write("$EndNodes\n$Elements\n%d\n" % len(t_new))
    f.write("".join(f"{k}  2  3  0  {k}  0  {a}  {b}  {c}\n" for k, (a, b, c) in enumerate(t_new, 1)))
    f.write("$EndElements\n")
print(f"wrote {dst}: {used.sum():,} nodes, {len(t_new):,} triangles")

if plot:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    r = (90 - lat) * np.pi / 180 * R
    x, y = r * np.sin(np.radians(lon)), -r * np.cos(np.radians(lon))
    near = (lat[tri] > LAT - 3).all(1)
    fig, ax = plt.subplots(1, 2, figsize=(13, 6.5))
    for a, title, show in ((ax[0], "before", near), (ax[1], f"after: hole north of {LAT:g}N", near & keep)):
        a.triplot(x, y, tri[show], lw=0.4, color="0.3")
        if title == "before":
            a.triplot(x, y, tri[near & ~keep], lw=0.6, color="tab:red")
        th = np.linspace(0, 2 * np.pi, 361)
        rr = (90 - LAT) * np.pi / 180 * R
        a.plot(rr * np.cos(th), rr * np.sin(th), "--", color="tab:blue", lw=1)
        a.plot(0, 0, "k+", ms=12)
        a.set_aspect("equal")
        a.set_title(title)
        a.set_xlabel("km from the pole")
    ax[0].text(0.02, 0.02, "red: removed; dashed: %gN; +: North Pole" % LAT, transform=ax[0].transAxes)
    fig.tight_layout()
    fig.savefig(plot, dpi=130)
    print(f"wrote {plot}")
