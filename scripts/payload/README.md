# `payload` scripts

This contains information for preparing the 3D payload models to be imported into Geant4.
Various materials are defined in `materials.py`, and `board-data.ecsv` contains values used to define materials representing each PCB.
`part_prep.py` will generate a directory with the Geant-ready STL files and a file called `materials.json` that tells Geant4 what materials to assign to each STL.


# Usage

`part_prep.py` requires input files with the following format: `material-name_part-name-number.STL`.
The files output by this script will be `part-name.stl`.
Using SolidWorks, the workflow was roughly as follows:
1. Defeature the fully-detailed payload model
    - We don't need detail down to the discrete circuit components
2. Assign materials to each part
    - This was solely for naming purposes to make generating `materials.json` much easier; the properties (e.g. density) didn't matter
3. Export each part to an STL file: `material-name_part-name-number.STL`
    - Duplicate parts (such as screws used in multiple places) are postfixed with a unique value
4. Run `part_prep.py` on the resulting parts
5. Import into Geant and run the simulations
