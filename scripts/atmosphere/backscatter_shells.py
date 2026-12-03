"""
Generate a series of shells going from ~100 km above the surface
to ~40km. use nrlmsis to compute density fractions etc. and create shells
of appropriate thicknesses.

Assumes the slabs are all 1km thick.

The detector is a "passthrough" volume, meaning it is a very thin shell
which does not stop particles. It simply records the energy and momentum of the
_incoming_ particles, but the outgoing particles are ignored.
This permits measurement of multi-order scattering along the same track.
"""

import inspect
import json
import pathlib
import sys
from typing import cast

import generate_many_central_gen as gmcg
import numpy as np
from astropy import table as atab
from astropy import units as u
from astropy.constants import R_earth


def generate_meta(
    fracs_file: pathlib.Path, target_altitude: float, elevation: u.Quantity[u.deg]
):
    slab_data = atab.QTable.read(fracs_file)
    slab_side = 800 << u.km
    alts = slab_data["altitude"]

    # 1cm thick shell detector
    det_thick = 1 << u.cm

    # Generate the metadata we need for a bunch of slabs to be layered
    _slab_thicks = alts[1:] - alts[:-1]
    slab_thick = alts[1] - alts[0]
    assert np.allclose(_slab_thicks, slab_thick)
    print(slab_thick)
    extent = alts[-1] - alts[0]
    r_starts = R_earth + alts.copy()
    shell_centers = (alts - alts[0]) - extent / 2
    print(f"Local coordinate shift: {shell_centers[0]}")

    out_dir = pathlib.Path("backscatter-shells-" + fracs_file.stem)
    out_dir.mkdir(exist_ok=True)

    elements: list[str] = [
        c for c in slab_data.columns if c not in {"altitude", "density"}
    ]
    meta = {}

    slab_alts = slab_data["altitude"]
    target_idx = np.argmin(np.abs(slab_alts.to_value(u.km) - target_altitude))
    print("float altitude is at index", target_idx)
    print(f"extent: {extent}")

    # The angle delta is only computed for the smallest starting radius.
    # The angular extent is determined by the desired
    # dx, dy projection.
    delta_ang = (2 * np.arcsin(slab_side / 2 / r_starts[0])).to_value(u.radian)
    print(delta_ang)

    for i, row in enumerate(slab_data):  # pyright: ignore[reportArgumentType]
        fractions = {k: float(row[k]) for k in elements}
        norm = sum(fractions.values())
        components = {}
        for k, v in fractions.items():
            components[k] = v / norm

        # The detector is placed at its target altitude and
        # modifies the radii of the shells, as well as
        # their placements
        det_r_delta = det_thick if i >= target_idx else 0

        r = r_starts[i]
        # To minimize angular distortion,
        # we construct them close to the equator, then
        # rotate to orient them along +z.
        k = f"slab{i}"
        meta[k] = {
            "primitive_type": "sphere",
            "type": "passive",
            "r_min": (r + det_r_delta).to_value(u.mm),
            "r_max": (r + slab_thick + det_r_delta).to_value(u.mm),
            "phi_start": -delta_ang / 2,
            "delta_phi": delta_ang,
            "theta_start": np.pi / 2 - delta_ang / 2,
            "delta_theta": delta_ang,
            "material": k,
            k: {
                "density": float(row["density"].to_value(u.g / u.cm**3)),
                "components": components,
            },
            # Rotate shells so they are oriented at +z
            "euler_rotation": [-np.pi / 2, -np.pi / 2, 0],
            # Add detection slab thickness onto slabs above it
            "translation": [
                0,
                0,
                (shell_centers[i] + det_r_delta - r_starts[i]).to_value(u.mm),
            ],
            "color": [0.8, 0.8, 0.8, 0.01],
        }

    # The detector is offset from the target slab
    # and is very very low density (vacuum)
    special = meta[f"slab{target_idx}"]
    meta["detector"] = {
        "material": "G4_Galactic",
        "type": "passthru_detector",
        "primitive_type": "sphere",
        "r_min": (det_rmin := r_starts[target_idx]).to_value(u.mm),
        "r_max": (det_rmin + det_thick).to_value(u.mm),
        "phi_start": special["phi_start"],
        "delta_phi": special["delta_phi"],
        "theta_start": special["theta_start"],
        "delta_theta": special["delta_theta"],
        "euler_rotation": special["euler_rotation"],
        "translation": [
            0,
            0,
            special["translation"][2],
        ],
        "color": [1, 0, 1, 0.4],
    }

    with open(out_dir / "meta.json", "w") as f:
        json.dump(meta, f, indent=2)


def generate_macro_and_cfg(
    atmosphere_extent: u.Quantity[u.km],
    slab_side: u.Quantity[u.km],
    elevation: u.Quantity[u.deg],
    out_direc: pathlib.Path,
):
    """Assumes there is a file called simulation.config.file in the CWD."""
    zloc = cast(float, (atmosphere_extent / 2).to_value(u.km)) + 10
    zdir = -float(np.sin(elevation))
    xdir = -float(np.cos(elevation))
    xloc = cast(float, slab_side.to_value(u.km)) / 4
    macro_base = f"""/gps/particle gamma
                    # Need to update this depending on the geometry
                    /gps/pos/centre {xloc:.0f} 0 {zloc:.0f} km
                    /gps/pos/type Point

                    /gps/direction {xdir} 0 {zdir}

                    /gps/ene/type Lin
                    /gps/ene/gradient 0
                    /gps/ene/intercept 1
                    /run/printProgress 50000
                    """
    macro_base = inspect.cleandoc(macro_base)

    default_cfg = gmcg.read_geant_config(pathlib.Path("simulation.config.file"))

    de = 1
    for energy in np.arange(10, 300, dtype=int):
        with open(out_direc / f"macro-{energy}.mac", "w") as f:
            print(macro_base, file=f)
            print(f"/gps/ene/min {energy}", file=f)
            print(f"/gps/ene/max {energy + de}", file=f)
            print("/run/beamOn 10000000", file=f)

        my_cfg = default_cfg.copy()
        my_cfg["data-dir"] = (data_direc := f"data-{energy}")
        (out_direc / data_direc).mkdir(exist_ok=True)
        gmcg.write_geant_config(out_direc / f"cfg-{energy}.file", my_cfg)


if __name__ == "__main__":
    # Calculated using pymsis results
    try:
        fracs_file = pathlib.Path(sys.argv[1])
    except IndexError:
        print("Supply the mass fractions .asdf as the sole script argument")
        sys.exit(1)

    generate_meta(fracs_file, 40, elevation=30 << u.deg)
