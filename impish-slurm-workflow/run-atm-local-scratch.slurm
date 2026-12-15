#!/bin/bash -l
#SBATCH --time=1:00:00
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=8G
#SBATCH --mail-type=FAIL
#SBATCH --mail-user=sette095@umn.edu
#SBATCH --tmp=30G

set -euo pipefail

set -a
source setup.env
set +a

# The left energy edge of this run is the only positional argument
e=$1

# Write data out into a node-local directory
stem="g4-run-$e"
mydir="/scratch.local/$stem"
echo "local scratch dir is $mydir"
rm -rf $mydir
mkdir -p $mydir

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

world-x double 1000e6
world-y double 1000e6
world-z double 1000e6
"
echo "$config" > $mydir/config.file

mac="$mydir/macro.mac"
cp "$ATM_GEOMETRY_DIR/partial-macro.mac" $mac
echo "/gps/ene/min $e keV" >> $mac
echo "/gps/ene/max $((e + DE)) keV" >> $mac
echo "/run/printProgress $((ATM_NUM_PRIMARIES / 20))" >> $mac
echo "/run/beamOn $ATM_NUM_PRIMARIES" >> $mac

echo "Macro is:"
cat $mac

echo "Files present:"
ls -lth $mydir

export GEANT4_NUM_CORES=16
"$IMPISH_G4_EXECUTABLE" "$mydir/config.file" "$ATM_GEOMETRY_DIR/meta.json" "$mydir/macro.mac"

# After run is done, copy output data back onto main network storage
cd $mydir
echo "compressing g4 output"
outfn="$stem.tar.gz"
tar -czvf "$outfn" *
mkdir -p "$ATM_OUTPUTS"
rsync -av "$outfn" "$ATM_OUTPUTS/"
