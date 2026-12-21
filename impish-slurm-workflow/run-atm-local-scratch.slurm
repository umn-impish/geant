#!/bin/bash -l
#SBATCH --time=1:00:00
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=64
#SBATCH --mem=16G
#SBATCH --mail-type=FAIL
#SBATCH --mail-user=sette095@umn.edu
#SBATCH --tmp=30G

set -a
source setup.env
set +a

set -euo pipefail

# The left energy edge of this run is the only positional argument
e=$1

# Write data out into a node-local directory
stem="g4-run-$e"
mydir="/scratch.local/$stem"
echo "local scratch dir is $mydir"
rm -rf $mydir
mkdir -p $mydir

# For spherical geometry, we need to fit the
# whole Earth into the simulation,
# whereas for a slab geometry, we just need
# a few hundred km.
[[ "$ATM_GEOMETRY" == "slab" ]] && world_size="1e9"
[[ "$ATM_GEOMETRY" == "spherical" ]] && world_size="2e10"

config="data-dir string $mydir
save-prefix string atm-resp-$e
generator-type string gps
central-generator-config string momentum-meta.json
save-each-cryst-hit-momentum bool 1
save-all-scintillator-positions bool 1
save-track-identifiers bool 1

save-each-cryst-hit-energy bool 0
save-sipm-positions bool 0
save-sipm-energies bool 0
enable-scintillation bool 0

scintillator-time-const double 25.0
lyso-attenuation-length double 50.0
specular-sigma-alpha-deg double 2.0

world-x double $world_size
world-y double $world_size
world-z double $world_size
"
echo "$config" > $mydir/config.file

mac="$mydir/macro.mac"
cp "$ATM_GEOMETRY_DIR/partial-macro.mac" $mac
echo "/gps/ene/min $e keV" >> $mac
echo "/gps/ene/max $(echo "$e + $DE" | bc) keV" >> $mac
echo "/run/printProgress $((ATM_NUM_PRIMARIES / 20))" >> $mac
echo "/run/beamOn $ATM_NUM_PRIMARIES" >> $mac

echo "Macro is:"
cat $mac

echo "Files present:"
ls -lth $mydir

export GEANT4_NUM_CORES=64
"$IMPISH_G4_EXECUTABLE" "$mydir/config.file" "$ATM_GEOMETRY_DIR/meta.json" "$mydir/macro.mac"

# After run is done, copy output data back onto main network storage
cd $mydir
echo "compressing g4 output"
outfn="$stem.tar.gz"
tar -czvf "$outfn" *
mkdir -p "$ATM_OUTPUTS"
rsync -av "$outfn" "$ATM_OUTPUTS/"
