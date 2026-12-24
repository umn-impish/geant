"""Generate full-Earth + spherical atmosphere metadata (meta.json) and a GPS annulus partial macro."""

import inspect
import json
import os
import pathlib
import sys
from typing import cast

import numpy as np
from astropy import table as atab
from astropy import units as u
from astropy.constants import R_earth

REQ_ENVARS = (
    kALT := "IMPISH_ALTITUDE",
    kELEV := "SOLAR_ELEVATION_DEG",
    kGEOM_DIR := "ATM_GEOMETRY_DIR",
    kDET_STRIP_HALF := "ATM_DET_STRIP_HALF_DEG",
    kANNULUS_PAD := "ATM_ANNULUS_PAD_DEG",
    kATM_SPHERICAL_GEOM_META_FN := "ATM_SPHERICAL_GEOMETRY_META_FN",
)


def compute_annulus_bounds(
    target_radius: u.Quantity[u.km],
    toa_radius: u.Quantity[u.km],
    elevation: u.Quantity[u.deg],
    strip_half_deg: float,
    pad_deg: float,
) -> tuple[float, float, float, float, float]:
    """Return (theta_0_deg, th_min_deg, th_max_deg, b_min_km, b_max_km)."""
    theta_0_deg = 90.0 - elevation.to_value(u.deg)
    th_min_deg = max(0.0, theta_0_deg - strip_half_deg - pad_deg)
    th_max_deg = min(90.0, theta_0_deg + strip_half_deg + pad_deg)

    r_target = target_radius.to_value(u.km)
    r_toa = toa_radius.to_value(u.km)

    b_min_km = float(r_target * np.sin(np.deg2rad(th_min_deg)))
    b_max_km = float(r_toa * np.sin(np.deg2rad(th_max_deg)))
    return float(theta_0_deg), float(th_min_deg), float(th_max_deg), b_min_km, b_max_km


def write_partial_macro(
    out_dir: pathlib.Path,
    target_radius: u.Quantity[u.km],
    toa_radius: u.Quantity[u.km],
    elevation: u.Quantity[u.deg],
    strip_half_deg: float,
    pad_deg: float,
) -> None:
    """Write partial-macro.mac configured for a GPS Annulus source above the atmosphere."""
    theta_0_deg, th_min_deg, th_max_deg, b_min_km, b_max_km = compute_annulus_bounds(
        target_radius=target_radius,
        toa_radius=toa_radius,
        elevation=elevation,
        strip_half_deg=strip_half_deg,
        pad_deg=pad_deg,
    )
    r_toa_km = float(toa_radius.to_value(u.km))
    # Place the source plane strictly outside the outer atmospheric shell at b_min.
    z_src_km = float(np.sqrt(max(0.0, r_toa_km**2 - b_min_km**2))) + 10.0

    macro_text = inspect.cleandoc(
        f"""
        # elevation={elevation.to_value(u.deg):.2f} deg, zenith={theta_0_deg:.2f} deg
        # padded_theta=[{th_min_deg:.2f}, {th_max_deg:.2f}] deg, strip_half={strip_half_deg:.2f} deg
        # b_range=[{b_min_km:.2f}, {b_max_km:.2f}] km
        /gps/particle gamma
        /gps/pos/type Plane
        /gps/pos/shape Annulus
        /gps/pos/centre 0 0 {z_src_km:.2f} km
        /gps/pos/inner_radius {b_min_km:.2f} km
        /gps/pos/radius {b_max_km:.2f} km
        /gps/direction 0 0 -1
        /gps/ene/type Lin
        /gps/ene/gradient 0
        /gps/ene/intercept 1
        """
    )
    (out_dir / "partial-macro.mac").write_text(macro_text + "\n", encoding="utf-8")


def generate_meta(
    fracs_file: pathlib.Path,
    target_altitude_km: float,
    elevation: float,
    out_dir: pathlib.Path,
    strip_half_deg: float,
    pad_deg: float,
) -> None:
    """Generate full-Earth + spherical atmosphere meta.json and partial-macro.mac."""
    shell_data = cast(atab.QTable, atab.QTable.read(fracs_file))
    alts = shell_data["altitude"].to(u.km)

    thicknesses = np.diff(alts.to_value(u.km))
    if not np.allclose(thicknesses, thicknesses[0]):
        raise ValueError("Expected uniform altitude spacing")
    shell_dr = thicknesses[0] << u.km

    det_thick = 10 << u.meter
    r_earth = R_earth.to(u.km)
    # The NRLMSIS runs are valid for slab midpoints ...
    r_mids = r_earth + alts
    # ... but the geometry dictates spherical shells,
    # which start at (mid - dr/2)
    r_starts = r_mids - shell_dr / 2
    toa_radius = r_starts[-1] + shell_dr + det_thick

    elements = [c for c in shell_data.colnames if c not in {"altitude", "density"}]
    target_idx = int(np.argmin(np.abs(alts.to_value(u.km) - target_altitude_km)))

    out_dir.mkdir(parents=True, exist_ok=True)
    write_partial_macro(
        out_dir=out_dir,
        target_radius=target_altitude_km + r_earth,
        toa_radius=toa_radius,
        elevation=elevation << u.deg,
        strip_half_deg=strip_half_deg,
        pad_deg=pad_deg,
    )

    zero_vec = [0.0, 0.0, 0.0]
    full_phi = float(2.0 * np.pi)
    full_theta = float(np.pi)

    meta: dict[str, dict] = {
        "earth": {
            "primitive_type": "sphere",
            "type": "passive",
            "r_min": 0.0,
            "r_max": float(r_earth.to_value(u.mm)),
            "phi_start": 0.0,
            "delta_phi": full_phi,
            "theta_start": 0.0,
            "delta_theta": full_theta,
            "material": "G4_CONCRETE",
            "euler_rotation": zero_vec,
            "translation": zero_vec,
            "color": [0, 0.1, 1, 1.0],
        }
    }

    for i, row in enumerate(shell_data):
        raw_fracs = {k: float(row[k]) for k in elements}
        total = sum(raw_fracs.values())
        components = {k: v / total for k, v in raw_fracs.items()}

        det_r_delta = det_thick if i >= target_idx else 0.0 << u.km
        r_i = r_starts[i]
        key = f"shell{i}"

        meta[key] = {
            "primitive_type": "sphere",
            "type": "passive",
            "r_min": float((r_i + det_r_delta).to_value(u.mm)),
            "r_max": float((r_i + shell_dr + det_r_delta).to_value(u.mm)),
            "phi_start": 0.0,
            "delta_phi": full_phi,
            "theta_start": 0.0,
            "delta_theta": full_theta,
            "material": key,
            key: {
                "density": float(row["density"].to_value(u.g / u.cm**3)),
                "components": components,
            },
            "euler_rotation": zero_vec,
            "translation": zero_vec,
            "color": [0.8, 0.8, 0.8, 0.01],
        }

    # Narrow spherical zone detector centered at solar zenith theta_0 across all azimuths.
    theta_0_deg = 90.0 - float(elevation.to_value(u.deg))
    det_theta_start = float(np.deg2rad(max(0.0, theta_0_deg - strip_half_deg)))
    det_theta_end = float(np.deg2rad(min(180.0, theta_0_deg + strip_half_deg)))

    det_r_min = r_starts[target_idx]
    meta["detector"] = {
        "material": "G4_Galactic",
        "type": "passthru_detector",
        "primitive_type": "sphere",
        "r_min": float(det_r_min.to_value(u.mm)),
        "r_max": float((det_r_min + det_thick).to_value(u.mm)),
        "phi_start": 0.0,
        "delta_phi": full_phi,
        "theta_start": det_theta_start,
        "delta_theta": det_theta_end - det_theta_start,
        "euler_rotation": zero_vec,
        "translation": zero_vec,
        "color": [1.0, 0.0, 1.0, 0.4],
    }

    (out_dir / "meta.json").write_text(
        json.dumps(meta, indent=2) + "\n", encoding="utf-8"
    )

    theta_0_deg, _, _, b_min_km, b_max_km = compute_annulus_bounds(
        target_radius=target_altitude_km + r_earth,
        toa_radius=toa_radius,
        elevation=elevation,
        strip_half_deg=strip_half_deg,
        pad_deg=pad_deg,
    )

    # Some sphere geometry parameters need to be exported for
    # normalization down the line.
    norm_params = {
        "b_min_km": b_min_km,
        "b_max_km": b_max_km,
        "theta_0_deg": theta_0_deg,
        "strip_half_deg": strip_half_deg,
    }
    pathlib.Path(kATM_SPHERICAL_GEOM_META_FN).write_text(
        json.dumps(norm_params, indent=2) + "\n", encoding="utf-8"
    )


def load_envars() -> dict[str, float | str]:
    # Test that the variables are present
    for k in REQ_ENVARS:
        _ = os.environ[k]

    return {
        "target_altitude_km": float(os.environ[kALT]),
        "elevation": float(os.environ[kELEV]),
        "out_dir": float(os.environ[kGEOM_DIR]),
        "strip_half_deg": float(os.environ[kDET_STRIP_HALF]),
        "pad_deg": float(os.environ[kANNULUS_PAD]),
    }


def main() -> None:
    def fail():
        sys.exit(
            f"Usage: python {sys.argv[0]} <mass_fractions_file>;\n"
            "Required envars: " + ", ".join(REQ_ENVARS)
        )

    if len(sys.argv) != 2:
        fail()

    try:
        evs = load_envars()
        generate_meta(fracs_file=pathlib.Path(sys.argv[1]), **evs)
    except KeyError as e:
        print(f"** Missing envar: {e.args[0]}", file=sys.stderr)
        fail()


if __name__ == "__main__":
    main()
