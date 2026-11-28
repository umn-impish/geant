#!/bin/bash

for lowedge in {10..299}; do
    sbatch run-atm-local-scratch.slurm $lowedge
done
