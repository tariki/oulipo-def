"""標準の文章(data/standard-texts/)の検査。辞書を使わないため、ふだんのテストで動かす。"""

from deflit.domain.limits import MAX_CHARS
from deflitbuilder.__main__ import REPO_ROOT
from deflitbuilder.quality_report import list_standard_texts

TEXTS = list_standard_texts(REPO_ROOT / "data" / "standard-texts")


def test_three_standard_texts_exist() -> None:
    # ファイルを消したことに気付けるように
    assert [name for name, _ in TEXTS] == ["chumon", "rashomon", "wagahai"]


def test_standard_texts_fit_input_limit_and_end_with_sentence() -> None:
    for name, text in TEXTS:
        assert 0 < len(text) <= MAX_CHARS, name
        assert text.endswith("。"), name  # 最後の文の切れ目まで
