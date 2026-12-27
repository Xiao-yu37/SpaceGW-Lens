"""Derived, human-readable waveform diagnostics for the waveform page."""
from __future__ import annotations

import math

import numpy as np

from .physics import f_isco_hz


def derived_quantities(result) -> dict:
    """Compute masses, f_ISCO, phase coverage and grid diagnostics.

    The current ``BinaryParameters`` model has no cosmological redshift; the
    page therefore treats source-frame and detector-frame masses as equal for
    z=0.  The returned values are diagnostics, not additional template cuts.
    """
    params = result.parameters
    m1 = float(params.mass1_msun)
    m2 = float(params.mass2_msun)
    total = m1 + m2
    eta = m1 * m2 / (total * total)
    chirp = (m1 * m2) ** 0.6 / total**0.2
    f_isco = f_isco_hz(total)
    frequencies, hp, _hc = result.active_band()
    cycles = None
    if hp.size >= 2:
        phase = np.unwrap(np.angle(hp))
        cycles = abs(float(phase[-1] - phase[0])) / (2.0 * math.pi)
    lower = float(result.grid.f_lower_hz)
    upper = float(frequencies[-1]) if frequencies.size else float(result.grid.f_active_max_hz)
    if upper < f_isco:
        stage = "当前有效频带最高频率低于 Schwarzschild f_ISCO，主要覆盖旋近（inspiral）阶段；模板自身可能有更早/更晚的截断。"
    elif lower > f_isco:
        stage = "当前有效频带从 f_ISCO 以上开始，可能覆盖并合/铃宕；f_ISCO 只是参考尺度，不等于各模板的截断条件。"
    else:
        stage = "当前有效频带跨越 f_ISCO，同时覆盖旋近后期与并合附近；是否包含铃宕取决于具体模板及其参数支持范围。"
    return {
        "total_mass_msun": total,
        "symmetric_mass_ratio": eta,
        "chirp_mass_msun": chirp,
        "f_isco_hz": f_isco,
        "phase_cycles_in_band": cycles,
        "active_bins": int(result.active_sample_count),
        "fft_duration_s": float(result.grid.duration_s),
        "nyquist_hz": float(result.grid.f_nyquist_hz),
        "f_lower_hz": lower,
        "f_active_max_hz": upper,
        "band_crosses_isco": lower <= f_isco <= upper,
        "stage_hint": stage,
        "source_frame_note": "当前 BinaryParameters 未设置源红移，页面按 z=0 解释质量；源帧与探测器帧质量数值相同。",
    }
