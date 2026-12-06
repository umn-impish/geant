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

cd $CENTRAL_GEN_BASE
for script in runme-*; do
    sbatch run-single-central-payload.slurm $script
done
