# Slurm workflow for IMPISH energy redistribution simulations

Slurm scripts for submitting batch jobs for IMPISH modeling runs.
Some scripts can be run as normal bash scripts for local testing,
but some are required to be `sbatch`ed.
Some parameters like memory, # CPUs, etc.
might need adjustment per-script.
The default values are probably good enough.

All of the slurm scripts should be located in the same directory.

## General workflow

1. Set up environment in `setup.env`: comments describe variables
2. Make a venv in `$IMPISH_OUT_BASE`: `uv venv`
3. Clone the analytical detector simulation repo into `$IMPISH_OUT_BASE`
    - `cd` into `$IMPISH_OUT_BASE`
    - `git clone https://github.com/umn-impish/analytical-detector-sim.git`
    - activate the `.venv`
    - `cd` into the repo
    - run `uv pip install -e .`
    - run `uv pip install astropy numpy asdf asdf-astropy multiprocess msgpack`
4. Run `generate-atmosphere-asdf.slurm` 
    - For especially long events, we might need to generate multiple `.asdf`,
      multiple response matrices, and interpolate across them.
5. Generate an atmosphere geometry, slab or spherical, using the `.asdf` from the previous step.
   Run `generate-atmosphere-geometry.slurm`.
    - Option 1: `ATM_GEOMETRY=spherical`.
      Spherical geometry is technically more accurate, and works for shallow solar elevations (near midnight).
      An angularly-symmetric atmosphere is assumed (variations only along the spherical radius).
      This should be accurate enough for X-ray response calculations.
    - Option 2: `ATM_GEOMETRY=slab`.
      This generates a "slab" geometry like in [Pendleton+1994](https://doi.org/10.1086/175233).
      This works OK near solar noon, but is not good for steep inclinations,
      and is technically not correct because it neglects curvature,
      which can lead to altitude deviations of ~50km near the center of the slab
      relative to a spherical shell model.
6. Run the atmospheric simulation for selected solar altitude: `run-all-atm.slurm`.
    - Sometimes the runs get stuck due a navigation error. Check Slurm logs (emails)
      for failed runs and re-run the failed runs: `sbatch run-atm-local-scratch.slurm <left ebin>`
    - Check for bad runs by (e.g.) `for edge in {10..250}; do echo -n "$edge: "; ls g4-run-$edge.tar.gz; done`
7. Convert the G4 atmosphere runs into 3D momentum histograms: run `histogram-all-atm-runs.slurm`
8. Generate the `CentralEventGenerator` metadata files from the 3D momentum histograms: `generate-central.slurm`
9. Run the energy redistribution matrix simulations: `run-all-central.slurm`
    - Again, sometimes the Slurm runs get stuck. Verify which have failed,
      and re-run the ones that failed.
10. Convert the energy redistribution runs from event lists into response matrices: `generate-all-response-cols.slurm`
11. Combine the response matrix columns into a single matrix. Just do that locally. Each column is stored as an ASDF file,
   with an entry per detector.

After the per-event generation, things like energy resolution and low-E cutoffs can be applied locally and via
a separate workflow.
