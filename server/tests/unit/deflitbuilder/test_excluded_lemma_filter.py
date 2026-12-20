# 流用元: oulipo-s-7@b2c3771 server/tests/unit/s7builder/test_lemma_filter.py
from pathlib import Path

import pytest

from deflitbuilder.errors import BuildError
from deflitbuilder.excluded_lemma_filter import find_unselectable, read_excluded_lemmas
from fixtures.sample_wordnet import SAMPLE_EXCLUDED

REPO_LIST = Path(__file__).resolve().parents[4] / "data" / "excluded-lemmas.txt"


def test_read_excluded_lemmas_ignores_comments_and_blank_lines(tmp_path: Path) -> None:
    # Given
    path = tmp_path / "excluded.txt"
    path.write_text("# 見出し\n\n  語A  \n語B # 理由\n語A\n", encoding="utf-8")

    # When
    words = read_excluded_lemmas(path)

    # Then
    assert words == {"語A", "語B"}


def test_read_excluded_lemmas_ignores_bom(tmp_path: Path) -> None:
    path = tmp_path / "excluded.txt"
    path.write_text("禁止語\n", encoding="utf-8-sig")
    assert read_excluded_lemmas(path) == {"禁止語"}


def test_read_sample_list(tmp_path: Path) -> None:
    path = tmp_path / "excluded.txt"
    path.write_text(SAMPLE_EXCLUDED, encoding="utf-8")
    assert read_excluded_lemmas(path) == {"禁止語", "存在しない語"}


def test_repository_list_has_words() -> None:
    # data/excluded-lemmas.txt(暫定版)が、ビルドを通せる形であること
    assert len(read_excluded_lemmas(REPO_LIST)) > 0


def test_read_excluded_lemmas_missing_file_fails(tmp_path: Path) -> None:
    with pytest.raises(BuildError, match="ありません"):
        read_excluded_lemmas(tmp_path / "missing.txt")


@pytest.mark.parametrize("content", ["", "\n\n", "# コメントだけ\n   # これも\n"])
def test_read_excluded_lemmas_without_words_fails(tmp_path: Path, content: str) -> None:
    # Given
    path = tmp_path / "excluded.txt"
    path.write_text(content, encoding="utf-8")

    # When / Then
    with pytest.raises(BuildError, match="語がありません"):
        read_excluded_lemmas(path)


def test_find_unselectable_matches_substrings_and_empty_definitions() -> None:
    # Given
    definitions = {
        "1-n": "禁止語を叫ぶ",  # 語の一部として含む
        "2-n": "ふつうの文",
        "3-n": "",  # 括弧書きを除いて空になった定義文
        "4-n": "語B",  # 定義文全体がリストの語
        "5-n": "禁止",  # リストの語の一部だけでは外さない
    }

    # When
    unselectable = find_unselectable(definitions, frozenset({"禁止語", "語B"}))

    # Then
    assert unselectable == {"1-n", "3-n", "4-n"}
