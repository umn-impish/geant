#!/bin/bash -l
#SBATCH --time=2:00:00
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=2G
#SBATCH --mail-type=FAIL
#SBATCH --mail-user=sette095@umn.edu

set -euo pipefail
set -a
source setup.env
set +a

outdir="$RESPONSE_OUT_DIR"
mkdir -p "$outdir"

cgen_dir="$CENTRAL_GEN_OUTPUTS"
hg_dir="$IMPISH_MOMENTUM_HG_OUT"
ninc_payload=$PAYLOAD_NUM_PRIMARIES
ninc_atm=$ATM_NUM_PRIMARIES

# Need to use `seq` or something like that to account for non-integer DE;
# kind of an edge case, but whatever
left_edges=$(seq $LOWER_LEFT_ENERGY_BIN $DE $((UPPER_RIGHT_ENERGY_BIN - DE)))
right_edges=$(seq $((LOWER_LEFT_ENERGY_BIN + DE)) $DE $UPPER_RIGHT_ENERGY_BIN)

# Convert the string lists into bash arrays
read -r -a left_edges <<< "$left_edges"
read -r -a right_edges <<< "$right_edges"

for ((i=0; i<${#left_edges[@]}; i++)); do
    left_edge="${left_edges[i]}"
    right_edge="${right_edges[i]}"
    printf -v fn_stem "%.1f-%.1f" "$left_edge" "$right_edge"
    hg_fn="$hg_dir/$fn_stem.asdf"
    cgen_out_fn="$cgen_dir/completed-$fn_stem.tar.gz"
    out_col_fn="$outdir/$fn_stem-resp.asdf"
    sbatch generate-single-response-col.slurm $hg_fn $cgen_out_fn $ninc_atm $ninc_payload $out_col_fn
done
