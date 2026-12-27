from __future__ import annotations

import importlib
from pathlib import Path

from core.navigation import KEY_TO_ITEM, LABEL_TO_ITEM, NAVIGATION, first_label, query_value_to_label
from core.waveform import catalog

PAGES_DIR = Path(__file__).resolve().parents[1] / "pages"


def test_seven_pages_are_registered_once():
    assert len(NAVIGATION) == 7
    assert len(KEY_TO_ITEM) == 7
    assert len(LABEL_TO_ITEM) == 7
    assert [item.key for item in NAVIGATION] == [
        "home",
        "waveform",
        "lens",
        "analysis",
        "estimation",
        "detector",
        "theory",
    ]
    for item in NAVIGATION:
        assert (PAGES_DIR / f"{item.module}.py").is_file()


def test_page_modules_import():
    for item in NAVIGATION:
        module = importlib.import_module(f"pages.{item.module}")
        assert callable(module.render)


def test_first_page_and_query_mapping():
    assert first_label() == NAVIGATION[0].label
    assert query_value_to_label("waveform") == KEY_TO_ITEM["waveform"].label
    assert query_value_to_label("not-a-page") is None
    assert query_value_to_label(None) is None


def test_template_catalog_has_eight_templates_and_three_groups():
    assert len(catalog.TEMPLATES) == 8
    assert set(catalog.CATEGORY_ORDER) == {"PN", "IMR", "EOB"}
    assert len(catalog.templates_for_category("PN")) == 3
    assert len(catalog.templates_for_category("IMR")) == 3
    assert len(catalog.templates_for_category("EOB")) == 2
    assert [item.name for item in catalog.TEMPLATES] == [
        "TaylorF2",
        "TaylorT4",
        "SpinTaylorT4",
        "IMRPhenomD",
        "IMRPhenomXAS",
        "IMRPhenomPv2",
        "SEOBNRv4",
        "SEOBNRv4_ROM",
    ]


def test_catalog_status_counts_sum_to_eight():
    counts = catalog.status_counts()
    assert sum(counts.values()) == 8
    assert counts["verified"] + counts["verified_nonspinning"] + counts["blocked_missing_data"] == 8
    rom_status = catalog.TEMPLATES_BY_NAME["SEOBNRv4_ROM"].status
    if rom_status == "blocked_missing_data":
        assert counts["blocked_missing_data"] == 1
    else:
        assert rom_status == "verified"
        assert counts["blocked_missing_data"] == 0


def test_catalog_records_spin_modes_and_domains():
    by_name = catalog.TEMPLATES_BY_NAME
    assert by_name["TaylorT4"].spin_mode == "none"
    assert by_name["TaylorF2"].spin_mode == "aligned"
    assert by_name["SpinTaylorT4"].spin_mode == "full"
    assert by_name["IMRPhenomD"].spin_mode == "aligned"
    assert by_name["IMRPhenomPv2"].spin_mode == "full"
    assert by_name["SEOBNRv4"].spin_mode == "aligned"
    assert by_name["SEOBNRv4_ROM"].lal_data_file == "SEOBNRv4ROM_v3.0.hdf5"
    assert by_name["IMRPhenomPv2"].uses_fd
    assert by_name["SEOBNRv4"].uses_td
    assert by_name["SpinTaylorT4"].supports_precession
