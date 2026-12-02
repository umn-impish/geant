#!/bin/bash -l
#SBATCH --time=2:00:00
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=24G
#SBATCH --mail-type=FAIL
#SBATCH --mail-user=sette095@umn.edu
#SBATCH --tmp=30G

set -euo pipefail

set -a
source setup.env
set +a

# Ensure the .asdf file is output to the base directory
cd $IMPISH_OUT_BASE
source $PYTHON_VENV/bin/activate
python $ATM_SCRIPTS/build_atmosphere.py $ATMOSPHERIC_DENSITIES_META
