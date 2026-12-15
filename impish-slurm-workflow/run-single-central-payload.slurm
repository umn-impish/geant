#!/bin/bash -l
#SBATCH --time=2:00:00
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=24
#SBATCH --mem=8G
#SBATCH --mail-type=FAIL
#SBATCH --mail-user=sette095@umn.edu

set -euo pipefail

set -a
source setup.env
set +a

mkdir -p $CENTRAL_GEN_OUTPUTS

# Of the form runme-XX-YY
script="$1"
IFS="-" read -ra energies <<< $(basename "$script")
ea="${energies[1]}"
eb="${energies[2]}"

export TMPDIR="/scratch.local/"
workdir=$(mktemp -d)
cd $workdir
mkdir -p data-out

cores=24
GEANT4_NUM_CORES=$cores "$script"

cd data-out
direc=$ea-$eb-*
outf="completed-$ea-$eb.tar.gz"
tar -czvf $outf $direc
rm -rf $direc
rsync -av $outf $CENTRAL_GEN_OUTPUTS
