#!/bin/bash -l
#SBATCH --time=1:00:00
#SBATCH --ntasks=1
#SBATCH --mem=128G
#SBATCH --mail-type=FAIL
#SBATCH --mail-user=sette095@umn.edu

set -euo pipefail

set -a
source setup.env
set +a

source $PYTHON_VENV/bin/activate
outdir="$CENTRAL_GEN_BASE"
mkdir -p $outdir

# Assumes data-out is in current directory:
# can be in local scratch
config="data-dir string data-out
save-prefix string centraldingus
generator-type string gps
central-generator-config string dingus
save-each-cryst-hit-momentum bool 0
save-all-scintillator-positions bool 0
save-track-identifiers bool 0

save-each-cryst-hit-energy bool 0
save-sipm-positions bool 0
save-sipm-energies bool 0
enable-scintillation bool 0

lyso-attenuation-length double 50.0
specular-sigma-alpha-deg double 2.0

world-x double 1000
world-y double 1000
world-z double 1000
"

cfg_file="$outdir/sim.cfg.file"
echo "$config" > "$cfg_file"

python "$ATM_SCRIPTS/generate_many_central_gen.py" \
    --output-directory "$outdir" \
    --momentum-hg-direc "$IMPISH_MOMENTUM_HG_OUT" \
    --config-fn $cfg_file \
    --geant-executable $IMPISH_G4_EXECUTABLE \
    --geometry-directory "$PAYLOAD_GEOM_DIR" \
    --polar-rotation $((IMPISH_POINTING_DEG - 90)) # Rotate so the pointing direction is along +z
