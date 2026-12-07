"""Helpers and checks for the notebooks in mesh/learn/.

You write the functions in the notebooks. The check_* functions here test them on tiny meshes with known answers and on
random meshes, using properties any correct answer must have. Reading this file is allowed, but try the exercise first.
"""
import numpy as np
import matplotlib.pyplot as plt
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import ConvexHull, Delaunay

SMOKE_MESH = "/glade/work/manishrv/ww3_mesh/learn/smoke_x4.msh"  # our pipeline's global test mesh, 79,546 nodes


# ---------------------------------------------------------------- points and meshes
def hex_lattice(radius=8.0, spacing=1.0):
    """Points of a perfect equilateral-triangle lattice inside a disk of the given radius."""
    h = spacing * np.sqrt(3) / 2
    pts = []
    for j in range(-int(radius / h) - 1, int(radius / h) + 2):
        x = np.arange(-radius - spacing, radius + spacing, spacing) + (j % 2) * spacing / 2
        pts.append(np.c_[x, np.full_like(x, j * h)])
    p = np.vstack(pts)
    return p[np.hypot(p[:, 0], p[:, 1]) <= radius]


def jitter(p, amount, seed=0):
    """Move every point by a random offset of up to `amount` in x and in y."""
    return p + np.random.default_rng(seed).uniform(-amount, amount, p.shape)


def triangulate(p):
    """Delaunay triangles of 2-D points: an (F, 3) array of node numbers, counted from 0."""
    return Delaunay(p).simplices


def show(p, tri, five=(), seven=(), ax=None, title=None):
    """Draw a 2-D mesh; nodes listed in `five` are drawn blue and nodes in `seven` red."""
    ax = ax or plt.gca()
    ax.triplot(p[:, 0], p[:, 1], tri, lw=0.5, color="0.4")
    ax.plot(p[list(five), 0], p[list(five), 1], "o", color="tab:blue", ms=6, label="5 neighbours")
    ax.plot(p[list(seven), 0], p[list(seven), 1], "o", color="tab:red", ms=6, label="7 neighbours")
    ax.set_aspect("equal")
    if title:
        ax.set_title(title)
    return ax


def load_msh(path=SMOKE_MESH):
    """Read a Gmsh 2 mesh as WW3 reads it: returns lon, lat, depth (one per node) and tri (F, 3), counted from 0."""
    lines = open(path).read().split("\n")
    i = lines.index("$Nodes")
    n = int(lines[i + 1])
    nodes = np.array([l.split() for l in lines[i + 2:i + 2 + n]], dtype=float)
    j = lines.index("$Elements", i)
    m = int(lines[j + 1])
    el = [l.split() for l in lines[j + 2:j + 2 + m]]
    tri = np.array([e[3 + int(e[2]):] for e in el if e[1] == "2"], dtype=np.int64) - 1
    return nodes[:, 1], nodes[:, 2], nodes[:, 3], tri


def count_loops(bedges):
    """How many separate loops a set of boundary edges (B, 2) forms: one per coastline."""
    ids, inv = np.unique(np.asarray(bedges), return_inverse=True)
    inv = inv.reshape(-1, 2)
    g = coo_matrix((np.ones(len(inv)), (inv[:, 0], inv[:, 1])), shape=(ids.size, ids.size))
    return connected_components(g, directed=False)[0]


# ---------------------------------------------------------------- test meshes
def _small():
    """(name, points, triangles, E, B) for tiny meshes you can count by hand."""
    one = np.array([[0, 0], [1, 0], [0.5, 0.8]]), np.array([[0, 1, 2]])
    two = np.array([[0, 0], [1, 0], [0.5, 0.8], [1.5, 0.8]]), np.array([[0, 1, 2], [1, 3, 2]])
    ang = np.arange(6) * np.pi / 3
    fan = np.vstack([[0, 0], np.c_[np.cos(ang), np.sin(ang)]]), np.array([[0, i, i % 6 + 1] for i in range(1, 7)])
    return [("one triangle", *one, 3, 3), ("two triangles", *two, 5, 4), ("hexagon fan", *fan, 12, 6)]


def _random(seeds=(1, 2, 3)):
    out = []
    for s in seeds:
        p = jitter(hex_lattice(6 + s), 0.3, seed=s)
        out.append((f"shaken lattice (seed {s})", p, triangulate(p)))
    out.append(("random points", np.random.default_rng(7).uniform(0, 10, (300, 2)), None))
    return [(n, p, t if t is not None else triangulate(p)) for n, p, t in out]


def holey_mesh():
    """A shaken lattice with one hole in the middle (triangles removed, nodes renumbered)."""
    p = jitter(hex_lattice(8), 0.2, seed=4)
    t = triangulate(p)
    keep = np.hypot(*p[t].mean(1).T) > 2.5
    used = np.unique(t[keep])
    new = -np.ones(len(p), np.int64)
    new[used] = np.arange(used.size)
    return p[used], new[t[keep]]


def _sides(tri):
    return {frozenset(map(int, s)) for t in tri for s in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0]))}


def _ok(cond, msg):
    print(("PASS  " if cond else "FAIL  ") + msg)
    return bool(cond)


def _call(fn, *args):
    try:
        return fn(*args)
    except NotImplementedError:
        print("not written yet")
        return None


# ---------------------------------------------------------------- checks
def check_edges(edges):
    """edges(tri) -> (E, 2) array, each edge once."""
    good = True
    for name, p, t, E, B in _small() + [(n, p, t, None, None) for n, p, t in _random()]:
        e = _call(edges, t)
        if e is None:
            return False
        e = np.asarray(e)
        if e.ndim != 2 or e.shape[1] != 2:
            return _ok(False, f"{name}: expected shape (E, 2), got {e.shape}")
        got = [frozenset(map(int, x)) for x in e]
        dup = len(got) - len(set(got))
        want = _sides(t)
        good &= _ok(dup == 0 and set(got) == want,
                    f"{name}: {len(got)} edges" + (f", {dup} listed twice" if dup else "")
                    + ("" if set(got) == want else f", but the triangles have {len(want)}"))
    return good


def check_boundary_edges(boundary_edges):
    """boundary_edges(tri) -> (B, 2) array of the edges used by only one triangle."""
    good = True
    for name, p, t, E, B in _small():
        b = _call(boundary_edges, t)
        if b is None:
            return False
        good &= _ok(len(b) == B, f"{name}: {len(b)} boundary edges (expected {B})")
    for name, p, t in _random():
        b = _call(boundary_edges, t)
        hull = {frozenset(map(int, s)) for s in ConvexHull(p).simplices}  # a Delaunay mesh's boundary is the hull
        got = {frozenset(map(int, s)) for s in np.asarray(b)}
        good &= _ok(got == hull, f"{name}: {len(got)} boundary edges; the convex hull has {len(hull)}")
    return good


def check_triangle_formula(predicted_F):
    """predicted_F(V, B) -> number of triangles of a mesh shaped like a disk (one boundary loop, no holes)."""
    good = True
    cases = [(n, len(p), t, B) for n, p, t, E, B in _small()]
    for n, p, t in _random():
        cases.append((n, len(p), t, len(ConvexHull(p).simplices)))
    for name, V, t, B in cases:
        f = _call(predicted_F, V, B)
        if f is None:
            return False
        good &= _ok(f == len(t), f"{name}: V={V}, B={B}: you predict {f}, the mesh has {len(t)}")
    return good


def check_degree(degree):
    """degree(tri, n) -> array of length n: how many edges (neighbours) each node has."""
    good = True
    for name, p, t, E, B in _small():
        d = _call(degree, t, len(p))
        if d is None:
            return False
        d = np.asarray(d)
        good &= _ok(d.shape == (len(p),) and d.sum() == 2 * E,
                    f"{name}: degrees sum to {d.sum()} (2E = {2 * E})")
    d = np.asarray(degree(_small()[2][2], 7))
    good &= _ok(d[0] == 6 and (d[1:] == 3).all(), f"hexagon fan: centre {d[0]} (expect 6), rim {sorted(set(d[1:]))} (expect 3)")
    p = hex_lattice(6)
    t = triangulate(p)
    inner = np.hypot(p[:, 0], p[:, 1]) < 4.5
    d = np.asarray(degree(t, len(p)))
    good &= _ok((d[inner] == 6).all(), f"perfect lattice: interior degrees {sorted(set(d[inner].tolist()))} (expect only 6)")
    return good


def check_defect_total(defect_total):
    """defect_total(tri, n) -> sum over interior nodes of (6 - degree) plus sum over boundary nodes of (4 - degree)."""
    good = True
    disks = [(n, len(p), t) for n, p, t, E, B in _small()] + [(n, len(p), t) for n, p, t in _random()]
    for name, n, t in disks:
        s = _call(defect_total, t, n)
        if s is None:
            return False
        good &= _ok(s == 6, f"{name}: {s}")
    p, t = holey_mesh()
    s = defect_total(t, len(p))
    print(f"      a disk with one hole: {s}  (did you predict it? The PASS lines above are disks.)")
    return good


def check_quality(quality):
    """quality(p, tri) -> array, 4*sqrt(3)*area / (sum of squared side lengths): 1 for equilateral, 0 for flat."""
    s3 = np.sqrt(3)
    cases = [("equilateral", np.array([[0, 0], [1, 0], [0.5, s3 / 2]]), 1.0),
             ("right isosceles", np.array([[0, 0], [1, 0], [0, 1]]), s3 / 2),
             ("flat", np.array([[0, 0], [1, 0], [2, 0]]), 0.0)]
    good = True
    for name, p, want in cases:
        q = _call(quality, p, np.array([[0, 1, 2]]))
        if q is None:
            return False
        q = float(np.ravel(q)[0])
        good &= _ok(abs(q - want) < 1e-9, f"{name}: {q:.6f} (expect {want:.6f})")
    p = jitter(hex_lattice(5), 0.3, seed=5)
    t = triangulate(p)
    a = np.pi / 7
    rot = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
    q0, q1 = np.ravel(quality(p, t)), np.ravel(quality(1000 * p @ rot.T + 3, t))
    good &= _ok(np.allclose(q0, q1), "same values after scaling by 1000, rotating and shifting")
    t2 = t[:, [0, 2, 1]]
    good &= _ok(np.allclose(q0, np.ravel(quality(p, t2))), "same values when the triangles' corners are listed the other way round")
    return good
