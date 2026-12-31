import argparse
import io
import json
import os
import pathlib
import tarfile
from collections import defaultdict
from typing import cast

import asdf
import numpy as np
from astropy import units as u


def spherical_geom_prefactor(
    b_min_km: float,
    b_max_km: float,
    r_det_km: float,
    det_thick_km: float,
    theta_0_deg: float,
    strip_half_deg: float,
) -> float:
    """The geometric prefactor defined for a spherical shell-segment detector.
    The segment is defined between theta = [t1, t2], phi = [0, 2pi], and r = [r1, r2].
    The geometric prefactor is equivalent to the average path length a photon launched
    from an annulus travels through the detector on average when no atmosphere is present.
    The prefactor is imposed by requiring that <Ndet> * prefactor = Ninc,
    where <Ndet> is the expected photon flux based on projected areas.

    It turns out that the prefactor has a simple form:
        prefactor = 1 / [Vdet / Asrc].

    Return unit: [1 / km]
    """
    num = 3 * (b_max_km**2 - b_min_km**2)
    r1, r2 = r_det_km - det_thick_km / 2, r_det_km + det_thick_km / 2
    den = (
        4
        * (r2**3 - r1**3)
        * np.sin(np.deg2rad(theta_0_deg))
        * np.sin(np.deg2rad(strip_half_deg))
    )
    return num / den


def main():
    args = parse_args()

    tracks = None
    proj_areas = None
    print("Load from gzip")
    with tarfile.open(args.g4_run_gzip, "r:*") as tf:
        for m in tf.getmembers():
            if m.name.endswith("cryst-out.tab"):
                f = tf.extractfile(m)
                if not isinstance(f, io.BufferedReader):
                    raise ValueError("Can't load deposited hits from tarfile")
                print("Load in hits")
                tracks = load_hits(f)
                print("Done loading hits")
            elif m.name.endswith("spec-in.tab"):
                f = tf.extractfile(m)
                if not isinstance(f, io.BufferedReader):
                    raise ValueError("Can't load incident photons from tarfile")
                print("Load in areas")
                ninc_payload = int(os.environ["PAYLOAD_NUM_PRIMARIES"])
                proj_areas = load_projected_areas(f, ninc_payload)
                print("Done loading areas")
    print("Done loading")

    # Did these get loaded?
    assert tracks is not None
    assert proj_areas is not None

    input_fn = pathlib.Path(args.g4_run_gzip).name
    emin = float(input_fn.split("-")[1])

    de = float(os.environ["DE"])
    ebins = np.arange(0, emin + 2 * de, de)
    # The total length traversed by particles in the atmosphere simulation
    # is required to normalize the flux between the two simulation stages.
    length_sum = asdf.open(args.input_histogram)["histogram"].sum() << u.mm
    response_cols = compute_drm_columns(tracks, proj_areas, ebins, length_sum)

    # The energy bin is encoded in the input file name
    response_cols["energy_bin"] = [emin, emin + de] << u.keV
    af_out = asdf.AsdfFile(tree=response_cols)
    print("Write out response columns")
    # No compression: the file shouldn't be very large
    af_out.write_to(pathlib.Path(args.output_file).resolve())


def compute_drm_columns(
    tracks: np.ndarray,
    proj_areas: np.ndarray,
    ebins: np.ndarray,
    total_length_traversal: u.Quantity[u.mm],
) -> dict[str, np.ndarray]:
    if os.environ["ATM_GEOMETRY"] == "spherical":
        with open(os.environ["ATM_SPHERICAL_GEOMETRY_META_FN"]) as f:
            sphere_meta = json.load(f)
        geom_prefac = spherical_geom_prefactor(**sphere_meta)
    else:
        assert os.environ["ATM_GEOMETRY"] == "slab"
        # Vacuum atmosphere boundary condition
        # imposes a constant weight of sin(elevation) = cos(phat . zhat)
        geom_prefac: float = np.sin(
            np.deg2rad(float(os.environ["SOLAR_ELEVATION_DEG"]))
        )

    # Each track has a set of hits associated with it,
    # generally all in one crystal,
    # but they can be split between crystals (during a secondary scatter, or something like that)
    x, y, energies = tracks[:, 2], tracks[:, 3], tracks[:, 5]
    filters = {
        "collimated LYSO (D0)": (y > 0) & (x > -70),
        "uncollimated YAP (D1)": (y < 0) & (x < -70),
        "collimated YAP (D2)": (y > 0) & (x < -70),
        "collimated YAP (D3)": (y < 0) & (x > -70),
    }
    response_cols = {}

    # Total normalization from top of atmosphere to payload
    ninc_atm = int(os.environ["ATM_NUM_PRIMARIES"])
    # The normalization here is actually (L_tot / V_det) / (N_inc, atm / A_src)
    # ---exactly the ratio of incident fluence through the detector to that on the atmosphere,
    # using the definition of the length-weighted flux estimator.
    # It's a unitless weighting that communicates how much flux gets from the atmosphere
    # to a specific altitude after integrating away energy, direction, and the like.
    atm_norm = (
        geom_prefac * cast(float, total_length_traversal.to_value(u.km)) / ninc_atm
    )
    # The payload normalization, per-event, is A_eff / N_launched.
    # Because A_eff changes per event, the normalization here just has the denominator.
    payload_norm = 1 / proj_areas.shape[0]
    normalization = atm_norm * payload_norm

    # Add a small floating point guard onto the end of the energy bins.
    ebins = ebins.copy()
    ebins[-1] += 1e-10

    evt_ids = tracks[:, 0].astype(int)
    print("Histogram/normalize effective areas")
    for k, filt in filters.items():
        by_event = defaultdict(float)
        for evt_id, e in zip(evt_ids[filt].tolist(), energies[filt].tolist()):
            if e > 0:
                by_event[evt_id] += e
        unique_events = np.fromiter(
            by_event.keys(), dtype=np.uint64, count=len(by_event)
        )
        event_energies = np.fromiter(
            by_event.values(), dtype=np.float64, count=len(by_event)
        )
        col, _ = np.histogram(
            event_energies, bins=ebins, weights=proj_areas[unique_events]
        )
        response_cols[k] = (normalization * col) << (u.cm**2 * u.ct / u.ph)

    print("Done histogramming")
    return response_cols


def load_hits(f: io.BufferedReader) -> np.ndarray:
    """Format per hit: (track ID, event ID, x, y, z, E for hit)"""
    hits = []
    _DELIM_TABLE = str.maketrans({c: " " for c in "(),"})
    for line in f:
        clean = line.decode("utf-8").translate(_DELIM_TABLE).strip()
        hits.append(np.fromstring(clean, sep=" ", dtype=float).reshape(-1, 6))
    # All of the hits are uniquely indexed by event/track ID,
    # so just collapse them together here
    return np.concatenate(hits, axis=0)


def load_projected_areas(f: io.BufferedReader, ninc: int) -> np.ndarray:
    proj_areas = np.zeros(ninc, dtype=float)
    indices, _, areas = np.loadtxt(f, dtype=float, unpack=True)
    proj_areas[indices.astype(int)] = areas
    return proj_areas


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="""
Given a single (gzipped) directory of name format "completed-[ea]-[eb].tar.gz,
along with the input momentum histogram file at float altitude,
properly bin Geant4 counts into a response matrix column of units (cm2 ct/ph).
"""
    )
    p.add_argument(
        "--input-histogram",
        type=str,
        required=True,
        help="The input Cartesian histogram ASDF file used for the CentralGenerator",
    )
    p.add_argument(
        "--g4-run-gzip",
        type=str,
        required=True,
        help="The G4 run as a gzipped file, containing the standard output directory",
    )
    p.add_argument(
        "--output-file",
        type=str,
        required=True,
        help="File to write out response matrix columns (ASDF format)",
    )
    return p.parse_args()


if __name__ == "__main__":
    main()
