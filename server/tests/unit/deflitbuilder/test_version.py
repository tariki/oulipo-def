import re
from datetime import date

from deflitbuilder.version import BUILT_AT, DICTIONARY_VERSION


def test_dictionary_version_has_year_month_patch_format() -> None:
    assert re.fullmatch(r"\d{4}\.(0[1-9]|1[0-2])\.\d+", DICTIONARY_VERSION)


def test_built_at_is_iso_date_in_version_month() -> None:
    # Given: バージョンの年月と、BUILT_AT の日付
    year, month, _patch = DICTIONARY_VERSION.split(".")
    built_at = date.fromisoformat(BUILT_AT)

    # Then: 同じ年月(バージョンを決めた日が BUILT_AT のため)
    assert (built_at.year, built_at.month) == (int(year), int(month))
