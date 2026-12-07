#!/bin/bash -l
# usage (in a Derecho job): stage.sh MESH.msh [CASEROOT]
# Makes WW3's inputs for a mesh in /glade/work/manishrv/ww3_mesh/okeanos_meshes/grid_inp/NAME/ (NAME = file name
# without .msh): mesh.msh (a copy), ww3_grid.nml and namelists.nml (from grid_inp_template), mod_def.ww3 and
# NAME_ESMFmesh.nc (the coupler's mesh, one element per WW3 node). mod_def.ww3 comes from CASEROOT's own ww3_grid
# when given (it must match the case's WW3 build), else from the template's. It never touches CESM's wu025r005
# link; it prints the xmlchange that points a case at the new files. Submit from Casper, in okeanos_meshes/:
#   qsub -q develop@desched1 -A NCGD0011 -l select=1:ncpus=2:mem=60GB -l walltime=00:45:00 -j oe \
#     -- $PWD/tools/stage.sh $PWD/meshes/NAME.msh [CASEROOT]
set -eo pipefail
mesh=$(readlink -f "$1"); caseroot=$2
name=$(basename "$mesh" .msh)
here=$(cd "$(dirname "$0")" && pwd)
G=/glade/work/manishrv/ww3_mesh/okeanos_meshes/grid_inp/$name
mkdir -p "$G" && cd "$G"
cp "$mesh" mesh.msh
cp "$here/grid_inp_template/ww3_grid.nml" "$here/grid_inp_template/namelists.nml" .

if [ -n "$caseroot" ]; then
  exe=$(cd "$caseroot" && ./xmlquery --value EXEROOT)/wav/obj/ww3_grid; env=$caseroot/.env_mach_specific.sh
else
  exe=$here/grid_inp_template/ww3_grid; env=$here/derecho_ww3_env.sh
fi
rm -f mod_def.ww3
(source "$env" >/dev/null 2>&1 && "$exe" > ww3_grid.log 2>&1) || { tail -20 ww3_grid.log; exit 1; }
[ -s mod_def.ww3 ] || { echo "no mod_def.ww3"; tail -20 ww3_grid.log; exit 1; }
echo "mod_def.ww3 from $exe"

/glade/u/apps/opt/conda/envs/npl/bin/python -I "$here/ww3_msh_to_esmf.py" mesh.msh "${name}_ESMFmesh.nc"
M=$G/${name}_ESMFmesh.nc
echo "Point a case at it:"
echo "  ./xmlchange WW3_MODDEF=$G/mod_def.ww3,WW3_GRID_INP_DIR=$G,WAV_DOMAIN_MESH=$M"
echo "MESACLIP cases also put DOCN and DICE on the wave mesh:"
echo "  ./xmlchange OCN_DOMAIN_MESH=$M,ICE_DOMAIN_MESH=$M,MASK_MESH=$M"
