# CLAUDE.md

Guidance for Claude Code in this repo. Claude: keep this file current. When an
open question is answered, move it to "Decisions" with the answer.

## Project

MESAWAVE: a global ensemble of ocean wave climate projections. WAVEWATCH III
(WW3) runs standalone on a global unstructured mesh, forced one way by MESACLIP
output through CESM's data models (CDEPS). The full plan is
`docs/source/proposal.pdf`. Current thinking is in the newest file in
`docs/source/discussions/`.

- **WW3 mesh:** from a NOAA collaborator. 1.67M nodes, 25 km open ocean,
  10 km coasts, 5 km US coasts, 600 s implicit timestep. Its in-house
  replacement, wu025r005 (1.29M nodes, OceanMesh2D), is archived in `archive/oceanmesh2d/`; new
  meshes come from the user and are analysed in `okeanos_meshes/`.
- **MESACLIP:** CESM1.3 high-res (0.25° atmosphere, 0.1° ocean and sea ice).
  https://project.cgd.ucar.edu/projects/MESACLIP/. 10-member historical
  ensemble plus future transient runs; PI control, historical and some future
  runs are on GDEX.
- **Runs:** members 5, 9, 10 with 6-hourly forcing: historical 1950–2005, and
  RCP 2.6/4.5/6.0/8.5 for 2006–2020, 2040–2060, 2080–2100. Member 10 with
  1-hourly forcing for 2000–2020.
- **Forcing:** 6-hourly 10 m winds; daily surface currents, ice concentration
  and ice thickness; floe diameter derived from concentration and thickness.
- **Later:** possible WW3-MOM6-CICE6 coupled runs, which need full DATM
  forcing, not just winds.

## Layout

- `mesaclip_cdeps/`: MESACLIP into CESM through CDEPS.
  - `describe_mesaclip_variables.py` and `list_mesaclip_variables.py` (scripts for the user) print what
    MESACLIP has on GDEX. Keep these simple.
  - `claude/`: tooling Claude runs. `generate_{datm,docn,dice}_streams.py` write CPLHIST-style
    CDEPS streams files for MESACLIP, blank where unknown and checked for
    required fields. `cdeps_streams.py` is the shared writer.
    `add_mesaclip_to_cesm.py` (data in `mesaclip.py`) regenerates the MESACLIP XML
    and cap/CMake registration on the `cdeps/` submodule, starting from
    `stream-daterange`; review and commit the result on the stack branches.
    `verify_a_case.py RUNDIR` checks the A case's coupler history against GDEX.
    `coupler_fields.py CPL_HI [CPL_HI_TEST]` lists what the mediator sends each model
    (and what a test case lacks against a reference).
    `check_ww3_forcing.py CPL_HI WW3_HI` compares WW3's history (`CUR AST WLV ICE IC1 IC5`
    in its field list) with what the mediator sent, to show which imports WW3 kept.
    These scripts import each other: run them without `python -I`.
  - `cdeps/`: submodule on `manishvenu/CDEPS` `mesaclip-dice`, the top of a GitHub
    stack of PRs in the fork, on `cdeps1.0.101`: #5 `stream-daterange` → `main`
    (`%daterange`), #1 `mesaclip-datm` → `stream-daterange`, #2 `mesaclip-docn` →
    `mesaclip-datm`, #3 `mesaclip-dice` → `mesaclip-docn`. All CESM changes live
    here. Change a component on its branch, then restack the branches above it
    (force-pushes need the user's OK). Don't run `gh stack sync`: it rebases onto
    the fork's `main`, 133 commits past `cdeps1.0.101`.
- `okeanos_meshes/`: WW3 meshes the user makes, dropped in `meshes/`, and the tools that analyse them.
  `analyze.sh meshes/NAME.msh` (or a dx file `NAME.nc`: target spacing on a lon-lat grid, report only, nodes
  estimated as one per √3/2·dx² of ocean) submits one Derecho develop job per mesh that runs `tools/report.py` (nodes, spacing,
  checks, projected cost, the "yellow plot" `mesh_overview.png`, a table of all meshes) and `tools/stage.sh` (WW3
  and CESM inputs). `tools/compare_ww3_hs.py A_HIST_DIR B_HIST_DIR POINTS_LIST [OUT.png]` compares `HS` of two WW3
  runs on any meshes. `shapefiles/` has `zones.yaml` (the refinement zones okeanos_mesh applies) and its
  shapefiles, from `tools/storm_shapefiles.py` and `tools/zone_shapefiles.py`. **Zones must not overlap** (2026-12-07):
  where two did, okeanos_mesh applied only one zone's limits, so `zone_shapefiles.py` cuts them apart. Claude only analyses the meshes dropped there; it never looks for, opens or
  asks about whatever made them. `okeanos_meshes/README.md` has the commands. Data is on
  `/glade/work/manishrv/ww3_mesh/okeanos_meshes/` (home is near its 100 GB quota).
- `archive/oceanmesh2d/`: the OceanMesh2D route (wu025r005, handed over by Alper Altuntas 2026-11-10),
  archived 2026-12-01 and not maintained; its shared tools moved to `okeanos_meshes/tools/`. Its `CLAUDE.md` and
  `README.md` record the method and results. Its large data is symlinked from `/glade/work/manishrv/ww3_mesh/`.
- `code/claude/core_hours.py DERECHO_CSV CASPER_CSV` sums MESAWAVE's core-hours per project code from `qhist`
  exports.
- `docs/source/`: Sphinx source, Markdown via MyST. `index.md` links the
  proposal and auto-lists `discussions/*` newest first.
- `docs/source/discussions/YYYY-MM-DD.md`: dated planning notes, one per discussion.
- `docs/source/wave_mesh.md`: the mesh (okeanos_mesh, Ali Abdolali's generator), its criteria, refinements and
  storm-track decisions. Keep it short and current; the mesh history is in `archive/oceanmesh2d/`.

## Docs

- Build: `pip install -r docs/requirements.txt`, then
  `sphinx-build -b html docs/source docs/build/html`.
- `.github/workflows/docs.yml` builds on every push and PR, and deploys to
  https://manishvenu.github.io/mesawave/ from `main` only.
- Theme: Shibuya with the `cyan` accent (`docs/source/conf.py`), sphinx-design
  cards on the index, small overrides in `docs/source/_static/custom.css`.
- `docs/build/` is git-ignored. Never commit build output.
- Non-Markdown files (e.g. PDFs) only reach the site if a page links them with
  `{download}` or they are in `html_extra_path` (the proposal, at `/proposal.pdf`).

## CDEPS stream files

- Format: `<file id="stream" version="2.0">` with one `<stream_info name="...">`
  per stream. Tags: `taxmode`, `tintalgo`, `readmode`, `mapalgo`, `dtlimit`,
  `year_first`, `year_last`, `year_align`, `vectors`, `meshfile`,
  `lev_dimname`, `datafiles/file`, `datavars/var`, `offset`.
- `<var>` is `name_in_file  name_in_model`.
- Leave anything unknown blank rather than guessing. CDEPS rejects blank or
  invalid `taxmode`, `mapalgo`, `tintalgo`, `readmode`, so fill these before a run.
- CDEPS does not convert units or rotate grid-relative vectors.
- `%daterange` (stack PR #5) in a `<file>` stands for the `<start>-<end>` of CESM
  time-series names; buildnml expands it to the files covering the stream years and
  checks gaps and overlaps. It is expanded after `user_nl_*_streams` changes, with their
  `year_first`/`year_last` and `datafiles`. Unless the stream cycles, buildnml stops if the
  run starts outside the stream years (mapped through `year_align`) and warns if it starts
  after `year_first`: the model reads the time axis of every file from `year_first` to the
  start (years 1920–2005 from 2000: 81 of 86 files per stream, 336 s to start). The model
  checks each file's times against its name only with `<COMP>_CHECK_DATES=TRUE` (DATM,
  DOCN, DICE, …; default off; only in cases created since 2026-10-30); the check opens
  no extra files.

## Reference CESM source (GLADE)

`~/work/installs/CESM_crocodash/components/`:
- `cdeps/streams/dshr_stream_mod.F90`: stream XML parser.
- `ww3/WW3/model/src/wav_import_export.F90`: WW3 imports `Sa_u10m`, `Sa_v10m`,
  `Sa_tbot`, `So_u`, `So_v`, `So_t`, `Si_ifrac`, `Si_thick`; also `So_bldepth`
  (CESM-coupled) and `Si_floediam` (when coupled to CICE).
- `cmeps/mediator/esmFldsExchange_cesm_mod.F90`: which component supplies each field.

## CrocoDash (regional tests)

CrocoDash builds regional MOM6 cases in CESM, optionally with active WW3 and
CICE. Use it to test MESACLIP forcings on a small regional domain before
global runs.

- Code: `~/documents/croc/regional_mom_workflows/CrocoDash`
  (`CROCODILE-CESM/CrocoDash`), part of the `croc` monorepo, whose `CLAUDE.md`
  has the minimal case-setup pattern. Don't switch that checkout's branch or
  edit it; use a worktree.
- Env: `dev_cd` (`/glade/work/manishrv/conda-envs/dev_cd`) with
  `ESMFMKFILE=/glade/work/manishrv/conda-envs/dev_cd/lib/esmf.mk`. Don't install
  into the shared workshop `CrocoDash` env.
- CESM: `~/work/installs/CESM_crocodash` (`CROCODILE-CESM/CESM`, branch
  `crocodash`). Cases go in `~/croc_cases/`, inputs in `~/scratch/croc_input/`.
- Every case needs `configure_forcings` then `process_forcings`.
  `override=True` wipes the inputdir, so recreate cases against a fresh one.
- Only MOM6 compsets are allowed (`case.py` asserts `"MOM6"` in the compset).
  WW3 reuses the regional ocean grid.
- Regional wave compsets, defined in
  `components/mom/cime_config/config_compsets.xml`:
  - `GWR_JRA`: DATM + CICE + MOM6 + WW3 (wave-ice-ocean).
  - `CWR_JRA`: DATM + DICE%SSMI + MOM6 + WW3 (wave-ocean, data ice).
  - Variants add MARBL BGC (`*1850MARBL*`), GLOFAS runoff (`*_GLOFAS`), or
    repeat-year JRA (`CWR_JRA_RYF`).
- DATM stream changes go in the case's `user_nl_datm_streams` as
  `streamname:field = value`. Only streams the compset already defines can be
  changed (`components/cdeps/cime_config/stream_cdeps.py`).

## MCP servers

`.mcp.json` connects the three croc MCP servers. They run from `dev_cd`, and
their code is in `~/documents/croc/dev/`.
- `crocodash`: create cases, configure and process forcings.
- `cesm-runner`: case setup/build/submit, xmlquery/xmlchange, logs, crocontainer.
- `ocean-debugger`: log triage, MOM_input inspection, CFL/timestep checks,
  expert domain knowledge.

Say so before slow calls (`create_case`, `process_forcings`, `case_build`),
and flag any that run past ~4 minutes.

## Status (2026-10-27)

- MESACLIP DATM/DOCN/DICE modes are done. `docs/source/adding_mesaclip_to_cdeps.md`
  has the PRs, the five scenario modes, `%daterange`, `DATM_MESACLIP_CASE` and the
  datamode code.
- PRs: the stack manishvenu/CDEPS#5, #1, #2, #3. The older combined draft
  CROCODILE-CESM/CDEPS#2 (fork branch `mesaclip`) is untouched; the org's `main`
  now tracks ESCOMP main, so merging there needs a rebase and a retest. The user
  moves org refs.
- Tests in the stack: #5 has `cime_config/test_stream_cdeps.py` (one plain-assert test
  of `%daterange`; `CIMEROOT=... python3 cime_config/test_stream_cdeps.py`). #3 adds two
  `aux_cdeps` tests to `testlist_dice.xml`, DATM/DOCN/DICE in MESACLIP modes forcing WW3
  on `T62_t232_wg37` with testmod `dice/mesaclip` (starts on the scenario's first year):
  `SMS_D_Ld3_P12` (HIST) and `ERS_Ld4_P12` (RCP45). Both passed on 2026-10-27 (31 and
  14 min, 56 GB). WW3 on `wt232` took 98% of the run time; one task ran out of memory.
- The CESM_crocodash install's `components/cdeps` is on `mesaclip-dice` (769a216, as pushed 2026-10-30);
  the earlier manual copies are in its `stash@{0}`. Its `ccs_config/modelgrid_aliases_nuopc.xml`
  has an uncommitted `mesaclip_ne120np4` alias (atm `ne120np4` only; a tester's, minus lnd).
- CrocoDash + MESACLIP: `~/croc_cases/mesaclip_crocodash_alaska` (DATM/DICE MESACLIP-HIST,
  regional MOM6, Casper, `replay.sh`). Needs an `ne120np4` alias without `not_compset="_MOM"`:
  visualCaseGen keeps a grid's `not_compset` only if every alias using it has it
  (`cime_interface.py` `_process_domain_constraints`), and all CESM `ne120` aliases are `_MOM`-excluded.
  CrocoDash's `StreamYears` rewrites every DATM stream's years/`datafiles`, which works only
  with the 2026-10-28 `%daterange` fix. CrocoDash picked 62 tasks; 162×66 MOM6 needs ≤ ~16.
  Ran 3 days (job 6431558, 16 tasks, 23 sim yr/day) with CrocoDash's own overrides.
- The A case needs ~136 GB, more than Derecho's develop queue gives (CIME asks 10 GB
  per task up to 12 tasks, then that share of a node's 235 GB, so ≤ 120 GB; 63 tasks
  max): run it on Casper or a full `main` node.
  `~/croc_cases/mesaclip_dice_a_hist_derecho` (main, 128 tasks, 2 days, stream
  years 2000–2000, ocean history `So_t:So_s:So_u:So_v`) verified the stack: run
  starts on Jan 1 of the stream year (`extend`), currents match `ANGLE`-rotated
  GDEX to 5e-8 (compare coupler `So_u/So_v` with 0.01 × rotated `U1_1/V1_1`).
  The Casper `mesaclip_dice_a_hist` is left at STOP_N=2, stream years 1999–2000.
- Verified test cases: `~/croc_cases/mesaclip_a_hist` (A case, `ne120_t12`, SICE),
  `~/croc_cases/mesaclip_ww3_alaska` (regional WW3 on a 162×66 Bering Sea grid,
  SICE), `mesaclip_dice_a_hist` and `mesaclip_dice_ww3_alaska` (16 tasks; WW3 gets
  9 of its 10 imports, all but `Si_floediam`). On 2026-10-22, rebuilt on the stack (1 day,
  job 6340575), WW3's history matched the coupler for winds, currents, ice fraction and
  `Sa_tbot − So_t` (≤ 1e-5); ice thickness stayed at WW3's 0.5 m default, floe diameter
  1000 m, water level 0. `user_nl_ww3` keeps the longer field list. Each has `replay.sh`; `user_nl_*`
  edits are in the case dirs. WW3 writes `ww3.hi` only when `HIST_OPTION` is set: the cap takes
  the driver's `history_option`, not `wav_in`'s, and the same setting writes the mediator's `cpl.hi`.
- Global unstructured WW3: `~/croc_cases/mesaclip_ww3_wu2r05` (Derecho, 1 node/128 tasks on
  `main`, 10 days from 2000-01-01, member 010) tests ESMCI/ccs_config_cesm#310 + ESCOMP/WW3_interface#23
  in the sandbox `/glade/work/manishrv/installs/CESM_wu2r05` (CESM 16dd396; `ww3` branch
  `wu2r05-pr23` = e64dc4d + the PR's commits, two conflicts resolved by hand; `cdeps` on
  `mesaclip-dice`). Grid `a%ne120np4_l%null_oi%wu2r05_r%null_g%null_w%wu2r05_z%null_m%wu2r05`, so
  DOCN/DICE sit on the WW3 mesh. Job 7911442 (2026-10-22): 186 s init, 58.7 s/day (WAV 41 s), 98 GB;
  `check_ww3_forcing.py` matches winds, currents, ice fraction. Job 7911888 reran it with `U10`
  winds (55.8 s/day). `UBOT`/`VBOT` and `U10` `ww3.hi` from both cases are in
  `~/scratch/mesawave_u10_compare/{ubot,u10,ubot_wu2r05,u10_wu2r05}/`.
- Reference for what each model receives: `~/croc_cases/gwr_jra_cplhist`
  (GWR_JRA clone of `so1deg_wav_wavfix`, cpayne's `crocodile2026` CESM), 1 day
  with `HIST_OPTION=ndays`; its `cpl.hi` is the input to `coupler_fields.py`.
- **wu025r005 in CESM (2026-11-16):** registered, uncommitted, in the `CESM_wu2r05` sandbox
  (`components/ww3/cime_config`, `ccs_config`); grid files follow the link
  `/glade/work/manishrv/ww3_mesh/grid_inp/wu025r005`, set by `archive/oceanmesh2d/tools/stage_grid.sh` (see `archive/oceanmesh2d/README.md`,
  "In CESM"). Smoke case `~/croc_cases/mesaclip_ww3_wu025r005` (MESACLIP HIST, DOCN/DICE on the wave mesh): with
  Alper's layout (WW3 sharing nodes 1–2 with DATM/DOCN/DICE/MED) job 8205735 ran out of memory (rank 129 SIGKILLed,
  2.8 TB on 16 nodes); rerun with `ROOTPE_WAV=256` (18 nodes) is job 8207499.
- **ERA5 comparison with Ali's mesh (2026-11-16):** Alper's `ERA5_UW` DATM mode (10 m winds only, from Ali's
  0.25° ERA5+OWI file, `redist` onto the `era5owi` atm grid) is ported, uncommitted, into the sandbox's
  `components/cdeps`; `era5owi` and `wu025r004` (Ali's mesh, files read in place from Alper's space) are in its
  `ccs_config` and WW3 `cime_config`. The forcing and Ali's mesh are not cleared for redistribution: keep them out of
  public repos and PRs. Alper's archived 24-day `wu025r004` runs (`W_ERA5UW.wu025r004.001` at 300 s, `.002` at
  600 s; 3-hourly `ww3.hi`, 2023-12-01 to 12-25) used an earlier wind file that is now deleted;
  `~/croc_cases/era5uw_ww3_wu025r004_check` (2 days, job 8215479, 2026-11-17) reproduces 001 (`HS` within 4 mm,
  RMS 1e-6 m), so his archive is the reference; it ran at 810 s/day on 2,048 WW3 tasks, his 001 at 405 on 5,376
  (not a slowdown: different task counts). His 002 at 2,048 tasks (600 s) is the proposal's 481.5 s/day. `~/croc_cases/era5uw_ww3_wu025r005` (v2, 24 days,
  his settings but 600 s to match 002, hourly point output at Ali's 638 points) ran as job 8229079 (2026-11-18, NCGD0039,
  approved; 5,489 core-hours; it replaced the held 300 s job 8215539, which would have run into its 4 h limit): 395 s/day
  (82k core-h/sim yr; 002 481.5, 100k; same layout, WW3 ranks 0–255 also run MED/DATM). **Alper's wind file differed:**
  the `cpl.hi` `atmImp_Sa_v10m` of 002 and ours are identical through 12-17 00Z; from 03Z 99.7% of cells differ (same
  value distribution, no flip or 180° shift, not another time of our file); ours correlates 0.95 with 00Z, his 0.07,
  so his `v10` is wrong from 12-17 03Z (`u10` identical throughout). Compare runs only to 12-17 00Z (001 vs 002 still
  stands: same winds). **v2 vs 002, 12-01 to 12-17** (0.5° cells): bias +3.5 cm, RMS 10 cm on a 2.10 m mean, 13.6% of
  area with |mean diff| > 5%; 529 points median RMS 4.4 cm (3.1%), correlation 0.9992; open ocean within a few cm;
  v2 higher in the Arctic (pole) and behind small islands and atolls (Caribbean, Micronesia, Tuamotus, Indonesia); v2
  refines only around islands ≥ 25 km² (`SZ_MIN_ISLAND_KM2`, `regions.py`); worst points Florida Bay and Keys. Over all
  24 days (forcing differs after 12-17): RMS 38 cm, with large dipoles along the Gulf Stream and Kuroshio.
  **300 vs 600 s** (`compare_ww3_hs.py` on 001 vs 002, 2026-11-18): after day 4, `HS` differs by 1–2 cm RMS on a
  2.1 m mean (600 s 0.2–0.5 cm higher); day 1 the 600 s run is 9 cm low (14 cm RMS) as it spins up more slowly; no
  0.5° cell's 24-day mean differs by 5%; at 532 points median RMS 2 cm (1.4%), correlation 0.9994, worst at
  sheltered inland stations (Puget Sound, Juan de Fuca, Chesapeake, 20–32%). Not a convergence test (no 150 s run).
- **I/O: set `PIO_TYPENAME=pnetcdf` (2026-11-17).** A case created with no matching `config_pes` entry starts at one
  task, and CIME then sets every component's `PIO_TYPENAME` to `netcdf` (`cime/CIME/case/case.py:1665`); setting
  `NTASKS` later does not undo it. Serial writes made the first smoke run spend 48 min on a 9.3 GB WW3 restart and
  the first `wu025r004` check run 11× slower than Alper's. All three global cases now use `pnetcdf`.
- **North Pole blow-up on wu025r005 (2026-11-17).** The 2-day MESACLIP smoke run (job 8207499, build `icos_s1`) passes
  `check_ww3_forcing.py`, but `HS` grows to 88 m at the node nearest the pole (89.90°N 107.5°E) and spreads to ~78°N.
  WW3 computes triangle geometry in raw lon-lat; `FIX_PERIODCITY` (`w3triamd.F90:3155`) names the pole-containing
  triangle but leaves it unwrapped. **Same forcing, job 8229079 (2026-11-19): v2 blows up too** (node nearest the pole:
  3 m day 1, 46 m day 5, 100 m day 24; Ali's ≤ 4.5 m), so it is the mesh. In the `ww3.hi` lon (−180..180), the pole
  triangle spans 245° in Ali's mesh and 224° in v2 (earlier notes said 196° for both; not reproduced). Both are ordinary
  on the sphere (edges 14–16 km and 22 km); v2 has a node 0.4 km from the pole (89.996°N), Ali's nearest is 5.2 km
  (89.953°N); not tested as the cause. The MESACLIP scaling runs hid it under 98–99% ice. **Fix chosen (2026-11-19,
  the user): a hole north of 88°N**, as CESM's tripole wave grid `wtx2_3v2` masks ("cells above 88N are masked",
  `ccs_config/component_grids_nuopc.xml`); WW3's tripole closure is incomplete (`w3gridmd.F90:3606`) and only for
  curvilinear grids. `archive/oceanmesh2d/tools/polar_hole.py` + `archive/oceanmesh2d/polar_hole.pbs` (job 8250277, NCGD0011) made `wu025r005_v2p`:
  304 nodes removed, edge one 60-node loop at 87.80–87.96°N, `ww3_grid` OK; staged in `grid_inp/wu025r005_v2p` with
  the ERA5 case's `ww3_grid` (`NOLINK=1 stage_grid.sh`); the `wu025r005` link still points at `wu025r005_v2`.
  Test (the user's OK 2026-11-19): `~/croc_cases/era5uw_ww3_wu025r005_v2p`, `--keepexe` clone of the ERA5 case (own
  RUNDIR) with `WW3_MODDEF`, `WW3_GRID_INP_DIR`, `WAV_DOMAIN_MESH` set to `grid_inp/wu025r005_v2p`, 5 days, no restart,
  1 h limit, job 8250349 (NCGD0039, 1,236 core-h): **the hole works.** Daily max `HS` within 0.9° of the mesh's
  northern edge, days 1–5: v2p 1.0/1.0/1.5/3.7/3.0 m, Ali's 0.3/0.9/0.8/4.3/4.5, v2 3.0/11/20/33/46; 85–88°N mean
  within 0.3 m of Ali's (v2p slightly lower). 393.6 s/day (v2 395). CESM's `wu025r005` link not yet moved to v2p.
- **Scaling runs (2026-11-17, NCGD0039, approved):** `~/croc_cases/wu025r005_scaling_w{16,24,32}` (jobs 8219321,
  8219324, 8219327), `--keepexe` clones of `mesaclip_ww3_wu025r005` (rebuilt 2026-11-17 for DICE `Si_floediam`) made by
  its `make_scaling_clones.sh`: v2, MESACLIP HIST, 600 s (`dtmax dtcfl dtcfli dtmin` in `user_nl_ww3`), WW3 on 16/24/32
  nodes after 2 for the data models, 2 days, no restart, daily `HS ICE` for the pole check. Results (all ran):
  305/228/187 s/day, 0.78/1.04/1.27 SYPD, 71k/77k/83k core-h/sim yr counting the 2 data-model nodes (WW3 alone
  62k/70k/75k); vs 16 nodes, 89% and 82% efficient; WW3 98% of run time, init ~135 s. HS ≤ 0.02 m north of 85°N, but
  the pole is 98–99% ice so IC4 damping may hide the pole triangle. HS is not bit-for-bit across task counts (≤ 1.7 cm
  after 2 days). Alper's own scaling runs
  are on `wu025r004` only (`/glade/derecho/scratch/altuntas/w.e30.W_ERA5UW.wu025r004.nb_*`, 600 s, 3 or 24 days,
  history off; analysis in `.../altuntas/nimbus_eval`): `nb_base` (same WW3 as ours) 90k core-h/sim yr at 2,048 tasks,
  136k at 5,376; his unmerged WW3 changes `nimbus`, `reorder`, `il` are bit-for-bit and cut it to 79k, 81k, 75k;
  `wgt2` (cost-weighted partition, answers differ ~1e-6) to 68k. CIME rejects an inline
  `!` comment after a value in `user_nl_cpl` ("expected literal value").
- **Team feedback on the mesh (2026-11-18).** Melissa Moulton asked for (1) uniform 7 km coasts and (2) talking to
  Ali about his tools: depth-dependent resolution and how smoothly spacing changes (his mesh looks smoother). She
  forwarded Ali's 2026-10-01 email: a new ~900k-element mesh (nodes or triangles unclear), and his order: scaling,
  then timestep, then validation. Done so far:
  - `wu025r005_c7` (`archive/oceanmesh2d/coast7.pbs`, job 8229112, 1 h): 7 km coasts, no 5 km US band, otherwise v2;
    1,282,819 nodes (v2 1,285,928), spacing on target, 4,911 open-ocean 5/7 nodes, `ww3_grid` accepts it. Saved in
    `/glade/work/manishrv/ww3_mesh/grid_inp/wu025r005_c7/` (not linked into CESM). Keeping the US band too: ~1.40M
    (estimate).
  - Smoothness (`archive/oceanmesh2d/tools/grading_compare.py`, |grad h| on 0.5° cells): v2 is flat (< 0.02) on 84% of the ocean,
    ramps up to 0.15 along coasts and the TC convex hulls (10% of the ocean above 0.05); Ali's changes over 40% of
    the ocean but gently (p99 0.05), finer over ridges and seamounts, coarser over abyssal plains. Estimated cost of
    gentler ramps: grade 0.10 +4% (+7% with 7 km coasts), 0.05 +15% (+27%).
  - 5/7 nodes (`defect_compare.py`, `quality_compare.py`, in our 25 km zone, 2026-11-19): Ali's mesh has more, 20,452
    of 883,939 (2.3%) against v2's 5,041 of 483,305 (1.0%), mostly single 5s and 7s rather than v2's 5/7 pairs; his
    open-ocean triangles are less regular (mean quality 0.989, v2 0.999). v2's show as dots because its open ocean
    is a flat 25 km; Ali's spacing varies (16–27 km) and hides them, but they show where his is flat too. Close-ups:
    scratchpad `ali_mesh/closeup.png` (not kept).
- **Point output (2026-11-16):** manishvenu/WW3#1 (`BIN2NC` in the CESM switch list, so points go to
  `out_pnt.ww3.nc`) and manishvenu/WW3_interface#1 (`date%point%*` entries; `buildnml` defaults the start to the run
  start and copies an absolute `type%point%file` to `RUNDIR`). PRs inside the forks, on ESCOMP `dev/unified`
  (`9248f20f`) and `main` (`ceb47d8`); worktrees `/glade/work/manishrv/installs/pr_ww3_*`. The sandbox has the same
  edits, uncommitted. Tested in `~/croc_cases/pointout_ww3_wu2r05` (job 8208928): Hs from the spectra matches the
  gridded `HS` (median ratio 1.01, correlation 0.98). Ali's 638-point list (NDBC buoys and more):
  `/glade/work/altuntas/ww3.input/ABDOLALI_grid/Global_setup/points.list`.
- Claude runs on Casper. Build, submit and `xmlquery` need Derecho:
  `ssh -o BatchMode=yes derecho '<command>'`. Keep jobs under 60 cores so they
  go through the develop queue fast.

## Open questions

1. **POP currents on U points.** The datamode rotates them to east/north, but
   they are read on the T-point mesh (about half a cell off).
3. **Wave-only regional tests through CrocoDash.** Done with plain CIME instead
   (`mesaclip_ww3_alaska`). No new WW3 rule is needed: DOCN satisfies the
   existing "WW3 needs an active or data ocean" rule. What still blocks CrocoDash
   (paths in CrocoDash's embedded `CrocoDash/visualCaseGen/`, which `dev_cd` uses):
   - `visualCaseGen/specs/relational_constraints.py`: "Custom grids can only be
     generated when MOM6 and/or CLM are selected" and "Custom OCN grids can
     only be generated for MOM6". These need relaxing for DOCN.
   - CrocoDash `case.py` also asserts `"MOM6"` in the compset.
   - Injection point: `visualCaseGen/initialize.py` passes
     `get_relational_constraints(cvars)`, a `{constraint: message}` dict, to
     `csp.initialize`. CrocoDash calls it from `Case.__init__` via
     `initialize_visualCaseGen(cesmroot)`.

## Decisions

- **Meshes come from the user; the OceanMesh2D route is archived** (2026-12-01). The user makes new meshes with a
  tool Claude must never look for or see, and drops them in `okeanos_meshes/meshes/`. Claude's job is analysis:
  node count, projected core-hours, the yellow plot, and test cases when asked. `mesh/` moved to
  `archive/oceanmesh2d/`; the MESACLIP code and the `cdeps` submodule moved to `mesaclip_cdeps/`.
- **Mesh start: latitude rows, build `v2`** (2026-11-17, the user: the icosahedral start is too complex to want).
  CESM's `wu025r005` link points at `grid_inp/wu025r005_v2` (1,285,928 nodes, staged with the IC4 namelist). The
  icosahedral start stays an opt-in layout in `archive/oceanmesh2d/mesawave_mesh/make_mesh.m` (`icos`); results in `archive/oceanmesh2d/README.md`. `v2` blows up at the pole too (see Status).
- **Ice physics: `IC4` method 10, as CESM3** (2026-11-17; the proposal: "sea-ice attenuation is as in CESM3 with
  parameterized floe diameter"). Grid namelists add `ICNUMERICS = T` (`&MISC`) and `&SIC4 IC4METHOD = 10 /`, as
  CESM's `wgx3v7` does (`archive/oceanmesh2d/tools/grid_inp_template/namelists.nml`; Ali's original kept as `.ali_orig`). Checked
  2026-11-20: CESM3's `ne30pg3_t232` puts WW3 on `wgx3v7` (`ccs_config/modelgrid_aliases_nuopc.xml:1068`), whose
  `grid_inp.wgx3v7.260527/ww3_grid.inp` sets method 10 and `ICNUMERICS = T`; CESM's other MOM6 wave grid `wtx2_3v2`
  sets method 8 (Meylan 2018 / Liu 2020, thickness only) without `ICNUMERICS`; CROCODILE regional grids get method 10
  and `ICNUMERICS = T` from mom6_forge (`topo.py:51`, commit c947a26); WW3's own default is method 1
  (`w3gridmd.F90:2931`). Ice is on only with CICE (CMEPS `buildnml:128-132`), so CROCODILE's DICE compsets have none
  unless `wav_coupling_to_cice` is set. Methods 8 and 10 are only in the manual's LaTeX source. Method 10
  takes thickness and floe diameter (`w3sic4md.F90`, `CASE (10)`; thickness clamped to 0.1–3.5 m, radius 2.5–100 m).
  Without CICE, `wav_coupling_to_cice = .true.` in `user_nl_cpl` turns WW3's ice inputs on (the cap's `inflags2`,
  `Si_floediam` advertise) and makes CMEPS route `Si_floediam`; no cap change needed (side effect: WW3 also exports
  `Sw_elevation_spectrum`, which nothing takes). DICE sends `Si_floediam` = 50 m where there is ice (CICE's value
  with FSD off), manishvenu/CDEPS#7 (draft, branch `mesaclip-floediam` on `mesaclip-dice`), until the proposal's
  logarithmic fit (no coefficients yet) is chosen. CESM3 itself has FSD on whenever WW3 runs (`tr_fsd`, 12 classes),
  so CICE sends 2 × area-weighted mean floe radius (5.4–1,701 m). Tests of CICE vs DICE on the Alaska grid
  (2026-11-17; `~/croc_cases/alaska_cice_ww3{,_nofsd}`, `alaska_ice_ic4{,_d5,_d200}`) are in the docs, Supply page,
  "Ice for WW3": floe diameter moves mean Hs in ice by a few cm, single cells up to 0.9 m; 40% of MESACLIP's
  Bering ice is under method 10's 0.1 m thickness floor. CESM3 dev output with FSD
  (`/glade/campaign/cesm/development/cross-wg/cesm3_development/b.e30_beta04.*_wgx3.121`) is `cesm`-group only. Alaska test (`~/croc_cases/alaska_ice_{control,ic4}`, 3 days):
  WW3 gets 50 m and DICE's thickness (its `ICEH` history floors at `ICEHMIN` = 0.2 m; its `ICEF` history stays at
  1000 m because `W3UIC5` is unused with `IC4`); Hs in ice 1.0–1.5 m → 0.1–0.5 m, ice-free points ~1%. Manual
  pointers: `docs/source/ww3_manuals.md`. The sandbox `cdeps` `mesawave-local` has the commit; the smoke case sets
  the flag.

- **WW3's winds: `UBOT`/`VBOT` × (10/`ZBOT`)^0.11** (2026-10-28, from Julio Bacmeister; was
  `U10` speed along `UBOT`/`VBOT` from 10-22, `UBOT`/`VBOT` before). A power law from the lowest
  CAM level (~64 m over ocean, `ZBOT`) to 10 m, about 0.82 at 60 m; no `U10` stream. For comparison,
  MESACLIP's `U10`/|`UBOT`| has an open-ocean median of 0.92 (0.84 above 20 m/s, 0.79 stable),
  and the `U10` winds cut Hs by 25% on wu2r05 (19% in Alaska) over 10 days. `BETAMAX`, if tuned,
  is tuned once on historical and held fixed. `Sa_u`/`Sa_v` stay `UBOT`/`VBOT`; `ZBOT` is `Sa_z`.
  Checked 2026-10-28 (Alaska, 1 day): DATM's `Sa_u10m` equals the formula to 4e-15; WW3's
  wind is 0.821 × the `UBOT` run's and 0.93–0.96 × the `U10` run's.
- **No runs span historical and future MESACLIP** (2026-10-16). Each run
  uses one MESACLIP scenario and member; combining them is out of scope.
- **MESACLIP enters CESM as CDEPS modes** (2026-10-16/19): `DATM%MESACLIP-<scenario>`,
  `DOCN%MESACLIP-<scenario>`, and `DICE%MESACLIP-<scenario>` with one case variable,
  `DATM_MESACLIP_CASE`, read by `mesaclip` datamodes copied from CPLHIST/SSMI, which
  also do unit conversions. DICE reads daily `aice_d` (%) from CICE history and divides
  by 100. `Si_floediam` is not provided (DICE%SSMI also doesn't provide it).
- **Stand-ins for fields MESACLIP lacks** (2026-10-16): 2 m `TREFHT`/`QREFHT` and
  `PS` (`h2`) for lowest-level T, q and p; potential temperature and density
  computed; direct shortwave = `FSDS` minus diffuse, split with JRA's fractions;
  topography from DATM's observed stream; WW3's 10 m winds as above.
- **6-hourly MESACLIP fields** (2026-10-16): `h2` is instantaneous (`UBOT`, `VBOT`,
  `ZBOT`, `PSL`, `PS`, `TREFHT`, `QREFHT`); `h4` holds 6 h means stamped at the
  window's end (`FSDS`, `FLDS`, `SOLSD`, `SOLLD`, `PRECT`, `PRECC`, `PRECSC`,
  `PRECSL`). With the stand-ins above that is enough for full DATM. Ocean
  fields are daily. HIST member 001 has no 6-hourly data, so it is ignored.
- **`So_t` and `Sa_tbot` are included** (2026-10-16): `SST` and `TREFHT` are in
  the streams.
- **`So_s` from MESACLIP `SSS`** (2026-10-21): daily POP `SSS`, × 1000 because the files hold kg/kg despite a g/kg label,
  in the DOCN streams; CICE and DICE (freezing point, `tfreeze_option = mushy`) import
  it. Without the stream, DOCN falls back to 34.7 psu as DOCN%SST does.

- **`Si_thick` = `hi_d` / `aice_d`** (2026-10-21): DICE computes it as CICE does
  (`vice/aice` where aice > puny, else 0). Before, WW3 got 0 everywhere.
- **`So_bldepth` = 0** (2026-10-21): WW3 wants a boundary-layer depth, not POP's
  mixed-layer depth `HMXL`; MESACLIP only has the daily maximum (`XBLT`). DOCN
  sends 0 (was 1e30). WW3 reads it into `HSL` but uses it only with `&LMPN`
  `LMPENABLED` and `HSLMODE = 1`. Both are off by default, but CESM's `wgx3v7`, `ww3a` and
  `wu2r05` grid inputs turn them on; then it changes only the Langmuir/Stokes fields WW3
  sends an ocean, not the waves. The NOAA mesh's inputs (Ali's `ww3_grid.nml` and `namelists.nml`,
  which wu025r005 reuses) don't set them (checked 2026-11-16).
- **What standalone WW3 uses** (2026-10-22, corrected 2026-10-29; this is CESM's default without CICE, before
  MESAWAVE turned ice on, see "Ice physics" above): only winds and currents
  change the waves; ice fraction does not. `Sa_tbot − So_t` feeds only `STAB3` (build has
  `STAB0`). Without CICE the cap sets `inflags2(:) = .false.` (`wav_comp_nuopc.F90:1714`),
  which turns off all ice source terms (`w3srcemd.F90:2122`, and ice scaling at 1444);
  the other `IC4` call needs `IC_NUMERICS` (`w3srcemd.F90:1363`), default false
  (`w3gridmd.F90:2784`); `FICEN` blocking is `IC0` only and ice transparency needs
  `TRFLAG ≥ 3`. WW3 still reads the ice into `ICE` (history) and returns it as
  `Sw_ifrac_avg` (demand page has the links). `So_h` isn't advertised. Offset tests (3 days, Alaska, 10-day stream offsets; cases
  `~/croc_cases/mesaclip_ww3_offset_*`, all on the control's build, power-law winds):
  shifting everything but wind (`UBOT VBOT ZBOT`), currents and `aice_d` left waves and all
  600 restart spectral bins bit-for-bit identical (only `AS` changed); shifting those six
  changed the waves; shifting only `aice_d` changed `ICE` by up to 0.99 at ~1,100 of 6,996
  sea points and left the waves bit-for-bit identical. Shifting `UBOT`, `VBOT`, `ZBOT`,
  `U1_1` or `V1_1` alone changed the waves (Hs up to 4.5, 4.5, 0.57, 0.57, 0.29 m) and only
  the matching `wavExp_` fields (`ZBOT` both winds; each current stream both currents, via
  the `ANGLE` rotation). Earlier 10-28 test (`U10` winds) in
  `~/scratch/mesawave_offset_test/`.
- **`%daterange` in CDEPS for time-series files** (2026-10-22): one stream entry
  per variable, expanded at buildnml to the member's files for the stream years
  (all RCPs to 2100), with gap/overlap checks, a run-start check (2026-10-30) and an
  opt-in file-time-vs-name check in `dshr_stream_mod.F90` (`<COMP>_CHECK_DATES`, off by
  default since 2026-10-30). Uses `DATM_YR_START`/`END` like `%y` streams do; set them to
  the run's years. Replaces explicit file lists and the per-case script.
  Mesh/weight sharing across streams and multi-file streams were considered and
  not wanted.
- **Currents rotated in the DOCN datamode, no preprocessing** (2026-10-22): `ANGLE`
  read from the current files at init, cos/sin regridded with the current
  stream's weights and renormalized, rotated as POP's coupler does. Verified on
  tx0.1 to 5e-8. Where the regridded cos/sin is shorter than 0.5 (stencil across
  POP's Arctic fold) the current is set to 0.
- **`taxmode = extend` for all MESACLIP streams** (2026-10-22, from review):
  averaged fields' edge records sit up to 12 h inside the year and scenario edges
  have no file beyond, so `limit` stopped runs on Jan 1 / Dec 31. Cost: a run past
  `DATM_YR_END` silently holds the last record.
- **Shortwave `coszen`** (2026-10-22): `FSDS`, `SOLSD`, `SOLLD` use `coszen` with
  offset −21600 (window start), like JRA; other h4 means stay `nearest`/−10800.
- **`Si_thick` from the final ice fraction** (2026-10-22): computed after DICE's
  SSMI code adjusts the fraction.

## Working rules

- Keep changes small and simple. Do only what's asked.
- Ask before committing or pushing. No `Co-Authored-By` lines in commits, and
  no @-mentions on GitHub.
- Run `module load gh` before using the `gh` CLI.
- Don't recursively scan GDEX/GLADE data collections. Look up specific paths.
- Never move, copy or delete anything in CESM inputdata.
- **Project codes (2026-11-17):** NCGD0039 is for expensive runs, and only with the user's explicit OK
  for each run. Everything else goes on NCGD0011. The global cases (`mesaclip_ww3_wu025r005`,
  `era5uw_ww3_wu025r004_check`, `era5uw_ww3_wu025r005`, `pointout_ww3_wu2r05`) have `PROJECT=NCGD0039`, so
  ask before submitting them. `code/claude/core_hours.py` sums what each code has used.
