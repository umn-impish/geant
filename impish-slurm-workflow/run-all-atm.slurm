#!/bin/bash -l
#SBATCH --time=00:10:00
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=4G
#SBATCH --mail-type=FAIL
#SBATCH --mail-user=sette095@umn.edu

set -a
source setup.env
set +a

edges=$(seq $LOWER_LEFT_ENERGY_BIN $DE $(echo "$UPPER_RIGHT_ENERGY_BIN - $DE" | bc))
for lowedge in $edges; do
    sbatch run-atm-local-scratch.slurm $lowedge
done
