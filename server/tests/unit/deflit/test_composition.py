"""変換処理の組み立て(composition)のテスト。振る舞いは test_transform_service.py で確かめる。"""

from pathlib import Path

import pytest

from deflit.composition import build_transform_service
from fixtures.sample_wordnet import SmallDictionary


def test_builds_service_from_dictionary(small_dictionary: SmallDictionary) -> None:
    service = build_transform_service(small_dictionary.path, max_concurrency=1)

    result = service.transform("猫", 1)

    assert result.outcomes[0][0].status == "replaced"


def test_missing_dictionary(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        build_transform_service(tmp_path / "missing.sqlite")
