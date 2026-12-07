# okeanos_meshes: new WW3 meshes and their analysis

Drop a mesh in `meshes/`, run `analyze.sh` on it, and read the report. Claude only analyses the meshes dropped here.

## Where things are

| Path | What |
|---|---|
| `meshes/NAME.msh`, `meshes/NAME.nc` | Drop meshes (or dx files, see below) here. A link to `/glade/work/manishrv/ww3_mesh/okeanos_meshes/meshes`. |
| `analyze.sh` | The one command: report and CESM staging for each mesh. |
| `reports/NAME/` | `report.txt`, `report.json`, `mesh_overview.png` (the yellow plot), `analyze.log`. A link to `.../okeanos_meshes/reports`. |
| `/glade/work/manishrv/ww3_mesh/okeanos_meshes/grid_inp/NAME/` | What CESM reads: `mod_def.ww3`, `NAME_ESMFmesh.nc`, the namelists, a copy of the mesh. |
| `shapefiles/` | The tropical-cyclone regions and storm tracks, to apply to a mesh. A link to `.../okeanos_meshes/shapefiles`. |
| `tools/report.py`, `tools/stage.sh` | The two steps `analyze.sh` runs. |
| `tools/compare_ww3_hs.py` | Wave height of two runs, on any meshes. |
| `tools/plot_ww3_unstr.py` | The yellow plot, and wave-height maps from a run. |
| `tools/storm_shapefiles.py` | Makes `shapefiles/`. |
| `tools/ww3_msh_to_esmf.py`, `tools/derecho_ww3_env.sh`, `tools/grid_inp_template` | Used by `stage.sh`: the coupler's mesh, the module environment, and the `ww3_grid` program and namelists (a link to `/glade/work/manishrv/ww3_mesh/tools/grid_inp_template`). |

Data lives on `/glade/work` because each full-size mesh is ~180 MB and its staged files ~1 GB.

**Mesh format.** Gmsh 2 ASCII, as WW3 reads it: node lines `id lon lat depth`, ids 1 to N in order, depth in metres
and positive down (`ww3_grid.nml` sets `UNST%SF = -1`); triangles are element type 2. The file name without `.msh`
names everything made from it.

**dx files.** A NetCDF of target spacing (`meshes/NAME.nc`) gets an estimate before there is a mesh: one 2-D field,
dims `(lat, lon)`, `units` m or km, on a regular grid of any spacing (lon −180..180 or 0..360). Land can be NaN; if
nothing is NaN, ocean is the coastline `v2` was built from (GSHHS L1 and the Antarctic ice front, south of 80°S left
out). Nodes are counted as an even triangle mesh would have them, one per √3/2·dx² of ocean; on `v2`'s own size field
this gives 1,288,102 (0.05° grid) or 1,287,943 (0.1°) against the mesh's 1,285,928. The report then has the cost,
the spacing shares by node, and the yellow plot drawn from dx. It only holds if the mesh hits dx with near-even
triangles, and it can't be staged or run: that needs the `.msh`.

## Analyse a mesh

From Casper or Derecho:

```bash
okeanos_meshes/analyze.sh okeanos_meshes/meshes/NAME.msh     # several meshes: one job each
```

It submits one Derecho develop job per mesh (NCGD0011, ~10–15 min for a full-size mesh) and prints its number. The
job writes `reports/NAME/` and stages the mesh for CESM. Read `reports/NAME/report.txt` and `mesh_overview.png`, or
`analyze.log` for everything including the staging. The report has:

- nodes and triangles;
- spacing: percentiles of each triangle's nominal resolution (the edge of the equilateral triangle with the same
  area), and the share of triangles in bands around the criteria (5, 7, 10, 12 and 25 km);
- triangle quality (1 = equilateral);
- checks: the northernmost node (`v2` blew up at the North Pole; the fix in use is a hole north of 88°N), depths
  (shallower than 5 m, negative), nodes in no triangle;
- projected time per model day, simulated years per day, and core-hours per simulated year against the 110k budget
  and for all 873 simulated years;
- a table with one line per mesh in `reports/`. `wu025r005_v2p` (the in-house mesh in use) and `wu025r004` (Ali's,
  the proposal's) are there as references.

**How the cost is projected.** WW3's time per model day is taken as proportional to the node count, scaled from
`v2` with MESACLIP forcing at 600 s on 18 Derecho nodes (WW3 on 16, the data models and mediator on 2): 305 s per
model day, 71k core-hours per simulated year (job 8219321). Scaled the same way, `wu025r004` would cost 7% more than
it did, so treat the projection as a slight overestimate for larger meshes. A mesh with a larger share of small
triangles may also need more solver iterations per step; only a run shows that.

**Staging.** `stage.sh` runs `ww3_grid` (which marks nodes as sea or coast and writes `mod_def.ww3`) with the base
case's own `ww3_grid`, so `mod_def.ww3` matches that case's WW3 build, and writes the coupler's mesh. It never moves
CESM's `wu025r005` link. The base case is the ERA5 one unless `BASECASE` is set:
`BASECASE=~/croc_cases/mesaclip_ww3_wu025r005 okeanos_meshes/analyze.sh ...`. The log ends with the `xmlchange`
that points a case at the files.

## Run a case

Clone the base case with `--keepexe` (on Derecho), point it at the staged files, and submit:

| Base case | Forcing | Use |
|---|---|---|
| `~/croc_cases/era5uw_ww3_wu025r005` | ERA5 10 m winds, Dec 2023 | compare with `v2` and Ali's mesh on the same winds; Alper's archived runs on Ali's mesh used a wind file that differs from 12-17 03Z, so compare to 12-17 00Z |
| `~/croc_cases/mesaclip_ww3_wu025r005` | MESACLIP HIST, member 010, from 2000 | the project's forcing; DOCN and DICE sit on the wave mesh too |

```bash
/glade/work/manishrv/installs/CESM_wu2r05/cime/scripts/create_clone --case ~/croc_cases/NEW --clone ~/croc_cases/BASECASE --keepexe
cd ~/croc_cases/NEW
./xmlchange WW3_MODDEF=...,WW3_GRID_INP_DIR=...,WAV_DOMAIN_MESH=...   # from analyze.log
./xmlchange STOP_N=5,REST_OPTION=never
./case.setup && ./case.submit
```

Both base cases charge NCGD0039, which needs the user's OK for each run. `WAV_NX` can
stay as it is: only the mediator's history uses it, and it warns.

## Compare runs

```bash
PY="/glade/u/apps/opt/conda/envs/npl/bin/python -I"
$PY okeanos_meshes/tools/compare_ww3_hs.py A_HIST_DIR B_HIST_DIR /glade/work/altuntas/ww3.input/ABDOLALI_grid/Global_setup/points.list OUT.png
$PY okeanos_meshes/tools/plot_ww3_unstr.py RUNDIR --mesh okeanos_meshes/meshes/NAME.msh --outdir OUTDIR    # HS maps
```

`compare_ww3_hs.py` gives bias and RMS on 0.5° cells (any two meshes), at every node (same mesh), and at the nearest
node to each of Ali's 638 points (buoys and more).

## Storm-track shapefiles

`shapefiles/` (WGS84 longitude-latitude, made by `tools/storm_shapefiles.py`):

| File | What |
|---|---|
| `tc_regions_hull` | The 12 km tropical-cyclone regions `wu025r005` used (9 polygons, 74M km² including land). |
| `tc_regions_nohull` | The same regions before the convex-hull step (11 polygons, 51M km²), so they stay within 1,000 km of the coast in the North Atlantic and 500 km elsewhere; the hulls reach ~2,000 km out in the central Atlantic. |
| `tc_regions_smooth` | The no-hull regions with smoother outlines (1° Gaussian blur of each mask, contoured): 11 polygons, 532 vertices against 1,061, 50.6M km² (0.6M added in notches, 1.2M trimmed off corners and spikes). |
| `storm_tracks` | The 3,803 storm tracks behind them (fields `sid`, `name`, `season`, `basin`, `maxwind_kt`). |
| `north_atlantic/` | One region to start with: `tc_region_hull` (1 polygon, 25.8M km²), `tc_region_nohull` (2: the main region, 15.0M km², and the Cape Verde one, 1.0M km²), `tc_region_smooth` (2, 15.9M km², 115 vertices) and `storm_tracks` (595 storms that start in the North Atlantic), from North Atlantic storms only. In `tc_regions_hull` this region is merged with the east Pacific off Mexico, where the two hulls overlap. |

Cost of 12 km inside each set, added to `mesawave_v0.01`'s dx without a ramp (as `v0.02` did; this reproduces `v0.02`
to 150 nodes): North Atlantic no-hull +43k nodes, all regions no-hull +82k (smooth +81k), hull +166k.

How the regions are made: IBTrACS 1980–2024, track points of tropical systems at 34 kt or more (US agency wind, else
WMO); 0.5° cells where at least 0.5 such storms a year pass within 300 km (North Atlantic storms counted apart);
gaps closed; ~100 km margin added all round; cut at 1,000 km from the coast in the North Atlantic and 500 km
elsewhere; small patches dropped and holes filled; then, for the hull version, each region replaced by its convex
hull. `wu025r005` put 12 km spacing inside the regions, growing to 25 km about 90 km outside. The tracks are the runs
of qualifying track points, so a storm's weak or extratropical stretches are left out, and 110 storms with a single
qualifying point have no line.

## Other tools

In `archive/oceanmesh2d/tools/`, from the OceanMesh2D route: `grading_compare.py` (how fast spacing changes, "is
one smoother?") and `polar_hole.py` (cuts the mesh north of a latitude) read any Gmsh mesh; `defect_compare.py` and
`quality_compare.py` (5/7-neighbour nodes, triangle shape) need `msh_to_ptb.py` first and the old size raster. The
US 5 km coastal bands `wu025r005` used are in `/glade/work/manishrv/ww3_mesh/mesawave_mesh/regions/nests_na1000_ot500_hull.geojson`
(`kind: us`), not yet as shapefiles.
