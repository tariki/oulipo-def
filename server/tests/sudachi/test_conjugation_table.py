"""活用表で作った語形を本物のSudachiで解析し、表の活用形の名前と同じになることを確かめる。

PRDのリスク10(活用の規則がSudachiの名前に依存する)。SudachiDict を上げるときは、このテストを通す。
"""

from collections.abc import Iterator

import pytest

from deflit.adapters.sudachi_tokenizer import SudachiTokenizer
from deflit.domain.dictionary import EndingClass
from deflit.domain.text import Morpheme
from deflit.services.conjugation_table import COPULA_NI, Conjugated, Slot, conjugate

pytestmark = pytest.mark.sudachi

# 欄ごとの、後ろに付ける語(Sudachiが想定の活用形と解析する文脈)
VERB_CONTEXT: dict[Slot, str] = {
    "terminal": "。",
    "attributive": "こと",
    "renyo": "ます",
    "onbin": "た",
    "mizen": "ない",
    "mizen_passive": "れる",
    "mizen_nu": "ぬ",
    "conditional": "ば",
    "volitional": "。",
}
# (末尾の種類, 辞書形, 五段の行, 前に置く語, 活用型)
WORDS: list[tuple[EndingClass, str, str | None, str, str]] = [
    ("godan", "書く", "カ", "手紙を", "五段-カ行"),
    ("godan", "泳ぐ", "ガ", "川で", "五段-ガ行"),
    ("godan", "話す", "サ", "人と", "五段-サ行"),
    ("godan", "待つ", "タ", "人を", "五段-タ行"),
    ("godan", "死ぬ", "ナ", "人が", "五段-ナ行"),
    ("godan", "飛ぶ", "バ", "鳥が", "五段-バ行"),
    ("godan", "読む", "マ", "本を", "五段-マ行"),
    ("godan", "走る", "ラ", "道を", "五段-ラ行"),
    ("godan", "言う", "ワア", "人に", "五段-ワア行"),
    ("godan", "行く", "カ", "町へ", "五段-カ行"),
    ("ichidan", "消える", None, "火が", "下一段-ア行"),
    ("ichidan", "見る", None, "空を", "上一段-マ行"),
    ("sahen", "減少する", None, "急速に", "サ行変格"),
    ("kahen", "来る", None, "家に", "カ行変格"),
    ("kahen", "くる", None, "家に", "カ行変格"),
    # 一段と同じ活用の助動詞(機能設計書「Sudachiの名前との対応」)
    ("ichidan", "せる", None, "手紙を書か", "下一段-サ行"),
    ("ichidan", "れる", None, "手紙を書か", "助動詞-レル"),
]
# 受け身・使役の後ろに、さらに受け身を付けると不自然な文になる組(Sudachiの解析が定まらない)
SKIP: set[tuple[str, Slot]] = {("れる", "mizen_passive"), ("れる", "volitional")}


def _morpheme_ending_at(morphemes: list[Morpheme], end: int) -> Morpheme:
    position = 0
    for m in morphemes:
        position += len(m.surface)
        if position == end:
            return m
    raise AssertionError(end)


def _cases() -> Iterator[tuple[str, str, int, str, str]]:
    """(id, 文, 語形の終わりの位置, 想定の活用形, 想定の活用型)。"""
    for ending_class, surface, row, prefix, conj_type in WORDS:
        for slot, context in VERB_CONTEXT.items():
            if ending_class in {"ichidan", "kahen"}:
                context = {"mizen_passive": "られる"}.get(slot, context)
            if slot == "onbin" and ending_class == "godan":
                context = "だ" if row in {"ガ", "ナ", "バ", "マ"} else "た"
            if (slot == "mizen_nu" and ending_class != "sahen") or (surface, slot) in SKIP:
                continue  # 「ぬ」の前が mizen と違うのはサ変だけ
            conjugated = conjugate(ending_class, surface, row, slot)
            assert conjugated is not None
            text = prefix + conjugated.surface + context
            yield (
                f"{surface}-{slot}",
                text,
                len(prefix) + len(conjugated.surface),
                conjugated.conj_form,
                conj_type,
            )


@pytest.fixture(scope="module")
def tokenizer() -> SudachiTokenizer:
    return SudachiTokenizer()


@pytest.mark.parametrize(
    ("text", "end", "conj_form", "conj_type"),
    [c[1:] for c in _cases()],
    ids=[c[0] for c in _cases()],
)
def test_verb_forms_match_sudachi(
    tokenizer: SudachiTokenizer, text: str, end: int, conj_form: str, conj_type: str
) -> None:
    m = _morpheme_ending_at(tokenizer.tokenize(text), end)
    assert (m.conj_type, m.conj_form) == (conj_type, conj_form), text


def _check(
    tokenizer: SudachiTokenizer, prefix: str, c: Conjugated | None, context: str
) -> tuple[str, str]:
    assert c is not None
    m = _morpheme_ending_at(
        tokenizer.tokenize(prefix + c.surface + context), len(prefix + c.surface)
    )
    assert m.conj_form == c.conj_form, prefix + c.surface + context
    return m.pos1, m.conj_type


@pytest.mark.parametrize(
    ("slot", "context"),
    [
        ("terminal", "。"),
        ("attributive", "花"),
        ("renyo", "ない"),
        ("onbin", "た"),
        ("conditional", "ば"),
    ],
)
@pytest.mark.parametrize("surface", ["美しい", "いい"])
def test_adjective_forms_match_sudachi(
    tokenizer: SudachiTokenizer, surface: str, slot: Slot, context: str
) -> None:
    pos1, conj_type = _check(
        tokenizer, "とても", conjugate("adjective", surface, None, slot), context
    )
    assert (pos1, conj_type) == ("形容詞", "形容詞")


@pytest.mark.parametrize(
    ("surface", "prefix", "slot", "context"),
    [
        ("た", "火が消え", "terminal", "。"),
        ("た", "火が消え", "attributive", "家"),
        ("た", "火が消え", "conditional", "、"),
        ("だ", "本を読ん", "terminal", "。"),
        ("だ", "本を読ん", "conditional", "、"),
    ],
)
def test_past_forms_match_sudachi(
    tokenizer: SudachiTokenizer, surface: str, prefix: str, slot: Slot, context: str
) -> None:
    _pos1, conj_type = _check(tokenizer, prefix, conjugate("past", surface, None, slot), context)
    assert conj_type == "助動詞-タ"


@pytest.mark.parametrize(
    ("slot", "context"),
    [
        ("terminal", "。"),
        ("attributive", "人"),
        ("renyo", "、"),
        ("onbin", "た"),
        ("conditional", "ば"),
    ],
)
def test_copula_forms_match_sudachi(tokenizer: SudachiTokenizer, slot: Slot, context: str) -> None:
    _pos1, conj_type = _check(
        tokenizer, "とても静か", conjugate("copula", "だ", None, slot), context
    )
    assert conj_type == "助動詞-ダ"


def test_copula_ni_matches_sudachi(tokenizer: SudachiTokenizer) -> None:
    _pos1, conj_type = _check(tokenizer, "とても静か", COPULA_NI, "育つ")
    assert conj_type == "助動詞-ダ"
