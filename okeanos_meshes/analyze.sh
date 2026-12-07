#!/bin/bash
# usage: okeanos_meshes/analyze.sh meshes/NAME.msh [meshes/OTHER.nc ...]
#
# Submits one Derecho develop job per mesh (NCGD0011; about 10-15 min for a full-size mesh). Each job
#   1. reports on the mesh (tools/report.py): reports/NAME/report.txt, mesh_overview.png (the yellow plot), and
#      the table comparing every mesh in reports/;
#   2. stages it for CESM (tools/stage.sh): grid_inp/NAME/ with mod_def.ww3 from BASECASE's ww3_grid and the
#      coupler's mesh, and prints the xmlchange that points a case at them.
# The job's log is reports/NAME/analyze.log. BASECASE defaults to the ERA5 case; set it to stage for another:
#   BASECASE=~/croc_cases/mesaclip_ww3_wu025r005 okeanos_meshes/analyze.sh meshes/NAME.msh
# A dx file (meshes/NAME.nc, target spacing on a lon-lat grid) gets step 1 only: estimated nodes, cost, a dx map.
# Works from Casper or Derecho.
if [ -z "$PBS_JOBID" ]; then
  here=$(cd "$(dirname "$0")" && pwd)
  base=${BASECASE:-$HOME/croc_cases/era5uw_ww3_wu025r005}
  [ $# -gt 0 ] || { sed -n 2,12p "$0"; exit 1; }
  for m in "$@"; do
    mesh=$(readlink -f "$m"); name=$(basename "${mesh%.*}")
    [ -f "$mesh" ] || { echo "no such mesh: $m"; continue; }
    mkdir -p "$here/reports/$name"
    job=$(qsub -q develop@desched1 -A NCGD0011 -N "mesh_${name:0:10}" -l select=1:ncpus=2:mem=60GB \
      -l walltime=01:00:00 -j oe -o "$here/reports/$name/analyze.log" \
      -v MESH="$mesh",BASE="$base",HERE="$here" "$here/analyze.sh")
    echo "$name: job $job, log reports/$name/analyze.log"
  done
  exit
fi

# In the job ($0 is PBS's copy of this script, so the folder comes in as HERE)
set -eo pipefail
/glade/u/apps/opt/conda/envs/npl/bin/python -I "$HERE/tools/report.py" "$MESH"
[[ $MESH == *.nc ]] || "$HERE/tools/stage.sh" "$MESH" "$BASE"
