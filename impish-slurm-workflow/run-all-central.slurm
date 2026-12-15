#!/bin/bash -l
#SBATCH --time=1:00:00
#SBATCH --ntasks=1
#SBATCH --mem=4G
#SBATCH --mail-type=FAIL
#SBATCH --mail-user=sette095@umn.edu

set -euo pipefail
set -a
source setup.env
set +a

mkdir -p $CENTRAL_GEN_OUTPUTS

for script in $CENTRAL_GEN_BASE/runme-*; do
    echo "script name is $script"
    sbatch run-single-central-payload.slurm "$script"
done
