# MESACLIP experiments

[MESACLIP](https://project.cgd.ucar.edu/projects/MESACLIP/) is an NSF NCAR ensemble of
high-resolution CESM1.3 runs (0.25° atmosphere, 0.1° ocean and sea ice). MESAWAVE forces
WAVEWATCH III from it. This page covers what data exists and which parts MESAWAVE uses.

## Model grids

Confirmed from the NetCDF global attributes in the GDEX time-series files:

| Component | Grid name | Resolution |
|-----------|-----------|-----------|
| Atmosphere (CAM5-SE) | `ne120` (ne=120 spectral elements) | ~0.25° |
| Ocean (POP2) | `tx0.1v2` (tripole, 0.1° nominal) | ~0.1° |
| Sea ice (CICE) | `tx0.1v2` | ~0.1° |

## Available datasets

All datasets are on GDEX. On GLADE each is a directory with one subdirectory per member (case)
(the older `collections/rda` path is a link to the same place).

| Scenario | GDEX ID | Members | Period | GLADE path |
|----------|---------|---------|--------|------------|
| PI control (perpetual 1850) | d651029 | 1 (500 yr) | — | `/glade/campaign/collections/gdex/data/d651029/` |
| Historical | d651007 | 10 (001–010) | 1920–2005 | `/glade/campaign/collections/gdex/data/d651007/` |
| RCP 6.0 | d651008 | 10 | 2006–2100 | `/glade/campaign/collections/gdex/data/d651008/` |
| RCP 8.5 | d651009 | 10 | 2006–2100 | `/glade/campaign/collections/gdex/data/d651009/` |
| RCP 4.5 + RCP 2.6 | d651043 | 1 each | 2006–2100 | `/glade/campaign/collections/gdex/data/d651043/` |

## MESAWAVE run matrix

Each MESAWAVE production run uses one scenario and one member. Future runs are three
non-contiguous time slices.

| MESAWAVE experiment | MESACLIP dataset | Members | Period(s) |
|---------------------|-----------------|---------|-----------|
| Historical | d651007 | 005, 009, 010 | 1950–2005 |
| RCP 2.6 | d651043 | 3 (planned) | 2006–2020, 2040–2060, 2080–2100 |
| RCP 4.5 | d651043 | 3 (planned) | 2006–2020, 2040–2060, 2080–2100 |
| RCP 6.0 | d651008 | 005, 009, 010 | 2006–2020, 2040–2060, 2080–2100 |
| RCP 8.5 | d651009 | 005, 009, 010 | 2006–2020, 2040–2060, 2080–2100 |

- RCP 2.6 and 4.5 have one member (003) today; three are planned. Check the dataset before
  running.
- The CDEPS modes read each member's own files to 2100
  ([Adding MESACLIP to CDEPS](adding_mesaclip_to_cdeps.md#finding-the-files)).
- RCP 8.5 member 005 is missing its 2096 `UBOT` file.

### Member directories used by MESAWAVE

```
/glade/campaign/collections/gdex/data/
  d651007/b.e13.BHISTC5.ne120_t12.cesm-ihesp-hires1.0.44-1920-2005.005/
  d651007/b.e13.BHISTC5.ne120_t12.cesm-ihesp-hires1.0.46-1920-2005.009/
  d651007/b.e13.BHISTC5.ne120_t12.cesm-ihesp-hires1.0.46-1920-2005.010/
  d651043/b.e13.BRCP26C5.ne120_t12.cesm-ihesp-hires1.0.42.003/
  d651043/b.e13.BRCP45C5.ne120_t12.cesm-ihesp-hires1.0.42.003/
  d651008/b.e13.BRCP60C5.ne120_t12.cesm-ihesp-hires1.0.44-2006-2100.005/
  d651008/b.e13.BRCP60C5.ne120_t12.cesm-ihesp-hires1.0.46-2006-2100.009/
  d651008/b.e13.BRCP60C5.ne120_t12.cesm-ihesp-hires1.0.46-2006-2100.010/
  d651009/b.e13.BRCP85C5.ne120_t12.cesm-ihesp-hires1.0.44-2006-2100.005/
  d651009/b.e13.BRCP85C5.ne120_t12.cesm-ihesp-hires1.0.46-2006-2100.009/
  d651009/b.e13.BRCP85C5.ne120_t12.cesm-ihesp-hires1.0.46-2006-2100.010/
```

## WW3 settings to change before the production runs

These differ between the September 2000 test cases (`~/croc_cases/mesaclip_ww3_v010_sep2000`) and
what the runs need. WW3 code links are to CROCODILE-CESM/WW3 at the commit pinned for these docs.
The grid template is `/glade/work/manishrv/ww3_mesh/tools/grid_inp_template/`; a change there
reaches a case only after the mesh is restaged (`okeanos_meshes/analyze.sh`), which rebuilds
`mod_def.ww3`.

1. **Calendar.**
   - Now: CESM runs `CALENDAR = NO_LEAP`. `mod_def.ww3` has WW3's default calendar,
     `CALTYPE = 'standard'` ([w3gridmd.F90:2785](ww3src:src/w3gridmd.F90#L2785)), which has leap
     years ([w3timemd.F90:541](ww3src:src/w3timemd.F90#L541)).
   - Why it matters: the cap sets the start and end of each WW3 call from the driver's dates
     ([1222](ww3src:src/wav_comp_nuopc.F90#L1222), [1246](ww3src:src/wav_comp_nuopc.F90#L1246)).
     So in a leap year the one-hour coupling step from 28 Feb 23Z to 1 Mar 00Z is 25 hours to WW3,
     with the same wind field at both ends ([549–550](ww3:L549-L550)).
   - Change: add `CALTYPE = '365_day'` to `&MISC` in the template's `namelists.nml`. CESM's own
     `wgx3v7` sets it (`inputdata/wav/ww3/grid_inp.wgx3v7.260527/ww3_grid.inp`, line 35).
2. **Duplicate and unused namelist groups** in the template's `namelists.nml`:
   - `&SIN4` is on lines 2 and 57. WW3 reads the first group of a name and returns
     ([w3gridmd.F90:7316–7514](ww3src:src/w3gridmd.F90#L7316-L7514)). Both set `BETAMAX = 1.33`.
     Delete line 57, so `BETAMAX` is set in one place before any tuning.
   - `&SLN1` (line 1) and `&REF1` (line 56) are the settings of the `LN1` and `REF1` switches. The
     build has `SEED` and `REF0` instead ([CMakeLists.txt:45](ww3src:src/CMakeLists.txt#L45)).
     Delete both.
3. **Timesteps.** The template's `ww3_grid.nml` has 300 s (lines 30–33). The cases set 600 s in
   `user_nl_ww3` (`dtmax`, `dtcfl`, `dtcfli`, `dtmin`; `wav_in` has `dtmax = 600.`). Put 600 s in
   the template, or keep those four lines in every case.
4. **The coupler's wave aux file.**
   - Now: `histaux_wav2med_file1_enabled` is `.true.` by default for CESM with WW3
     ([CMEPS `namelist_definition_drv.xml`:2109–2117](https://github.com/ESCOMP/CMEPS/blob/cmeps1.1.62/cime_config/namelist_definition_drv.xml#L2109-L2117)).
     WW3 reads it ([wav_comp_nuopc.F90:451–457](ww3src:src/wav_comp_nuopc.F90#L451-L457)), and with
     it set, partitions the spectra at the end of every call
     ([w3wavemd.F90:2452–2456](ww3src:src/w3wavemd.F90#L2452-L2456)). The mediator writes a daily
     `cpl.hx.ww3`: 582 MB per day in the test.
   - Change: `histaux_wav2med_file1_enabled = .false.` in `user_nl_cpl`.
5. **Gridded output.**
   - The proposal asks for 22 variables every 3 hours: 7 integrated parameters (significant wave
     height, peak frequency, mean direction, directional spread, and mean, zero-crossing and energy
     periods) and 5 variables for each of the 3 leading wave systems.
   - The test cases write 21 fields every 6 hours (`type_percent_field_percent_list` in
     `user_nl_ww3`), including the full frequency spectrum `EF`.
   - Change: set the field list to the proposal's variables and `history_n = 3`.
   - The mediator's `cpl.hi` follows the same `history_option` and `history_n`: WW3 reads them at
     [wav_comp_nuopc.F90:1459–1473](ww3src:src/wav_comp_nuopc.F90#L1459-L1473), the mediator at
     [`med_phases_history_mod.F90`:205–208](https://github.com/ESCOMP/CMEPS/blob/cmeps1.1.62/mediator/med_phases_history_mod.F90#L205-L208).
     So 3-hourly WW3 output also writes a `cpl.hi` every 3 hours (2.18 GB each in the test).
     Turning `cpl.hi` off on its own needs a code change.
6. **Station spectra.**
   - The proposal asks for full spectra every 3 hours at about 5,000 virtual stations.
   - The test cases have point output off (`date%point%stride = "0"` in `wav_in`), and the list is
     Ali Abdolali's 638 points.
   - Change: a 5,000-station list and `date%point%stride = "10800"`. Point output in CESM needs
     manishvenu/WW3#1 and manishvenu/WW3_interface#1.
7. **Spectral bins: no change.** The model runs 50 frequencies × 36 directions from 0.035 Hz
   (`ww3_grid.nml`, lines 9–12). The proposal keeps that and regrids the stored station spectra to
   36 frequencies × 24 directions.

## Case names

```
b.e13.BHISTC5.ne120_t12.cesm-ihesp-hires1.0.46-1920-2005.010
│  │   │       │         │                   │         │
│  │   │       │         │                   period    member
│  │   │       │         model version
│  │   │       grid
│  │   compset (B = fully coupled, HIST = historical, C5 = CAM5)
│  CESM version
fully coupled
```

The model version varies by scenario and member (`hires1.0.30`, `1.0.31`, `1.0.42`, `1.0.44`,
`1.0.46`). RCP 2.6 and 4.5 names have no period, e.g.
`b.e13.BRCP26C5.ne120_t12.cesm-ihesp-hires1.0.42.003`. Use the directory name on GDEX.

## Files and history streams

Each case has one NetCDF file per variable per time chunk:

```
{case}.{tag}.{VARNAME}.{YYYYMM}-{YYYYMM}.nc
```

under

```
{GDEX}/{ID}/{case}/
  atm/proc/tseries/hour_6/   ← cam.h2 and cam.h4
  ocn/proc/tseries/day_1/    ← pop.h.nday1
  ice/proc/tseries/day_1/    ← cice.h1
```

MESAWAVE reads four history streams:

| Stream tag | Frequency | Type | CDEPS data model |
|------------|-----------|------|------------------|
| `cam.h2` | 6-hourly | Snapshot | DATM |
| `cam.h4` | 6-hourly | Mean, stamped at the window's end | DATM |
| `pop.h.nday1` | Daily | Mean, stamped at the window's end | DOCN |
| `cice.h1` | Daily | Mean, stamped at the window's end | DICE |

## Variable glossary

Full variable list with units from the actual NetCDF files:

```bash
conda run -n dev_cd python -I mesaclip_cdeps/describe_mesaclip_variables.py
# or for a specific member:
conda run -n dev_cd python -I mesaclip_cdeps/describe_mesaclip_variables.py \
    --case b.e13.BHISTC5.ne120_t12.cesm-ihesp-hires1.0.46-1920-2005.005
```

### cam.h2 — 6-hourly instantaneous

| Variable | Units | Description |
|----------|-------|-------------|
| `UBOT` | m/s | Lowest model level zonal wind |
| `VBOT` | m/s | Lowest model level meridional wind |
| `ZBOT` | m | Lowest model level height |
| `U10` | m/s | 10 m wind speed (scalar magnitude only) |
| `PS` | Pa | Surface pressure |
| `PSL` | Pa | Sea level pressure |
| `TREFHT` | K | 2 m (reference height) temperature |
| `QREFHT` | kg/kg | 2 m specific humidity |
| `TS` | K | Surface radiative temperature |
| `PRECT` | m/s | Total precipitation rate |
| `FLUT` | W/m² | Upwelling LW at top of model |
| `IVT` | kg/m/s | Vertically integrated vapour transport |
| `uIVT`, `vIVT` | kg/m/s | IVT components |
| `TMQ` | kg/m² | Precipitable water |
| `T200`, `T500` | K | Temperature at 200/500 hPa |
| `U250`–`U925` | m/s | Zonal wind at pressure levels |
| `V250`–`V925` | m/s | Meridional wind at pressure levels |
| `Z250`, `Z500` | m | Geopotential height at 250/500 hPa |

### cam.h4 — 6-hourly time means

| Variable | Units | Description |
|----------|-------|-------------|
| `FLDS` | W/m² | Downwelling LW at surface |
| `FSDS` | W/m² | Downwelling SW at surface (total) |
| `SOLSD` | W/m² | Diffuse visible SW |
| `SOLLD` | W/m² | Diffuse near-IR SW |
| `FLDSC`, `FSDSC` | W/m² | Clear-sky LW/SW |
| `FLNS`, `FSNS` | W/m² | Net LW/SW at surface |
| `LHFLX`, `SHFLX` | W/m² | Latent/sensible heat flux |
| `PRECT` | m/s | Total precipitation |
| `PRECC` | m/s | Convective precipitation |
| `PRECSC` | m/s | Convective snow rate |
| `PRECSL` | m/s | Large-scale snow rate |
| `QFLX` | kg/m²/s | Surface water flux |
| `CLDTOT` | fraction | Total cloud fraction |
| `TREFHTMN`, `TREFHTMX` | K | Min/max 2 m temperature over period |

### pop.h.nday1 — daily ocean

| Variable | Units | Description |
|----------|-------|-------------|
| `SST` | °C | Surface potential temperature |
| `SSS` | kg/kg (labelled g/kg) | Surface salinity |
| `U1_1`, `V1_1` | cm/s | Surface (level 1) velocity |
| `U2_2`, `V2_2` | cm/s | Level 2 velocity |
| `SSH_2` | cm | Sea surface height |
| `HMXL`, `XMXL` | cm | Mixed-layer / max mixed-layer depth |
| `TAUX`, `TAUY` | dyne/cm² | Wind stress (grid-relative, tripole) |
| `SHF`, `SHF_QSW` | W/m² | Total / solar surface heat flux |
| `EVAP_F`, `PREC_F`, `SNOW_F`, `MELT_F`, `ROFF_F` | kg/m²/s | Freshwater flux components (coupler diagnostics) |
| `SALT_F` | kg/m²/s | Salt flux (coupler diagnostic) |
| `LWDN_F`, `LWUP_F`, `SENH_F`, `MELTH_F` | W/m² | Heat flux components (coupler diagnostics) |

**Note:** Fields ending in `_F` are fluxes that the coupler sent *to* POP in the
original coupled run. They are coupler diagnostics, not useful as DATM/DOCN inputs.

### cice.h1 — daily ice

| Variable | Units | Description |
|----------|-------|-------------|
| `aice_d` | % | Ice concentration |
| `hi_d` | m | Grid-cell mean ice thickness |
| `hs_d` | m | Grid-cell mean snow thickness |
| `Tsfc_d` | °C | Snow/ice surface temperature |
| `uvel_d`, `vvel_d` | cm/s | Ice velocity |
| `fswabs_d` | W/m² | Absorbed SW (ice + ocean) |
| `fswdn_d` | W/m² | Downward SW |
| `fswthru_d` | W/m² | SW transmitted through ice to ocean |
| `ice_present_d` | 1 | Fraction of period any ice was present |
