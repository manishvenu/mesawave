"""Report on a WW3 mesh: size, spacing, checks, projected cost, and the yellow plot.

usage: report.py [FILE | NAME=FILE ...]   (no arguments: every meshes/*.msh and *.nc without a report yet)

Each file gets reports/NAME/ (NAME defaults to the file name without its extension): report.txt (what this prints),
report.json, and mesh_overview.png. Then it prints one line for every report in reports/, to compare meshes.

A mesh (.msh) must be Gmsh 2 ASCII as WW3 reads it: node lines "id lon lat depth" (ids 1..N in order; depth in m,
positive down, because ww3_grid.nml has UNST%SF = -1) and triangles (element type 2). Its plot colours each
triangle by nominal resolution (the edge of the equilateral triangle with the same spherical area).

A dx file (.nc) holds one 2-D field of target spacing (units m or km) on a regular lon-lat grid, dims (lat, lon).
Its node count is estimated: an even triangle mesh with spacing dx has one node per sqrt(3)/2 dx^2 of ocean. Ocean is
where dx is not NaN; if dx has no NaN, it is the coastline v2 was built from (GSHHS L1 and the Antarctic ice front).
Checked on v2's own size field (0.05 deg): 1,288,102 nodes estimated, 1,285,928 in the mesh. The plot is dx itself.
"""
import glob
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from plot_ww3_unstr import build_triangulation, make_mesh_overview, nominal_resolution_km, wrap180  # noqa: E402
from ww3_msh_to_esmf import parse_gmsh  # noqa: E402

ROOT = os.path.dirname(HERE)
REPORTS = os.path.join(ROOT, "reports")

# Projected cost: WW3's time per model day is taken as proportional to the node count, scaled from one run:
# wu025r005 v2 (1,285,928 nodes), MESACLIP HIST forcing, 600 s, WW3 on 16 Derecho nodes plus 2 for the data
# models and mediator (18 x 128 cores): 305 s per model day (job 8219321, 2026-11-17), 71k core-hours per
# simulated year. Check: scaled the same way from v2's ERA5 run (395 s/day), wu025r004 (1.30 times the nodes)
# would take 513 s/day; it took 481.5 (the proposal's Table 1), so for a mesh that size this runs ~7% high.
REF_NODES, REF_S_PER_DAY, REF_CORES = 1_285_928, 305.0, 18 * 128
BUDGET, SIM_YEARS = 110_000, 873  # proposal: core-hours per simulated year, simulated years
BANDS = [(0, 6, "<6"), (6, 8.5, "6-8.5"), (8.5, 11, "8.5-11"), (11, 13.5, "11-13.5"),
         (13.5, 22.5, "13.5-22.5"), (22.5, np.inf, ">=22.5")]
MIN_DEPTH = 5.0  # m, the mesh criteria's minimum depth
ZOOMS = [("Gulf", (-98, -80, 18, 31)), ("Alaska", (-170, -130, 52, 72)),
         ("Hawaii", (-161, -154, 18, 22.5)), ("S Atlantic at 0E", (-6, 6, -38, -28))]
COAST = ["/glade/work/manishrv/ww3_mesh/OceanMesh2D/datasets/GSHHS_shp/f/GSHHS_f_L1.shp",
         "/glade/work/manishrv/ww3_mesh/mesawave_mesh/regions/GSHHS_f_L5_clamp81.shp"]  # v2's coastline
SOUTH = -80.0  # v2's southern edge (open water ends ~78.7S)


def cost(nodes):
    s_day = REF_S_PER_DAY * nodes / REF_NODES
    per_year = s_day * 365 / 3600 * REF_CORES
    return dict(s_per_day=s_day, sypd=86400 / (s_day * 365), core_h_per_year=per_year,
                total_core_h=per_year * SIM_YEARS)


def cost_line(c):
    return (f"  projected (600 s, MESACLIP, 18 nodes): {c['s_per_day']:.0f} s per model day, {c['sypd']:.2f} SYPD, "
            f"{c['core_h_per_year'] / 1e3:.0f}k core-h per simulated year ({100 * c['core_h_per_year'] / BUDGET:.0f}% "
            f"of the 110k budget), {c['total_core_h'] / 1e6:.1f}M for {SIM_YEARS} years")


POLE = ("v2 blew up at the North Pole; the fix in use is a hole north of 88N "
        "(archive/oceanmesh2d/tools/polar_hole.py)")


def save(out, lines, warn, record):
    text = "\n".join(lines + [f"  WARNING: {w}" for w in warn])
    print(text, flush=True)
    with open(os.path.join(out, "report.txt"), "w") as f:
        f.write(text + "\n")
    with open(os.path.join(out, "report.json"), "w") as f:
        json.dump(dict(record, warnings=warn), f, indent=1)


def quality(lon, lat, tris):
    """4*sqrt(3)*area / (sum of squared edges), 1 for an equilateral triangle (chord lengths, spherical area)."""
    lam, phi = np.deg2rad(lon), np.deg2rad(lat)
    xyz = np.c_[np.cos(phi) * np.cos(lam), np.cos(phi) * np.sin(lam), np.sin(phi)] * 6371.0
    a, b, c = (xyz[tris[:, i]] - xyz[tris[:, j]] for i, j in [(0, 1), (1, 2), (2, 0)])
    l2 = (a**2).sum(1) + (b**2).sum(1) + (c**2).sum(1)
    area = np.sqrt(3) / 4 * nominal_resolution_km(lon, lat, tris) ** 2
    return 4 * np.sqrt(3) * area / l2


def report(name, path):
    out = os.path.join(REPORTS, name)
    os.makedirs(out, exist_ok=True)
    lon, lat, depth, tris = parse_gmsh(path, with_depth=True)
    lon = wrap180(lon)
    n, t = lon.size, len(tris)
    res = nominal_resolution_km(lon, lat, tris)
    q = quality(lon, lat, tris)
    pct = {p: float(np.percentile(res, p)) for p in (1, 5, 50, 95, 99)}
    bands = {lab: float(100 * np.mean((res >= lo) & (res < hi))) for lo, hi, lab in BANDS}
    orphans = n - np.unique(tris).size
    c = cost(n)

    lines = [f"{name}: {path}",
             f"  nodes {n:,}   triangles {t:,}   ({n / REF_NODES:.2f} x v2's nodes)",
             f"  spacing (km): min {res.min():.1f}  p1 {pct[1]:.1f}  p5 {pct[5]:.1f}  median {pct[50]:.1f}  "
             f"p95 {pct[95]:.1f}  p99 {pct[99]:.1f}  max {res.max():.1f}",
             "  share of triangles by spacing (km): " + "  ".join(f"{k} {v:.1f}%" for k, v in bands.items()),
             f"  triangle quality (1 = equilateral): median {np.median(q):.3f}  min {q.min():.3f}  "
             f"below 0.5: {int((q < 0.5).sum()):,}",
             f"  latitude {lat.min():.2f} to {lat.max():.2f}   longitude {lon.min():.2f} to {lon.max():.2f}",
             f"  depth (m): min {depth.min():.1f}  median {np.median(depth):.1f}  max {depth.max():.1f}  "
             f"shallower than {MIN_DEPTH:g} m: {int((depth < MIN_DEPTH).sum()):,}",
             cost_line(c)]
    warn = []
    if lat.max() > 88:
        warn.append(f"reaches {lat.max():.2f}N: {POLE}")
    if np.median(depth) < 0:
        warn.append("median depth is negative: ww3_grid expects depth positive down")
    if orphans:
        warn.append(f"{orphans:,} nodes are in no triangle")
    save(out, lines, warn, dict(name=name, path=path, nodes=n, triangles=t, spacing_pct=pct, bands=bands,
                                quality_median=float(np.median(q)), lat_max=float(lat.max()),
                                depth_min=float(depth.min()), **c))

    triang = build_triangulation(lon, lat, tris)
    make_mesh_overview(triang, ZOOMS, os.path.join(out, "mesh_overview.png"), 4, 27, name, "auto", dpi=170)


def read_dx(path):
    """lon, lat (cell centres), dx (km), ocean mask, whether the file masked land, and estimated nodes per cell."""
    import xarray as xr
    ds = xr.open_dataset(path)
    fields = [v for v in ds.data_vars.values() if v.ndim == 2]
    if len(fields) != 1:
        sys.exit(f"{path}: expected one 2-D field of target spacing, found {[v.name for v in fields]}")
    v = fields[0]
    units = v.attrs.get("units", "")
    if units not in ("m", "km"):
        sys.exit(f"{path}: {v.name} needs units m or km, not {units!r}")
    dx = v.values.astype(float) / (1000.0 if units == "m" else 1.0)
    lat, lon = ds[v.dims[0]].values.astype(float), ds[v.dims[1]].values.astype(float)
    if np.isclose(lon[-1] - lon[0], 360):  # both -180 and 180: drop the repeat
        lon, dx = lon[:-1], dx[:, :-1]
    if lon.max() > 180:  # 0..360 to -180..180, as the coastline is
        k = int(np.argmax(lon >= 180))
        lon, dx = np.r_[lon[k:] - 360, lon[:k]], np.roll(dx, -k, axis=1)
    d = lon[1] - lon[0]
    if not (np.allclose(np.diff(lon), d) and np.allclose(np.abs(np.diff(lat)), d)):
        sys.exit(f"{path}: dx must be on a regular lon-lat grid, dims (lat, lon), same spacing in both")
    masked = not np.isfinite(dx).all()
    ocean = np.isfinite(dx) & (lat[:, None] > SOUTH)
    if not masked:
        import geopandas as gpd
        import pandas as pd
        from rasterio import features
        from rasterio.transform import from_origin
        shp = pd.concat([gpd.read_file(p) for p in COAST])
        land = features.rasterize(((g, 1) for g in shp.geometry), out_shape=dx.shape, dtype="uint8",
                                  transform=from_origin(lon[0] - d / 2, lat.max() + d / 2, d, d)).astype(bool)
        ocean &= ~(land[::-1] if lat[0] < lat[-1] else land)
    area = 6371.0**2 * np.deg2rad(d) ** 2 * np.cos(np.deg2rad(lat))[:, None]
    per = np.zeros_like(dx)
    per[ocean] = (2 / np.sqrt(3) * area / dx**2)[ocean]
    return lon, lat, dx, ocean, masked, per


def report_dx(name, path):
    out = os.path.join(REPORTS, name)
    os.makedirs(out, exist_ok=True)
    lon, lat, dx, ocean, masked, per = read_dx(path)
    n = int(round(per.sum()))
    x, w = dx[ocean], per[ocean]
    i = np.argsort(x)
    cum = np.cumsum(w[i]) / w.sum()
    pct = {p: float(x[i][np.searchsorted(cum, p / 100)]) for p in (1, 5, 50, 95, 99)}  # by node, not by cell
    bands = {lab: float(100 * w[(x >= lo) & (x < hi)].sum() / w.sum()) for lo, hi, lab in BANDS}
    lat_max = float(lat[ocean.any(axis=1)].max())
    c = cost(n)
    lines = [f"{name}: {path}",
             f"  dx file: about {n:,} nodes and {2 * n:,} triangles estimated ({n / REF_NODES:.2f} x v2's nodes)",
             f"  ocean: {'where dx is not NaN' if masked else 'no NaN in dx, so v2 coastline'}, south of "
             f"{-SOUTH:g}S left out; grid {lon[1] - lon[0]:g} deg",
             f"  target spacing (km), share of nodes: min {x.min():.1f}  p1 {pct[1]:.1f}  p5 {pct[5]:.1f}  "
             f"median {pct[50]:.1f}  p95 {pct[95]:.1f}  p99 {pct[99]:.1f}  max {x.max():.1f}",
             "  share of nodes by spacing (km): " + "  ".join(f"{k} {v:.1f}%" for k, v in bands.items()),
             cost_line(c)]
    warn = [f"ocean reaches {lat_max:.2f}N: {POLE}"] if lat_max > 88 else []
    save(out, lines, warn, dict(name=name, path=path, estimated=True, nodes=n, triangles=2 * n, spacing_pct=pct,
                                bands=bands, lat_max=lat_max, **c))
    plot_dx(lon, lat, dx, ocean, n, os.path.join(out, "mesh_overview.png"), name)


def plot_dx(lon, lat, dx, ocean, n, outpath, title):
    """dx over the ocean (land grey), whole globe and the same zooms as the mesh plot."""
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle
    d = lon[1] - lon[0]
    m = np.ma.masked_where(~ocean, dx)
    kw = dict(cmap="viridis", vmin=4, vmax=27, interpolation="nearest", origin="lower" if lat[0] < lat[-1] else "upper",
              extent=(lon[0] - d / 2, lon[-1] + d / 2, lat.min() - d / 2, lat.max() + d / 2))
    fig = plt.figure(figsize=(11, 8.8), dpi=170)
    gs = fig.add_gridspec(2, len(ZOOMS), hspace=0.28, wspace=0.12, height_ratios=[1.0, 0.85])
    axg = fig.add_subplot(gs[0, :])
    axg.set_facecolor("0.8")
    im = axg.imshow(m, **kw)
    axg.set_xlabel("lon"); axg.set_ylabel("lat")
    axg.set_title(f"about {n:,} nodes (estimated), coloured by target spacing", fontsize=11, loc="left")
    for k, (name, (lon0, lon1, lat0, lat1)) in enumerate(ZOOMS):
        axg.add_patch(Rectangle((lon0, lat0), lon1 - lon0, lat1 - lat0, fill=False, ec="red", lw=1.3))
        axg.annotate(name, (lon1, lat1), textcoords="offset points", xytext=(5, 6), fontsize=8, color="red",
                     bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.75))
        ax = fig.add_subplot(gs[1, k])
        ax.set_facecolor("0.8")
        ax.imshow(m, **kw)
        ax.set_xlim(lon0, lon1); ax.set_ylim(lat0, lat1)
        ax.set_title(name, fontsize=10, loc="left"); ax.set_xlabel("lon")
        if k == 0:
            ax.set_ylabel("lat")
    cb = fig.colorbar(im, ax=fig.axes, shrink=0.7, pad=0.015, aspect=30)
    cb.set_label("target spacing dx (km)")
    fig.suptitle(title, fontsize=13, x=0.02, ha="left", y=0.995)
    fig.savefig(outpath, facecolor="white", bbox_inches="tight")
    plt.close(fig)
    print("wrote", outpath)


def table():
    rows = [json.load(open(p)) for p in sorted(glob.glob(os.path.join(REPORTS, "*", "report.json")))]
    print(f"\n{'mesh':<24}{'nodes':>11}{'median km':>11}{'<11 km':>8}{'s/day':>7}{'SYPD':>6}"
          f"{'core-h/yr':>11}{'budget':>8}{'max lat':>9}")
    for r in rows:
        fine = sum(v for k, v in r["bands"].items() if k in ("<6", "6-8.5", "8.5-11"))
        label = r["name"] + (" (dx)" if r.get("estimated") else "")
        print(f"{label:<24}{r['nodes']:>11,}{r['spacing_pct']['50']:>11.1f}{fine:>7.1f}%{r['s_per_day']:>7.0f}"
              f"{r['sypd']:>6.2f}{r['core_h_per_year'] / 1e3:>10.0f}k{100 * r['core_h_per_year'] / BUDGET:>7.0f}%"
              f"{r['lat_max']:>9.2f}")
    if any(r.get("estimated") for r in rows):
        print("(dx): estimated from a dx file; '<11 km' is the share of nodes, otherwise of triangles")


def main(args):
    todo = []
    for a in args:
        name, _, path = a.rpartition("=")
        todo.append((name or os.path.splitext(os.path.basename(path))[0], os.path.abspath(path)))
    if not args:
        for p in sorted(glob.glob(os.path.join(ROOT, "meshes", "*.msh")) + glob.glob(os.path.join(ROOT, "meshes", "*.nc"))):
            name = os.path.splitext(os.path.basename(p))[0]
            if not os.path.exists(os.path.join(REPORTS, name, "report.json")):
                todo.append((name, p))
        print(f"{len(todo)} new mesh(es) in meshes/")
    for name, path in todo:
        (report_dx if path.endswith(".nc") else report)(name, path)
    table()


if __name__ == "__main__":
    main(sys.argv[1:])
