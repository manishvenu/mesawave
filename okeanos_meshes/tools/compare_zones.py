#!/usr/bin/env python
"""IBTrACS vs MESACLIP storm regions and the zones each gives, as maps.

usage: /glade/u/apps/opt/conda/envs/npl/bin/python -I okeanos_meshes/tools/compare_zones.py
Writes shapefiles/plots/regions_ibtracs_vs_mesaclip.png (where the two storm regions agree) and
shapefiles/plots/zones_ibtracs_vs_mesaclip.png (the zones of zones.yaml and zones_mesaclip.yaml, read from the yaml),
and prints the areas.
"""
import os

import geopandas as gpd
import matplotlib
import shapely
import yaml
from pyproj import Geod

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

SHP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "shapefiles")
OUT = os.path.join(SHP, "plots")
GSHHS = "/glade/work/manishrv/ww3_mesh/OceanMesh2D/datasets/GSHHS_shp/{}/GSHHS_{}_L1.shp"
BLUE, ORANGE, AQUA, VIOLET = "#257de0", "#f47230", "#00b894", "#6a4ce2"
LAND, EDGE = "0.85", "0.15"
geod = Geod(ellps="WGS84")


def area(g):
    return abs(geod.geometry_area_perimeter(g)[0]) / 1e12


def east(g):
    """Polygons west of 0 moved by +360, for maps across the dateline."""
    parts = getattr(g, "geoms", [g])
    return shapely.union_all([shapely.affinity.translate(p, 360) if p.centroid.x < 0 else p for p in parts])


def fill(ax, g, colour, label=None):
    if not g.is_empty:
        gpd.GeoSeries([g]).plot(ax=ax, color=colour, edgecolor=EDGE, linewidth=0.4, label=label)


def land(ax, res, box, dateline=False):
    lo, hi, la, lb = box
    path = GSHHS.format(res, res)
    if dateline:
        g = gpd.read_file(path, bbox=(lo, la, 180, lb)).geometry
        w = gpd.read_file(path, bbox=(-180, la, hi - 360, lb)).geometry.translate(360)
        g = gpd.GeoSeries(list(g) + list(w))
    else:
        g = gpd.read_file(path, bbox=(lo, la, hi, lb)).geometry
    # GSHHS has invalid rings, and matplotlib fills Eurasia wrongly unless it is clipped to the view
    g = g.make_valid().clip_by_rect(lo - 1, la - 1, hi + 1, lb + 1)
    g[~g.is_empty].plot(ax=ax, facecolor=LAND, edgecolor="0.35", linewidth=0.3)
    ax.set_xlim(lo, hi), ax.set_ylim(la, lb)


def legend(ax, items, **kw):
    ax.legend([plt.Rectangle((0, 0), 1, 1, facecolor=c, edgecolor=EDGE, linewidth=0.4) for c, _ in items],
              [t for _, t in items], framealpha=0.95, fontsize=9, **kw)


# --- the storm regions ---
ib = gpd.read_file(os.path.join(SHP, "tc_regions_smooth.shp")).union_all()
mc = gpd.read_file(os.path.join(SHP, "tc_regions_mesaclip_hist_smooth.shp")).union_all()
both, ib_only, mc_only = ib.intersection(mc), ib.difference(mc), mc.difference(ib)
items = [(BLUE, f"IBTrACS only ({area(ib_only):.1f}M km²)"),
         (ORANGE, f"MESACLIP only ({area(mc_only):.1f}M km²)"),
         (AQUA, f"both ({area(both):.1f}M km²)")]

fig = plt.figure(figsize=(16, 11))
gs = fig.add_gridspec(2, 2, height_ratios=[1.15, 1])
views = [(fig.add_subplot(gs[0, :]), "Global", "l", (-180, 180, -45, 62)),
         (fig.add_subplot(gs[1, 0]), "North Atlantic", "i", (-100, -5, 5, 55)),
         (fig.add_subplot(gs[1, 1]), "Northwest Pacific", "i", (100, 180, 0, 60))]
for ax, title, res, box in views:
    for g, (c, _) in zip([ib_only, mc_only, both], items):
        fill(ax, g, c)
    land(ax, res, box)
    ax.set_title(title, loc="left")
legend(views[0][0], items, loc="lower left", bbox_to_anchor=(0.36, 0.02))  # South Atlantic, empty
fig.suptitle(f"Storm-track regions (12 km): IBTrACS 1980–2024 ({area(ib):.1f}M km²) vs MESACLIP historical, "
             f"10 members, 1950–2005 ({area(mc):.1f}M km²)", x=0.01, ha="left", fontsize=13)
fig.tight_layout()
fig.savefig(os.path.join(OUT, "regions_ibtracs_vs_mesaclip.png"), dpi=90)
plt.close(fig)

# --- the zones of each yaml ---
KIND = {(5000.0, 25000.0): (VIOLET, "boxes: min 5, max 25 km"),
        (5000.0, 12000.0): (ORANGE, "boxes in storm regions: min 5, max 12 km"),
        (None, 12000.0): (BLUE, "storm regions: max 12 km")}


def zones(path):
    out = []
    for z in yaml.safe_load(open(path)):
        geo, ov = z["geometry"], z["overrides"]
        if geo["type"] == "shapefile":
            g = gpd.read_file(os.path.join(SHP, os.path.basename(geo["path"]))).union_all()
        else:
            g = shapely.box(geo["lon_min"], geo["lat_min"], geo["lon_max"], geo["lat_max"])
        out.append((z["name"], KIND[(ov.get("min_res"), ov.get("max_res"))][0], g))
    return out


sets = [("IBTrACS (zones.yaml)", zones(os.path.join(SHP, "zones.yaml"))),
        ("MESACLIP (zones_mesaclip.yaml)", zones(os.path.join(SHP, "zones_mesaclip.yaml")))]
fig, axs = plt.subplots(2, 2, figsize=(17, 11), gridspec_kw={"width_ratios": [1.6, 1]})
for row, (name, zs) in zip(axs, sets):
    for ax, title, box, dateline in [(row[0], "North America and Hawaii", (-170, -50, 10, 76), False),
                                     (row[1], "Aleutians and Northwest Pacific", (120, 215, 10, 70), True)]:
        for _, c, g in zs:
            fill(ax, east(g) if dateline else g, c)
        land(ax, "i", box, dateline)
        if dateline:
            ticks = range(120, 216, 20)
            ax.set_xticks(list(ticks), [f"{t}" if t <= 180 else f"{t - 360}" for t in ticks])
        ax.set_title(f"{name}: {title}", loc="left")
legend(axs[0, 0], list(KIND.values()), loc="upper right")  # Baffin Island, no zones
fig.suptitle("Refinement zones (no two overlap; global coasts 10 km elsewhere)", x=0.01, ha="left", fontsize=13)
fig.tight_layout()
fig.savefig(os.path.join(OUT, "zones_ibtracs_vs_mesaclip.png"), dpi=90)

for name, zs in sets:
    print(name)
    for n, _, g in zs:
        print(f"  {n:24s} {area(g):6.2f}M km²")
print(f"IBTrACS {area(ib):.1f}, MESACLIP {area(mc):.1f}, both {area(both):.1f}, IBTrACS only {area(ib_only):.1f}, "
      f"MESACLIP only {area(mc_only):.1f} (M km²)")
