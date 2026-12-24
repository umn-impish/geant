import argparse
import itertools
import os
import pathlib

import asdf
import build_spherical_atmosphere as bsa
import numpy as np
from astropy import R_earth as r_e


def main():
    parser = argparse.ArgumentParser(
        description=(
            "Accepts a single output data folder of a Geant4 run "
            "along with some additional information to bin the run outputs "
            "into a momentum (energy) histogram. "
            "The histogram is written to an ASDF file. "
            "Compatible with both slab and spherical zone detector geometries."
        )
    )
    parser.add_argument(
        "-D",
        "--input-direc",
        type=str,
        required=True,
        help="Directory containiing G4 run",
    )
    parser.add_argument(
        "-e",
        "--e-min",
        type=float,
        required=True,
        help="The left energy bin edge for this G4 run",
    )
    parser.add_argument(
        "-E",
        "--e-max",
        type=float,
        required=True,
        help="The right energy bin edge for this G4 run",
    )
    parser.add_argument(
        "-n",
        "--num-momentum-bins",
        type=int,
        required=True,
        help="Number of momentum bins to span (-e_max, e_max); even number",
    )
    parser.add_argument(
        "-o",
        "--output-direc",
        type=str,
        required=True,
        help="The directory to which the .asdf histogram is saved",
    )
    args = parser.parse_args()

    if args.num_momentum_bins % 2 != 0:
        raise ValueError("Number of momentum bins must be an even number")

    if (geom := os.environ["ATM_GEOMETRY"]) not in {"spherical", "slab"}:
        raise ValueError(f"Unsupported geometry type {geom}")

    print("Load momenta")
    all_momenta = []
    all_energies = []
    all_positions = []
    with open(pathlib.Path(args.input_direc) / "cryst-out.tab", "r") as f:
        for line in f:
            # Assumed data format:
            # - [evt|track x N] [(position, E) x N] [(momentum) x N]
            portions = line.strip().split()
            num_hits = sum("|" in p for p in portions)

            # Need the +1 because of the energy entry
            pos_iter, mom_iter = (
                itertools.islice(portions, num_hits + 1, 2 * num_hits + 1),
                itertools.islice(portions, 1 + 2 * num_hits, None),
            )
            energies = []
            positions = []
            for x in pos_iter:
                # Energy is stored in the last entry of position.
                p_and_e = [float(z) for z in x[1:-1].split(",")]
                energies.append(p_and_e[-1])
                positions.append(p_and_e[:-1])
            momenta = [[float(x) for x in p[1:-1].split(",")] for p in mom_iter]
            all_momenta += momenta
            all_energies += energies
            all_positions += positions

    all_momenta = np.array(all_momenta)
    all_energies = np.array(all_energies)
    all_positions = np.array(all_positions)
    print("Done loading; time to histogram")

    # Energy bins span from (-emax --> +emax)
    # with uniform delta E, and the origin is at the edge of a bin
    # by construction.
    # The momentum is in units of energy (E = pc with c = 1)
    emin, emax = args.e_min, args.e_max
    energy_bin_de = (2 * emax) / args.num_momentum_bins
    energy_bins = np.concatenate(
        (
            np.arange(-emax, 0, energy_bin_de),
            np.arange(0, emax + energy_bin_de, energy_bin_de),
        )
    )

    # Bin the momenta weighted by cosine between momentum and surface
    # See: Shultis, J. K., & Faw, R. E. (2011). An MCNP primer, Sec 3.6.2
    if geom == "slab":
        pz = all_momenta[:, 2]
        cosine = pz / 1.0
    else:
        # Should be the case because of guard earlier,
        # but assert it anyway.
        assert geom == "spherical"
        nhat = all_positions / np.linalg.norm(all_positions, axis=1)
        # The angle we want is "local zhat" with momentum vector
        cosine = np.dot(all_momenta, nhat)
        # But, the momenta themselves need to get reprojected
        # in to this local tangent frame, too.

        # Gram-Schmidt basis construction:
        # z' = rhat
        # x' = rhat - (rhat . zhat)zhat, then normalize
        # y' = cross(z', x'), then normalize
        raise NotImplementedError
        ez = nhat
        ex = np.cross(ez, np.array(0, 0, 1))
        ex /= np.linalg.norm(ex, axis=1)
        ey = np.cross(ez, ex)
        # Reproject each momentum into its respective hit's local tangent frame:
        # this un-does the azimuthal smearing introduced with the annulus/spherical zone trick
        all_momenta = np.stack([
            np.sum(all_momenta * ex, axis=-1),
            np.sum(all_momenta * ey, axis=-1),
            np.sum(all_momenta * ez, axis=-1),
        ])

    momentum_hg, *_ = np.histogramdd(
        (all_momenta.T * all_energies).T,
        bins=(energy_bins, energy_bins, energy_bins),
        weights=(1 / np.abs(cosine)),
    )

    out_dir = pathlib.Path(args.output_direc)
    out_dir.mkdir(exist_ok=True, parents=True)
    print("Done histogramming; time to save")
    af = asdf.AsdfFile(tree={"histogram": momentum_hg, "bin_edges": energy_bins})
    af.write_to(out_dir / f"{emin}-{emax}.asdf", all_array_compression="bzp2")


if __name__ == "__main__":
    main()
