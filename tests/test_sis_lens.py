from __future__ import annotations

import math

import mpmath as mp
import numpy as np
import pytest

from core.lens import SISLens, SISLensParameters


def _mpmath_sis_pycbc(w: float, y: float) -> complex:
    mp.mp.dps = 70
    phi_m = -mp.mpf(y + 0.5)
    total = mp.mpc(0)
    for n in range(0, 801):
        term = (
            mp.gamma(1 + mp.mpf(n) / 2)
            / mp.factorial(n)
            * mp.power(-mp.mpc(0, 1) * 2 * w, mp.mpf(n) / 2)
            * mp.hyp1f1(-mp.mpf(n) / 2, 1, 1j * w * y * y / 2)
        )
        total += term
        if n > 30 and abs(term) < mp.mpf("1e-55"):
            break
    old = complex(mp.exp(-mp.mpc(0, 1) * w * phi_m) * total)
    return complex(np.conj(old))


@pytest.fixture
def wave_optics_parameters() -> SISLensParameters:
    # sigma_v = 20 km/s at these distances gives t_E ~ 156 s, w ~ 0.4-2.2
    # across a LISA-like band: a genuine wave-optics SIS case.
    return SISLensParameters(
        sigma_v_kms=20.0,
        source_position_y=0.5,
        z_lens=0.0,
        d_l_mpc=1000.0,
        d_s_mpc=2000.0,
        d_ls_mpc=1000.0,
    )


def test_sis_time_scales_and_images(wave_optics_parameters):
    lens = SISLens()
    lens.validate(wave_optics_parameters)
    theta_e = lens.einstein_radius_rad(wave_optics_parameters)
    t_e = lens.time_scale_seconds(wave_optics_parameters)
    assert theta_e > 0.0
    assert t_e == pytest.approx(1.609e2, rel=3e-2)
    mu_plus, mu_minus = lens.magnifications(wave_optics_parameters)
    assert mu_plus == pytest.approx(3.0)
    assert mu_minus == pytest.approx(-1.0)
    assert lens.time_delay_seconds(wave_optics_parameters) == pytest.approx(t_e)

    outer = SISLensParameters(sigma_v_kms=20.0, source_position_y=2.0, d_l_mpc=1000.0, d_s_mpc=2000.0, d_ls_mpc=1000.0)
    mu_plus_outer, mu_minus_outer = lens.magnifications(outer)
    assert mu_plus_outer == pytest.approx(1.5)
    assert mu_minus_outer == 0.0
    assert lens.time_delay_seconds(outer) == pytest.approx(4.0 * t_e)


def test_sis_low_frequency_limit_is_smooth(wave_optics_parameters):
    lens = SISLens()
    # The SIS profile is long-range, so the approach to F=1 has a sqrt(w)
    # correction; use a correspondingly small w to test the limit itself.
    value, method, _largest = lens._amplification_scalar(1e-12, 0.5)
    assert method in {"exact_double", "exact_mpmath"}
    assert abs(value - 1.0) < 1e-5


@pytest.mark.parametrize(
    "w,y",
    [
        (0.05, 0.5),
        (0.5, 0.5),
        (5.0, 0.5),
        (20.0, 1.0),
        (30.0, 0.5),
    ],
)
def test_sis_wave_optics_series_matches_mpmath(w, y):
    lens = SISLens()
    value, method, _largest = lens._amplification_scalar(w, y)
    assert method.startswith("exact")
    reference = _mpmath_sis_pycbc(w, y)
    assert abs(value - reference) / abs(reference) < 2e-5


def test_sis_geometric_branch_matches_known_limit(wave_optics_parameters):
    lens = SISLens()
    w = 100.0
    y = 0.5
    value, method, _largest = lens._amplification_scalar(w, y)
    assert method == "geometric"
    mu_plus = 1.0 + 1.0 / y
    mu_minus = 1.0 - 1.0 / y
    expected = math.sqrt(mu_plus) + 1j * math.sqrt(abs(mu_minus)) * np.exp(-2j * w * y)
    assert abs(value - expected) < 1e-12

    frequencies = np.linspace(4.0e-4, 2.2e-3, 30)
    response = lens.amplification(frequencies, wave_optics_parameters)
    assert np.all(np.isfinite(response.amplification))
    assert sum(response.diagnostics["method_counts"].values()) == frequencies.size
    assert response.diagnostics["time_scale_seconds"] == pytest.approx(
        lens.time_scale_seconds(wave_optics_parameters)
    )


def test_sis_timing_diagnostics_flags_alias_and_single_image(wave_optics_parameters):
    lens = SISLens()
    delta_f = 1.0 / 2.0**18
    t_e = lens.time_scale_seconds(wave_optics_parameters)
    default = lens.timing_diagnostics(wave_optics_parameters, delta_f)
    assert default["sis_two_images"] is True
    assert default["sis_time_delay_seconds"] == pytest.approx(t_e)
    assert default["sis_fft_duration_seconds"] == pytest.approx(1.0 / delta_f)
    assert default["sis_fringe_spacing_hz"] == pytest.approx(1.0 / t_e)
    assert default["sis_alias_risk"] is False
    assert default["sis_fringe_resolved"] is True

    aliased = SISLensParameters(
        sigma_v_kms=200.0,
        source_position_y=0.5,
        z_lens=0.0,
        d_l_mpc=1000.0,
        d_s_mpc=2000.0,
        d_ls_mpc=1000.0,
    )
    bad = lens.timing_diagnostics(aliased, delta_f)
    assert bad["sis_alias_risk"] is True
    assert bad["sis_time_delay_seconds"] >= bad["sis_fft_duration_seconds"]
    assert bad["sis_fringe_resolved"] is False
    assert any("混叠" in message for message in bad["sis_timing_messages"])

    single = SISLensParameters(
        sigma_v_kms=20.0,
        source_position_y=2.0,
        z_lens=0.0,
        d_l_mpc=1000.0,
        d_s_mpc=2000.0,
        d_ls_mpc=1000.0,
    )
    one_image = lens.timing_diagnostics(single, delta_f)
    assert one_image["sis_two_images"] is False
    assert one_image["sis_time_delay_seconds"] is None
    assert one_image["sis_fringe_spacing_hz"] is None
    assert one_image["sis_alias_risk"] is False
    assert any("单像" in message for message in one_image["sis_timing_messages"])


def test_sis_rejects_invalid_parameters(wave_optics_parameters):
    lens = SISLens()
    with pytest.raises(ValueError):
        lens.validate(SISLensParameters(sigma_v_kms=0.0, source_position_y=0.5))
    with pytest.raises(ValueError):
        lens.validate(SISLensParameters(sigma_v_kms=20.0, source_position_y=0.0))
    with pytest.raises(ValueError):
        lens.validate(
            SISLensParameters(
                sigma_v_kms=20.0,
                source_position_y=0.5,
                d_l_mpc=1000.0,
                d_s_mpc=1000.0,
                d_ls_mpc=1200.0,
            )
        )
