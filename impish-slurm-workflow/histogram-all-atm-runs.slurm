#!/bin/bash -l
#SBATCH --time=24:00:00
#SBATCH --ntasks=1
#SBATCH --nodes=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=1G
#SBATCH --mail-type=FAIL
#SBATCH --mail-user=sette095@umn.edu

set -a
source setup.env
set +a

edges=$(seq $LOWER_LEFT_ENERGY_BIN $DE $((UPPER_RIGHT_ENERGY_BIN - DE)))
for e in $edges; do
    sbatch histogram-single-atm-run.slurm $e
done
