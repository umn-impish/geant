#!/bin/bash

for lowedge in {15..250}; do
    sbatch run-atm-local-scratch.slurm $lowedge
done
