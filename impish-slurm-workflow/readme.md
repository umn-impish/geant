# Slurm workflow for IMPISH energy redistribution simulations

Slurm scripts for submitting batch jobs for IMPISH modeling runs.
Some scripts can be run as normal bash scripts for local testing,
but some are required to be `sbatch`ed.
Some parameters like memory, # CPUs, etc.
might need adjustment per-script.
The default values are probably good enough.

All of the slurm scripts should be located in the same directory.

## General workflow

0. Run external script to generate atmospheric densities vs. altitude [from analytical sim](https://github.com/umn-impish/analytical-detector-sim/blob/main/projects/impish-piggyback/mass_fractions.py). Latitude, longitude, and observation time are required.
    - For especially long events, we might need to generate multiple response matrices, and interpolate across them.
    - Install required packages in the venv: `uv pip install astropy numpy asdf asdf-astropy multiprocess msgpack`
1. Set up environment in `setup.env`: comments describe variables
2. Run `generate-atmosphere-geometry.slurm` to turn the atmospheric `.asdf` composition file into metadata + a macro header
3. Run the atmospheric simulation for selected solar altitude: `run-all-atm.slurm`.
4. Convert the G4 atmosphere runs into 3D momentum histograms: run `.slurm`
5. Generate the `CentralEventGenerator` metadata files from the 3D momentum histograms: `generate-central.slurm`
6. Run the energy redistribution matrix simulations: `run-all-central.slurm`
7. Convert the energy redistribution runs from event lists into response matrices: `generate-all-response-cols.slurm`
8. Combine the response matrix columns into a single matrix. Just do that locally. Each column is stored as an ASDF file,
   with an entry per detector.

After the per-event generation, things like energy resolution and low-E cutoffs can be applied locally and via
a separate workflow.
