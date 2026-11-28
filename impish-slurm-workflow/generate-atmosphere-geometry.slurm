#!/bin/bash -l

set -euo pipefail

source setup.env

# Ensure the .asdf file is output to the base directory
cd $IMPISH_OUT_BASE

sbatch -t 02:00:00 --ntasks=1 --cpus-per-task=1 --mem=24G --wrap \
    "source $PYTHON_VENV/bin/activate && python $ATM_SCRIPTS/build_atmosphere.py $ATMOSPHERIC_DENSITIES_META"
