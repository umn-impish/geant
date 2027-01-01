import argparse
import os
import pathlib

import asdf
import numpy as np


def parse_args() -> argparse.Namespace:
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
        type=pathlib.Path,
        required=True,
        help="Directory containing G4 run",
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
        type=pathlib.Path,
        required=True,
        help="The directory to which the .asdf histogram is saved",
    )
    return parser.parse_args()


def main():
    args = parse_args()

    if args.num_momentum_bins % 2 != 0:
        raise ValueError("Number of momentum bins must be an even number")

    if (geom := os.environ.get("ATM_GEOMETRY")) not in {"spherical", "slab"}:
        raise ValueError(f"Unsupported geometry type {geom}")

    print("Load momenta")
    momenta = []
    track_lengths = []
    _DELIM_TABLE = str.maketrans({c: " " for c in "()[],;"})
    with open(args.input_direc.resolve() / "passthru-out.tab", "r") as f:
        for line in f:
            cleaned = line.translate(_DELIM_TABLE).strip()
            if not cleaned:
                continue  # Run with zero hits

            vals = np.fromstring(cleaned, sep=" ", dtype=np.float64)
            if vals.size % 9 != 0:
                raise ValueError(f"Expected a multiple of 9 values, got {vals.size}")

            hits = vals.reshape(-1, 9)
            x, p, track_len = hits[:, 2:5], hits[:, 5:8], hits[:, 8]
            if geom == "spherical":
                p = rotate_momenta_to_local_tangent_frame(x, p)
            track_lengths.append(track_len)
            momenta.append(p)

    momenta = np.concatenate(momenta, axis=0)
    track_lengths = np.concatenate(track_lengths, axis=0)

    print("Histogram momenta")
    # Energy bins span from (-emax --> +emax)
    # with uniform delta E, and the origin is at the edge of a bin
    # by construction.
    # The momentum is in units of energy (E = pc with c = 1)
    emin, emax = args.e_min, args.e_max
    de = (2 * emax) / args.num_momentum_bins
    nb = args.num_momentum_bins // 2
    # Stride across the integers to definitely put zero on a bin edge;
    # don't want any interpolation artefacts there.
    energy_bins = np.arange(-nb, nb + 1) * de
    momentum_hg, *_ = np.histogramdd(
        sample=momenta,
        bins=(energy_bins, energy_bins, energy_bins),
        # Weight the momentum by the track length;
        # as per MCNP, this estimates flux per volume cell
        # of simulation.
        # The lengths weights to get normalized out down the line,
        # but here the absolute normalization is unimportant.
        weights=track_lengths,
    )

    out_dir = args.output_direc.resolve()
    out_dir.mkdir(exist_ok=True, parents=True)

    print("Done histogramming; time to save")
    af = asdf.AsdfFile(tree={"histogram": momentum_hg, "bin_edges": energy_bins})
    af.write_to(out_dir / f"{emin}-{emax}.asdf", all_array_compression="bzp2")


def rotate_momenta_to_local_tangent_frame(x: np.ndarray, p: np.ndarray) -> np.ndarray:
    """Given a set of positions `x` and momenta `p`, rotate each momentum into
    its respective balloon 'local tangent frame,' where rhat = zhat, and xhat/yhat form a right-handed
    coordinate system perpendicular to zhat.

    By convention, `xhat_local = cross(zhat_global, zhat_local)`, and
    `yhat_local = cross(zhat_local, xhat_local)`.
    """
    pos = np.asarray(x, dtype=float)
    mom = np.asarray(p, dtype=float)

    # Local zhat = rhat
    pz_hat = pos / np.linalg.norm(pos, axis=-1, keepdims=True)
    # Set up the coordinate system so that the Sun direct flux lies in the xz plane.
    # Let ghat = global zhat, zhat = local zhat, xhat = local xhat, x = local x (unnormed).
    # then, x = ghat - (ghat . zhat)zhat. In other words,
    px_hat = np.array([0.0, 0.0, 1.0]) - pz_hat[:, 2:3] * pz_hat
    px_hat /= np.linalg.norm(px_hat, axis=-1, keepdims=True)
    py_hat = np.cross(pz_hat, px_hat)  # right-handed: px_hat x py_hat = rhat
    # Local "Up": z_hat aligned with r_hat

    # Project global momentum onto the local orthonormal basis
    # the einsum notation means: dot along index j (direction), but keep index i.
    # each is equivalent to np.sum(mom * x_hat, axis=-1) with no temporary array alloc.
    px_loc = np.einsum("ij,ij->i", mom, px_hat)
    py_loc = np.einsum("ij,ij->i", mom, py_hat)
    pz_loc = np.einsum("ij,ij->i", mom, pz_hat)

    return np.column_stack([px_loc, py_loc, pz_loc])


if __name__ == "__main__":
    main()
