# Learning meshes by building one

The goal: a regional WW3 mesh that you build yourself, from coastline and bathymetry to triangles, and then see WW3 run
on it. You write the code and the math in the notebooks, and `meshlab.py` checks it. Claude does the WW3 and CESM
plumbing after the handoff (step 5).

Open a notebook in VS Code with NPL Python (`/glade/u/apps/opt/conda/envs/npl/bin/python`) as the kernel. In each:
**YOUR TURN** cells are yours to write, the `check_...` cell below tests them, **MATH** cells take your derivation
before you run anything, and **PREDICT** cells take your guess first. The checks test properties every correct answer
has; they don't hold the answers.

| # | Notebook | What you build |
|---|---|---|
| 1 | `01_triangles.ipynb` (ready) | Edges, boundary, neighbour counts, triangle quality; Euler's formula and the defect identity; count our global mesh's coastlines from one number |
| 2 | (next) | A size function and the spring relaxation (DistMesh) that OceanMesh2D runs, on a toy domain: where defects go when spacing changes, and how fast spacing may change |
| 3 | (later) | Your region: its coastline from GSHHS, a local map projection in km, distance to the coast, your size function, and your relaxation on the real coastline |
| 4 | (later) | Depth at every node from GEBCO with a minimum depth, the checks (spacing against target, quality, defects), and the handoff file, WW3's `.msh` |
| 5 | Claude | `ww3_grid` (which nodes are sea, coast or open boundary), the coupler's mesh file, the CESM case, a few days with ERA5 winds (December 2023), and a comparison with our global runs at the buoys in your region. The results come back to you |

Notebooks 2–4 are written when you get there. `SMOKE_MESH` (79,546 nodes, the pipeline's coarse global test mesh) is
kept in `/glade/work/manishrv/ww3_mesh/learn/`.
