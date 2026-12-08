"""Compare two MESACLIP WW3 runs on different meshes: health, wave height by storm-region type, storm peaks, cost.

usage: compare_mesaclip_runs.py CASE_A CASE_B OUTDIR [--labels A,B] [--member 10] [--spinup-days 7]
                                [--regions A.shp B.shp] [--tracks FIGSHARE_DIR]

CASE_* are case directories (~/croc_cases/NAME); each run directory is $CIME_OUTPUT_ROOT/NAME/run (default
/glade/derecho/scratch/$USER). The *.ww3.hi.*.nc files of the two runs are paired by date stamp. Writes to OUTDIR:
- health.png: area-weighted global mean HS, global max HS, max HS north of 85N, HS at the node nearest the pole;
- mean_hs.png: time-mean HS of A after the spin-up, and B - A, on 0.5-degree cells (mean of each mesh's nodes in
  a cell), with both runs' storm regions outlined;
- storms.png: for each storm of the member's MESACLIP tracks (Fu, figshare 10.6084/m9.figshare.29903654) during
  the run, the highest HS of any node within 300 km of the storm centre, every 6 h;
- summary.md: cost from the cases' timing files, the health numbers, B - A by storm-region type (cells in A's
  regions only, B's only, both, neither), and the storm table.
"""
import argparse
import datetime as dt
import glob
import os
import re

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import netCDF4
import numpy as np
import shapely
import xarray as xr
from matplotlib.colors import LinearSegmentedColormap
from scipy.spatial import cKDTree

R = 6371.0
CELL = 0.5
NEAR_KM = 300.0
TOOLS = os.path.dirname(os.path.abspath(__file__))
SHP = os.path.join(TOOLS, "..", "shapefiles")
COL_A, COL_B = "#257de0", "#f47230"

p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
p.add_argument("case_a")
p.add_argument("case_b")
p.add_argument("outdir")
p.add_argument("--labels", default=None, help="two labels, comma-separated (default: the case names)")
p.add_argument("--member", type=int, default=10)
p.add_argument("--spinup-days", type=float, default=7.0, dest="spinup")
p.add_argument("--regions", nargs=2, default=[os.path.join(SHP, "tc_regions_smooth.shp"),
                                              os.path.join(SHP, "tc_regions_mesaclip_hist_smooth.shp")])
p.add_argument("--tracks", default="/glade/work/manishrv/ww3_mesh/tc_tracks/figshare_29903654")
args = p.parse_args()
os.makedirs(args.outdir, exist_ok=True)
cases = [os.path.abspath(os.path.expanduser(c)) for c in (args.case_a, args.case_b)]
labels = args.labels.split(",") if args.labels else [os.path.basename(c) for c in cases]
root = os.environ.get("CIME_OUTPUT_ROOT", f"/glade/derecho/scratch/{os.environ['USER']}")
rundirs = [os.path.join(root, os.path.basename(c), "run") for c in cases]


def hist_files(d):
    out = {}
    for f in glob.glob(os.path.join(d, "*.ww3.hi.*.nc")):
        m = re.search(r"(\d{4})-(\d{2})-(\d{2})-(\d{5})\.nc$", f)
        if m:
            y, mo, da, s = map(int, m.groups())
            out[dt.datetime(y, mo, da) + dt.timedelta(seconds=s)] = f
    return out


def read(f, var):
    with netCDF4.Dataset(f) as nc:
        return np.ma.filled(nc[var][0].ravel().astype(np.float64), np.nan)


def xyz(lon, lat):
    lo, la = np.deg2rad(lon), np.deg2rad(lat)
    return np.c_[np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la)] * R


def inside(geom, lon, lat):
    """Point-in-region for lon in -180..180, whichever longitude range the shapefile uses."""
    return (shapely.contains_xy(geom, lon, lat) | shapely.contains_xy(geom, lon + 360, lat)
            | shapely.contains_xy(geom, lon - 360, lat))


def latlon(la, lo):
    return f"{abs(la):.1f}°{'N' if la >= 0 else 'S'} {abs(lo):.1f}°{'E' if lo >= 0 else 'W'}"


def read_regions(path):
    import pyproj
    os.environ.setdefault("PROJ_DATA", pyproj.datadir.get_data_dir())
    import geopandas as gpd
    return shapely.union_all(gpd.read_file(path).geometry.values)


def timing(case):
    """One row per cesm_timing file of the case."""
    rows = []
    for f in sorted(glob.glob(os.path.join(case, "timing", "cesm_timing.*"))):
        t = open(f).read()
        g = lambda pat: float(re.search(pat, t).group(1))
        days = g(r"run length\s*:\s*([\d.]+) days")
        pes = g(r"total pes active\s*:\s*(\d+)")
        init, run, fin = g(r"Init Time\s*:\s*([\d.]+)"), g(r"Run Time\s*:\s*([\d.]+)"), g(r"Final Time\s*:\s*([\d.]+)")
        rows.append(dict(job=f.split(".")[-3], days=days, pes=pes, init=init, sday=run / days,
                         cost=g(r"Model Cost:\s*([\d.]+)"), sypd=g(r"Model Throughput:\s*([\d.]+)"),
                         coreh=pes * (init + run + fin) / 3600))
    return rows


# --- meshes, cells, regions --------------------------------------------------------------------------------------
fa, fb = hist_files(rundirs[0]), hist_files(rundirs[1])
times = sorted(set(fa) & set(fb))
assert times, f"no paired history files in {rundirs}"
start = times[0] + dt.timedelta(days=args.spinup)
print(f"{labels[0]}: {len(fa)} files, {labels[1]}: {len(fb)}; {len(times)} paired, {times[0]} to {times[-1]}; "
      f"means from {start}")
mesh = []
for f in (fa[times[0]], fb[times[0]]):
    lon, lat = read(f, "lon"), read(f, "lat")
    lon = (lon + 180) % 360 - 180
    x = xyz(lon, lat)
    tree = cKDTree(x)
    spacing = tree.query(x, k=7)[0][:, 1:].mean(axis=1)  # mean distance to the 6 nearest nodes ~ edge length
    nx, ny = int(360 / CELL), int(180 / CELL)
    cell = (np.clip(((lat + 90) / CELL).astype(int), 0, ny - 1) * nx
            + np.clip(((lon + 180) / CELL).astype(int), 0, nx - 1))
    mesh.append(dict(lon=lon, lat=lat, tree=tree, spacing=spacing, cell=cell, pole=int(np.argmax(lat)),
                     north=lat > 85))
ncell = nx * ny
clat = -90 + CELL * (np.arange(ny) + 0.5)
clon = -180 + CELL * (np.arange(nx) + 0.5)
CLON, CLAT = np.meshgrid(clon, clat)
w = np.cos(np.deg2rad(CLAT)).ravel()
reg = [read_regions(r) for r in args.regions]
in_a, in_b = (inside(g, CLON.ravel(), CLAT.ravel()) for g in reg)
kinds = {f"{labels[0]} regions only": in_a & ~in_b, f"{labels[1]} regions only": in_b & ~in_a,
         "both": in_a & in_b, "neither": ~in_a & ~in_b}

# --- storms of the member during the run -------------------------------------------------------------------------
tf = glob.glob(os.path.join(args.tracks, f"TCinfo_CESM-HR_BHIST_*_e{args.member:03d}.nc"))
assert len(tf) == 1, tf
ds = xr.open_dataset(tf[0], decode_times=False)
assert ds.track_time.attrs["units"] == "days since 1920-01-01 00:00:00"
tt = ds.track_time.values
fixes = []  # (storm, time, lon, lat, wspd)
for k in range(tt.shape[0]):
    ok = np.isfinite(tt[k])
    for j in np.where(ok)[0]:
        t = dt.datetime(1920, 1, 1) + dt.timedelta(hours=int(round(tt[k, j] * 24)))
        if times[0] <= t <= times[-1]:
            fixes.append((k, t, (float(ds.track_lon.values[k, j]) + 180) % 360 - 180,
                          float(ds.track_lat.values[k, j]), float(ds.track_wspd.values[k, j])))
storms = sorted({f[0] for f in fixes})
print(f"member {args.member:03d}: {len(storms)} storms with {len(fixes)} 6-hourly positions during the run")
fix_at = {}
for i, f in enumerate(fixes):
    fix_at.setdefault(f[1], []).append(i)
fix_xyz = xyz(np.array([f[2] for f in fixes]), np.array([f[3] for f in fixes])) if fixes else np.zeros((0, 3))
near = [[m["tree"].query_ball_point(fix_xyz[i], NEAR_KM) for i in range(len(fixes))] for m in mesh]
peak = np.full((len(fixes), 2), np.nan)

# --- one pass over the paired times ------------------------------------------------------------------------------
health = {k: np.full((len(times), 2), np.nan) for k in ("mean", "max", "north", "pole")}
where_max = [None, None]
csum = np.zeros((2, ncell))
cnt = 0
for it, t in enumerate(times):
    cm = np.full((2, ncell), np.nan)
    for r, (f, m) in enumerate(zip((fa[t], fb[t]), mesh)):
        hs = read(f, "HS")
        ok = np.isfinite(hs)
        s = np.bincount(m["cell"][ok], hs[ok], ncell)
        n = np.bincount(m["cell"][ok], minlength=ncell)
        cm[r] = np.where(n > 0, s / np.maximum(n, 1), np.nan)
        k = int(np.nanargmax(hs))
        health["max"][it, r], health["north"][it, r] = hs[k], np.nanmax(hs[m["north"]])
        health["pole"][it, r] = hs[m["pole"]]
        if where_max[r] is None or hs[k] > where_max[r][0]:
            where_max[r] = (hs[k], m["lat"][k], m["lon"][k], t)
        for i in fix_at.get(t, []):
            if near[r][i]:
                peak[i, r] = np.nanmax(hs[near[r][i]])
    both = np.isfinite(cm).all(axis=0)
    for r in range(2):
        health["mean"][it, r] = np.sum(w[both] * cm[r, both]) / np.sum(w[both])
    if t >= start:
        csum += np.where(both, cm, 0)  # cells wet in both runs at every time stay wet
        cnt += 1
    if it % 20 == 0:
        print(f"  {t}")
assert cnt, "no times after the spin-up"
mean = np.where(csum[0] > 0, csum / cnt, np.nan)
diff = mean[1] - mean[0]
wet = np.isfinite(diff)

# --- figures -----------------------------------------------------------------------------------------------------
x = np.array(times)
fig, axs = plt.subplots(2, 2, figsize=(11, 6.5), sharex=True)
for ax, (key, title) in zip(axs.flat, [("mean", "Global mean HS (area-weighted)"), ("max", "Global max HS"),
                                       ("north", "Max HS north of 85°N"), ("pole", "HS at the node nearest the pole")]):
    for r, c in enumerate((COL_A, COL_B)):
        ax.plot(x, health[key][:, r], color=c, lw=2, label=labels[r])
    ax.axvspan(times[0], start, color="0.92", lw=0)
    ax.set_title(title, loc="left", fontsize=10)
    ax.set_ylim(bottom=0)  # so centimetre differences near the pole don't look large
    ax.set_ylabel("m")
    ax.grid(color="0.9")
axs[0, 0].text(times[0], axs[0, 0].get_ylim()[1], " spin-up", va="top", fontsize=8, color="0.4")
axs[0, 0].legend(frameon=False)
fig.autofmt_xdate()
fig.tight_layout()
fig.savefig(os.path.join(args.outdir, "health.png"), dpi=130)
plt.close(fig)

div = LinearSegmentedColormap.from_list("ab", [COL_A, "#ececec", COL_B])
fig, axs = plt.subplots(2, 1, figsize=(11, 10))
lim = np.nanpercentile(np.abs(diff), 99)
for ax, data, cmap, vmin, vmax, title in [
        (axs[0], mean[0], "Blues", 0, np.nanpercentile(mean[0], 99.5), f"{labels[0]}: mean HS (m) after the spin-up"),
        (axs[1], diff, div, -lim, lim, f"{labels[1]} − {labels[0]}: mean HS (m); orange = {labels[1]} higher")]:
    im = ax.pcolormesh(clon, clat, data.reshape(ny, nx), cmap=cmap, vmin=vmin, vmax=vmax, shading="nearest")
    ax.set_facecolor("0.55")  # land, darker than the difference map's zero
    for g, ls, lab in ((reg[0], "--", labels[0]), (reg[1], "-", labels[1])):
        for poly in getattr(g, "geoms", [g]):
            for ring in [poly.exterior, *poly.interiors]:
                xs, ys = ring.xy
                for off in (0, -360):
                    ax.plot(np.array(xs) + off, ys, ls=ls, color="k", lw=0.6)
    ax.plot([], [], "k--", lw=0.6, label=f"{labels[0]} storm regions")
    ax.plot([], [], "k-", lw=0.6, label=f"{labels[1]} storm regions")
    ax.set_xlim(-180, 180)
    ax.set_ylim(-78, 80)  # 0.5-degree cells near the pole are narrower than the mesh
    ax.set_aspect("equal")
    ax.set_title(title, loc="left", fontsize=10)
    fig.colorbar(im, ax=ax, shrink=0.7)
axs[1].legend(loc="lower left", fontsize=8, frameon=True)
fig.tight_layout()
fig.savefig(os.path.join(args.outdir, "mean_hs.png"), dpi=130)
plt.close(fig)

if storms:
    ncol = min(3, len(storms))
    nrow = int(np.ceil(len(storms) / ncol))
    fig, axs = plt.subplots(nrow, ncol, figsize=(4.2 * ncol, 3 * nrow), squeeze=False)
    for ax, s in zip(axs.flat, storms):
        ii = [i for i, f in enumerate(fixes) if f[0] == s]
        ts = [fixes[i][1] for i in ii]
        for r, c in enumerate((COL_A, COL_B)):
            ax.plot(ts, peak[ii, r], color=c, lw=2, marker="o", ms=4, label=labels[r])
        ax.set_title(f"storm {s}: {ts[0]:%d %b}–{ts[-1]:%d %b}, max wind {max(fixes[i][4] for i in ii):.0f} m/s",
                     loc="left", fontsize=9)
        ax.set_ylabel(f"max HS within {NEAR_KM:.0f} km (m)", fontsize=8)
        ax.tick_params(labelsize=7)
        ax.grid(color="0.9")
    axs.flat[0].legend(frameon=False, fontsize=8)
    for ax in list(axs.flat)[len(storms):]:
        ax.axis("off")
    fig.autofmt_xdate()
    fig.tight_layout()
    fig.savefig(os.path.join(args.outdir, "storms.png"), dpi=130)
    plt.close(fig)

# --- summary.md --------------------------------------------------------------------------------------------------
L = [f"# {labels[0]} vs {labels[1]}: MESACLIP member {args.member:03d}, {times[0]:%Y-%m-%d %H}Z to {times[-1]:%Y-%m-%d %H}Z",
     "", f"{len(times)} paired 6-hourly outputs; means and maps from {start:%Y-%m-%d %H}Z (first "
     f"{args.spinup:g} days are spin-up).", "", "## Cost", "",
     "| run | job | days | s per model day | core-h per simulated year | % of 110k | SYPD | init (s) | core-h used |",
     "|---|---|---|---|---|---|---|---|---|"]
for lab, case in zip(labels, cases):
    for row in timing(case):
        L.append(f"| {lab} | {row['job']} | {row['days']:g} | {row['sday']:.1f} | {row['cost']:,.0f} | "
                 f"{100 * row['cost'] / 110e3:.0f}% | {row['sypd']:.2f} | {row['init']:.0f} | {row['coreh']:,.0f} |")
L += ["", "## Health", "", "| | " + " | ".join(labels) + " |", "|---|---|---|"]
L.append("| largest HS (m), where, when | " + " | ".join(
    f"{v:.1f} at {latlon(la, lo)}, {t:%d %b %H}Z" for v, la, lo, t in where_max) + " |")
L.append("| max HS north of 85°N (m) | " + " | ".join(f"{np.nanmax(health['north'][:, r]):.2f}" for r in range(2)) + " |")
L.append("| max HS at the node nearest the pole (m) | "
         + " | ".join(f"{np.nanmax(health['pole'][:, r]):.2f}" for r in range(2)) + " |")
L.append("| global mean HS, last output (m) | " + " | ".join(f"{health['mean'][-1, r]:.2f}" for r in range(2)) + " |")
L += ["", f"## Mean HS by storm-region type ({labels[1]} − {labels[0]}, area-weighted over 0.5° cells)", "",
      f"| cells | area share | mean HS {labels[0]} (m) | mean difference (cm) | % | RMS (cm) | cells with |diff| > 5% |",
      "|---|---|---|---|---|---|---|"]
for name, sel in list(kinds.items()) + [("all", np.ones_like(wet))]:
    s = sel & wet
    ww = w[s]
    a, d = mean[0, s], diff[s]
    L.append(f"| {name} | {100 * ww.sum() / w[wet].sum():.0f}% | {np.sum(ww * a) / ww.sum():.2f} | "
             f"{100 * np.sum(ww * d) / ww.sum():+.1f} | {100 * np.sum(ww * d) / np.sum(ww * a):+.1f}% | "
             f"{100 * np.sqrt(np.sum(ww * d ** 2) / ww.sum()):.1f} | "
             f"{100 * ww[np.abs(d) > 0.05 * a].sum() / ww.sum():.0f}% |")
if storms:
    L += ["", f"## Storms (member {args.member:03d}): highest HS within {NEAR_KM:.0f} km of the centre", "",
          f"| storm | dates | max wind (m/s) | positions in {labels[0]}-only / {labels[1]}-only / both / neither "
          f"regions | spacing near track (km) {labels[0]} / {labels[1]} | peak HS (m) {labels[0]} / {labels[1]} | "
          "difference |", "|---|---|---|---|---|---|---|"]
    fx = np.array([f[2] for f in fixes])
    fy = np.array([f[3] for f in fixes])
    fa_in, fb_in = inside(reg[0], fx, fy), inside(reg[1], fx, fy)
    for s in storms:
        ii = np.array([i for i, f in enumerate(fixes) if f[0] == s])
        ts = [fixes[i][1] for i in ii]
        cls = [int(np.sum(c[ii])) for c in (fa_in & ~fb_in, fb_in & ~fa_in, fa_in & fb_in, ~fa_in & ~fb_in)]
        sp = [np.nanmedian([np.median(mesh[r]["spacing"][near[r][i]]) if near[r][i] else np.nan for i in ii])
              for r in range(2)]
        pk = np.nanmax(peak[ii], axis=0)
        L.append(f"| {s} | {ts[0]:%d %b %H}Z–{ts[-1]:%d %b %H}Z | {max(fixes[i][4] for i in ii):.0f} | "
                 f"{' / '.join(map(str, cls))} | {sp[0]:.0f} / {sp[1]:.0f} | {pk[0]:.2f} / {pk[1]:.2f} | "
                 f"{100 * (pk[1] - pk[0]) / pk[0]:+.1f}% |")
L += ["", "Figures: `health.png`, `mean_hs.png`, `storms.png`."]
open(os.path.join(args.outdir, "summary.md"), "w").write("\n".join(L) + "\n")
print("\n".join(L))
