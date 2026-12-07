"""Shapefiles (WGS84 lon-lat) of the tropical-cyclone criteria, to apply to a mesh.

usage: storm_shapefiles.py [OUTDIR]   (default: okeanos_meshes/shapefiles)

Writes:
- tc_regions_hull.shp: the 12 km regions wu025r005 used. From IBTrACS 1980-2024, track points of tropical systems at
  34 kt or more (US agency wind, else WMO); 0.5-degree cells where at least 0.5 storms a year pass within 300 km
  (North Atlantic storms counted apart from the rest); gaps closed; ~100 km margin added all round; cut at 1000 km
  from the coast in the North Atlantic and 500 km elsewhere; patches under 12 cells dropped; holes filled; then each
  region replaced by its convex hull in lon-lat (one for the North Atlantic, one per patch elsewhere). The hulls
  reach past the cut: up to ~2,000 km offshore in the central Atlantic.
- tc_regions_nohull.shp: the same before the hull step, so the 1000/500 km cut holds.
- tc_regions_smooth.shp: the no-hull regions with smoother outlines: each mask (North Atlantic, other basins) blurred
  by a 1-degree Gaussian and contoured at 0.5. Half the vertices; ~0.6M km2 added in notches, ~1.2M trimmed off
  corners and spikes (of 51M).
- storm_tracks.shp: the tracks behind them, one record per storm, made of the runs of consecutive qualifying track
  points (split at the dateline).
- north_atlantic/: the same three for the North Atlantic alone (Gulf, Caribbean, US East Coast), from North Atlantic
  storms only. In tc_regions_hull it is merged with the east Pacific off Mexico, where the two hulls overlap.
Polygon fields: id, area_km2. Track fields: sid, name, season, basin (first basin), maxwind_kt.

The regions are rebuilt from the storm-frequency raster regions.py saved (tc_raster.npz), with its functions copied
here, and checked cell for cell against the mask it used.
"""
import os
import sys

import numpy as np
import pandas as pd
import shapefile
from pyproj import Geod
from scipy import ndimage
from shapely.geometry import Polygon, box
from skimage import measure
from skimage.morphology import convex_hull_image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(HERE), "shapefiles")
W = "/glade/work/manishrv/ww3_mesh/mesawave_mesh"
RASTER = f"{W}/regions/tc_raster.npz"
IBTRACS = f"{W}/data/ibtracs/ibtracs.since1980.list.v04r01.csv"
GRID, TC_YEARS, THRESHOLD, BELT_NA, BELT_OT = 0.5, (1980, 2024), 0.5, 1000.0, 500.0  # as regions.py
SMOOTH = 2  # cells (1 degree): the Gaussian behind tc_regions_smooth
WGS84 = ('GEOGCS["WGS 84",DATUM["WGS_1984",SPHEROID["WGS 84",6378137,298.257223563]],PRIMEM["Greenwich",0],'
         'UNIT["degree",0.0174532925199433]]')

z = np.load(RASTER)
glon, dcoast = z["lon"], z["dcoast"]
freq, freq_na = z["freq"], z["freq_na"]
freq_ot = np.maximum(freq - freq_na, 0)


# ---- copied from archive/oceanmesh2d/mesawave_mesh/regions.py
def tc_mask(th, belt_km, f):
    m = f >= th
    m = ndimage.binary_closing(m, iterations=2)
    m = ndimage.binary_dilation(m, iterations=2)  # ~100 km margin for poleward shift
    m &= dcoast <= belt_km
    lab, n = ndimage.label(m)
    sizes = ndimage.sum(m, lab, range(1, n + 1))
    m = np.isin(lab, 1 + np.where(sizes >= 12)[0])
    return ndimage.binary_fill_holes(m)


def hull(m, whole=False):
    empty = np.where(~m.any(axis=0))[0]
    s = empty[np.argmin(np.abs(glon[empty]))] if empty.size else 0
    r = np.roll(m, -s, axis=1)
    lab = r.astype(int) if whole else ndimage.label(r)[0]
    out = np.zeros_like(r)
    for k, sl in enumerate(ndimage.find_objects(lab), 1):
        if sl is not None:
            out[sl] |= convex_hull_image(lab[sl] == k)
    return np.roll(out, s, axis=1)


def polys(g):
    if g.is_empty:
        return []
    if isinstance(g, Polygon):
        return [Polygon(g.exterior)]
    return [Polygon(p.exterior) for p in getattr(g, "geoms", []) if isinstance(p, Polygon)]


def mask_to_polys(m):
    pad = np.pad(m.astype(float), 1)
    out = []
    for c in measure.find_contours(pad, 0.5):
        lat = -90 + (c[:, 0] - 1 + 0.5) * GRID
        lon = -180 + (c[:, 1] - 1 + 0.5) * GRID
        p = Polygon(np.c_[lon, lat]).buffer(0)
        p = p.intersection(box(-180, -90, 180, 90)).simplify(0.1)
        out += [q for q in polys(p) if q.area >= 4 * GRID**2]
    return out
# ----


def write_polygons(path, ps):
    geod = Geod(ellps="WGS84")
    with shapefile.Writer(path, shapeType=shapefile.POLYGON) as w:
        w.field("id", "N", 4)
        w.field("area_km2", "N", 12)
        for i, p in enumerate(ps, 1):
            ring = list(p.exterior.coords)
            area = abs(geod.polygon_area_perimeter(*zip(*ring))[0]) / 1e6
            if Polygon(ring).exterior.is_ccw:  # shapefile outer rings run clockwise
                ring = ring[::-1]
            w.poly([ring])
            w.record(i, round(area))
    open(path + ".prj", "w").write(WGS84)
    print(f"{path}.shp: {len(ps)} polygons")


na, ot = tc_mask(THRESHOLD, BELT_NA, freq_na), tc_mask(THRESHOLD, BELT_OT, freq_ot)
hulled = hull(na, whole=True) | hull(ot)
assert np.array_equal(hulled, z["mask_0.5"]), "rebuilt hull mask differs from the one wu025r005 used"
print(f"hull mask matches tc_raster.npz cell for cell ({int(hulled.sum())} cells)")
NA_OUT = os.path.join(OUT, "north_atlantic")
os.makedirs(NA_OUT, exist_ok=True)
write_polygons(os.path.join(OUT, "tc_regions_hull"), mask_to_polys(hulled))
write_polygons(os.path.join(OUT, "tc_regions_nohull"), mask_to_polys(na | ot))
write_polygons(os.path.join(NA_OUT, "tc_region_hull"), mask_to_polys(hull(na, whole=True)))
write_polygons(os.path.join(NA_OUT, "tc_region_nohull"), mask_to_polys(na))


def smooth(m):
    """m blurred by a Gaussian of SMOOTH cells (periodic in lon); its 0.5 contour is m's outline without the
    0.5-degree steps, spikes and notches."""
    return ndimage.gaussian_filter(m.astype(float), SMOOTH, mode=("nearest", "wrap"))


write_polygons(os.path.join(OUT, "tc_regions_smooth"), mask_to_polys(np.maximum(smooth(na), smooth(ot))))
write_polygons(os.path.join(NA_OUT, "tc_region_smooth"), mask_to_polys(smooth(na)))

# ---- tracks, filtered as regions.py filters them
df = pd.read_csv(IBTRACS, skiprows=[1], low_memory=False, keep_default_na=False,
                 usecols=["SID", "SEASON", "NAME", "BASIN", "NATURE", "LAT", "LON", "WMO_WIND", "USA_WIND",
                          "TRACK_TYPE"])
for c in ["SEASON", "LAT", "LON", "WMO_WIND", "USA_WIND"]:
    df[c] = pd.to_numeric(df[c], errors="coerce")
df = df[(df.TRACK_TYPE == "main") & df.SEASON.between(*TC_YEARS)]
df["wind"] = df.USA_WIND.fillna(df.WMO_WIND)
df["ok"] = (df.NATURE == "TS") & (df.wind >= 34)


def write_tracks(path, basin=None):
    """One record per storm (those whose first basin is `basin`, if given)."""
    n_storms = n_single = 0
    with shapefile.Writer(path, shapeType=shapefile.POLYLINE) as w:
        for name, kind, size in [("sid", "C", 13), ("name", "C", 32), ("season", "N", 4), ("basin", "C", 2),
                                 ("maxwind_kt", "N", 4)]:
            w.field(name, kind, size)
        for sid, g in df.groupby("SID", sort=False):
            ok = g.ok.values
            if not ok.any() or (basin and g.BASIN.iloc[0] != basin):
                continue
            lon = np.where(g.LON.values > 180, g.LON.values - 360, g.LON.values)
            lat = g.LAT.values
            run = np.cumsum(np.r_[True, ok[1:] != ok[:-1]])           # runs of equal ok
            cut = np.r_[False, np.abs(np.diff(lon)) > 180]               # dateline jumps
            part_id = run + np.cumsum(cut) * 100000
            parts = []
            for k in np.unique(part_id[ok]):
                i = (part_id == k) & ok
                if i.sum() >= 2:
                    parts.append(list(zip(lon[i], lat[i])))
            if not parts:
                n_single += 1
                continue
            w.line(parts)
            w.record(sid, g.NAME.iloc[0][:32], int(g.SEASON.iloc[0]), g.BASIN.iloc[0],
                     int(np.nanmax(g.wind[g.ok])))
            n_storms += 1
    open(path + ".prj", "w").write(WGS84)
    print(f"{path}.shp: {n_storms} storms ({n_single} with a single qualifying track point left out)")


write_tracks(os.path.join(OUT, "storm_tracks"))
write_tracks(os.path.join(NA_OUT, "storm_tracks"), basin="NA")
