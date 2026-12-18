#!/bin/bash -l
#SBATCH --time=24:00:00
#SBATCH --ntasks=1
#SBATCH --nodes=1
#SBATCH --tmp=30G
#SBATCH --cpus-per-task=4
#SBATCH --mem=8G
#SBATCH --mail-type=FAIL
#SBATCH --mail-user=sette095@umn.edu

set -euo pipefail

lefte=$1

set -a
source setup.env
set +a

# Make output directory if not exist
outdir="$IMPISH_MOMENTUM_HG_OUT"
mkdir -p $outdir

export TMPDIR="/scratch.local/"
workdir=$(mktemp -d)
cd $workdir
target_file=$(ls -1 $ATM_OUTPUTS/g4-run-$lefte.* | head -n1)
#                                             This "." is important so we get the right bin file. lol
echo $target_file
tar -xzvf $target_file

source $PYTHON_VENV/bin/activate
python $ATM_SCRIPTS/histogram_single_run.py \
    --input-direc atm-resp-$lefte*/ \
    --e-min $lefte \
    --e-max $((lefte + DE)) \
    --num-momentum-bins $NUM_MOMENTUM_BINS \
    -o .
       # Output to current scratch directory

cp *.asdf $outdir

# If there are multiple files in the scratch dir (?),
# we copied them
all=$(ls *.asdf | tr "\n" " ")
echo "copied $all to $outdir"
