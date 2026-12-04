#!/bin/bash -l
#SBATCH --time=2:00:00
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=24G
#SBATCH --mail-type=FAIL
#SBATCH --mail-user=sette095@umn.edu
#SBATCH --tmp=30G

set -a
source setup.env
set +a

source $PYTHON_VENV/bin/activate
python "$ANALYTICAL_DIREC/projects/impish-piggyback/mass_fractions.py" \
    -t $OBS_TIME \
    -l $IMPISH_LATITUDE \
    -ll $IMPISH_LONGITUDE \
    -s $DELTA_ALTITUDE \
    -a $STARTING_ALTITUDE \
    -A $ENDING_ALTITUDE \
    -f "$ATM_DENSITIES_META"
