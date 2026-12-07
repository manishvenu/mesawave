#!/usr/bin/env python
"""Shapefiles for the zones in shapefiles/zones.yaml: the US boxes and the storm-track regions, cut so they don't overlap.

Where two zones overlapped, okeanos_mesh applied only one zone's limits: the first v0.1.0 lost the 5 km US coast
inside the storm regions, the next ones lost the 12 km storm regions inside the US boxes. okeanos_mesh already grades
the US coasts by the shelf (5 km at the coast, finer for longer over wide shelves), so the zones only need to say where
and with what limits. Cut apart:

  us_boxes            the US boxes outside the storm regions       min 5 km, max 25 km
  us_boxes_storm      the US boxes inside the storm regions        min 5 km, max 12 km
  alaska_boxes        the same for the Alaska boxes
  alaska_boxes_storm  (MESACLIP's regions reach the Aleutians; IBTrACS's don't, and empty zones aren't written)
  tc_regions_zone     the storm regions outside all the boxes      max 12 km

US boxes (as zones.yaml had them): continental US -130..-60, 20..52; Hawaii -163..-152, 15..27; Puerto Rico and the US
Virgin Islands -68..-63, 16..20. Alaska boxes: -180..-128, 47..76 and 165..180, 47..60, less the corner they share with
the continental US box (130-128W, 47-52N).

usage: /glade/u/apps/opt/conda/envs/npl/bin/python -I okeanos_meshes/tools/zone_shapefiles.py [REGIONS [PNG]]
REGIONS is the storm-track shapefile in shapefiles/ (default tc_regions_smooth, IBTrACS). Prints each zone's area
and vertex count, checks that none overlap, and draws them over the coastline (to PNG if given). Each set of regions
gets its own files, named after the part of REGIONS between tc_regions and _smooth: us_boxes.shp for IBTrACS
(zones.yaml), us_boxes_mesaclip_hist.shp for tc_regions_mesaclip_hist_smooth (zones_mesaclip.yaml).
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "shapefiles")
US_BOXES = [(-130, 20, -60, 52), (-163, 15, -152, 27), (-68, 16, -63, 20)]  # lon_min, lat_min, lon_max, lat_max
ALASKA_BOXES = [(-180, 47, -128, 76), (165, 47, 180, 60)]
COASTLINE = "/glade/work/manishrv/ww3_mesh/OceanMesh2D/datasets/GSHHS_shp/i/GSHHS_i_L1.shp"


def main(regions="tc_regions_smooth", png=None):
    import geopandas as gpd
    import shapely
    from pyproj import Geod

    tag = regions.removeprefix("tc_regions").removesuffix("_smooth")
    tc = gpd.read_file(os.path.join(OUT, f"{regions}.shp")).union_all()
    us = shapely.union_all([shapely.box(*b) for b in US_BOXES])
    ak = shapely.union_all([shapely.box(*b) for b in ALASKA_BOXES]).difference(us)
    zones = {"us_boxes": us.difference(tc), "us_boxes_storm": us.intersection(tc),
             "alaska_boxes": ak.difference(tc), "alaska_boxes_storm": ak.intersection(tc),
             "tc_regions_zone": tc.difference(us).difference(ak)}

    geod = Geod(ellps="WGS84")
    print(f"{'zone':18s} {'area (M km2, land too)':>23s} {'polygons':>9s} {'vertices':>9s}")
    for name, g in zones.items():
        parts = [p for p in getattr(g, "geoms", [g]) if p.geom_type == "Polygon" and not p.is_empty]
        g = zones[name] = shapely.MultiPolygon(parts)
        if not parts:
            print(f"{name:18s} {'empty, not written':>23s}")
            continue
        gpd.GeoDataFrame({"name": [name]}, geometry=[g], crs="EPSG:4326").to_file(os.path.join(OUT, f"{name}{tag}.shp"))
        print(f"{name:18s} {abs(geod.geometry_area_perimeter(g)[0]) / 1e12:23.2f} {len(parts):9d} "
              f"{shapely.get_num_coordinates(g):9d}")
    names = list(zones)
    for i, n in enumerate(names):
        for m in names[i + 1:]:
            assert zones[n].intersection(zones[m]).area < 1e-9, f"{n} and {m} overlap"
    print("no two zones overlap")

    if png:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        land = gpd.read_file(COASTLINE, bbox=(-180, 0, -50, 60))
        colours = {"us_boxes": "tab:purple", "us_boxes_storm": "tab:orange", "alaska_boxes": "tab:purple",
                   "alaska_boxes_storm": "tab:orange", "tc_regions_zone": "tab:blue"}
        fig, axs = plt.subplots(1, 3, figsize=(20, 7), gridspec_kw={"width_ratios": [2.2, 1.4, 1]})
        for ax, (title, box) in zip(axs, [("North America", (-170, -40, 5, 55)), ("Gulf and Caribbean", (-100, -58, 14, 33)),
                                          ("Hawaii", (-165, -150, 14, 28))]):
            for n, g in zones.items():
                gpd.GeoSeries([g]).plot(ax=ax, color=colours[n], alpha=0.5, edgecolor="k", linewidth=0.5)
            land.plot(ax=ax, facecolor="0.85", edgecolor="0.1", linewidth=0.4)
            ax.set_xlim(box[:2]), ax.set_ylim(box[2:]), ax.set_title(title)
        handles = [plt.Rectangle((0, 0), 1, 1, color=colours[n], alpha=0.5)
                   for n in ["us_boxes", "us_boxes_storm", "tc_regions_zone"]]
        axs[0].legend(handles, ["US/Alaska boxes: min 5, max 25 km", "US/Alaska boxes in storm regions: min 5, max 12 km",
                                "storm regions: max 12 km"], loc="lower left")
        fig.tight_layout()
        fig.savefig(png, dpi=90)
        print(f"plot: {png}")


if __name__ == "__main__":
    main(*sys.argv[1:])
