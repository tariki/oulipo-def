"""段の展開(StageExpander)のテスト。小さな辞書(small_dictionary)と本物のSudachiを使う。

機能設計書「6. 段の展開」の手順2・3。期待する文は、wnjpn_sample.sql の定義文から手で求めた。
"""

import pytest

from deflit.adapters.sudachi_tokenizer import SudachiTokenizer
from deflit.domain.transform import ExpansionResult, StageToken, StageTokens, WordStatus
from deflit.repositories.dictionary_repository import DictionaryRepository
from deflit.services.inflector import Inflector
from deflit.services.sense_selector import SenseSelector
from deflit.services.stage_expander import StageExpander
from deflit.services.word_extractor import WordExtractor
from fixtures import lexicon as lx
from fixtures.sample_wordnet import SmallDictionary


@pytest.fixture(scope="module")
def repo(small_dictionary: SmallDictionary) -> DictionaryRepository:
    return DictionaryRepository.load(small_dictionary.path)


@pytest.fixture(scope="module")
def extractor(repo: DictionaryRepository) -> WordExtractor:
    return WordExtractor(SudachiTokenizer(), repo)


@pytest.fixture(scope="module")
def expander(repo: DictionaryRepository) -> StageExpander:
    return StageExpander(repo, SenseSelector(repo), Inflector())


def _stage(extractor: WordExtractor, text: str) -> StageTokens:
    tokens = tuple(StageToken(t, None, None) for t in extractor.extract(text))
    return StageTokens(depth=0, tokens=tokens, char_count=len(text))


def _text(result: ExpansionResult) -> str:
    assert result.next_stage is not None
    return "".join(t.token.display_surface for t in result.next_stage.tokens)


def _statuses(result: ExpansionResult) -> list[WordStatus]:
    return [o.status for o in result.outcomes]


def _expand(
    expander: StageExpander,
    extractor: WordExtractor,
    text: str,
    excluded: frozenset[int] = frozenset(),
    overrides: dict[int, str] | None = None,
) -> ExpansionResult:
    return expander.expand(_stage(extractor, text), excluded, overrides or {})


@pytest.mark.parametrize(
    ("text", "expected", "statuses"),
    [
        # 名詞は定義文をそのまま。動詞「走っ」+「た」→「進ん」+「だ」(濁りの付け替え)
        ("猫が走った。", "ネコ科の動物が速く進んだ。", ["replaced", "replaced"]),
        ("火が消えた。", "火が見えなくなった。", ["not_in_dictionary", "replaced"]),
        ("人が怒った。", "人が人を怒らせた。", ["not_in_dictionary", "replaced"]),
        # 形容詞の位置で、名詞で終わる定義文には「だ」を補う(連体は「の」)
        ("立派な人", "優れたさまの人", ["replaced", "not_in_dictionary"]),
        ("静かな夜", "音がしなくて穏やかな夜", ["replaced", "not_in_dictionary"]),
        # 過去の「だ」で終わる定義文: 連体は合わせられ、仮定は「だら」にして「ば」を除く
        (
            "話が完了する時",
            "話が全部が済んだ時",
            ["not_in_dictionary", "replaced", "not_in_dictionary"],
        ),
        ("話が完了すれば", "話が全部が済んだら", ["not_in_dictionary", "replaced"]),
        # te_ta × past は合わせられない。助詞で終わる定義文も合わせられない
        ("話が完了した", "話が完了した", ["not_in_dictionary", "cannot_inflect"]),
        ("速い車", "速い車", ["cannot_inflect", "not_in_dictionary"]),
    ],
)
def test_expands_one_stage(
    expander: StageExpander,
    extractor: WordExtractor,
    text: str,
    expected: str,
    statuses: list[WordStatus],
) -> None:
    result = _expand(expander, extractor, text)

    assert _text(result) == expected
    assert _statuses(result) == statuses
    assert result.next_stage is not None
    assert result.next_stage.depth == 1
    assert result.next_stage.char_count == len(expected) == result.generated_chars


def test_origin_and_carried_from(expander: StageExpander, extractor: WordExtractor) -> None:
    result = _expand(expander, extractor, "鳥と猫")
    assert result.next_stage is not None
    shape = [(t.token.surface, t.origin, t.carried_from) for t in result.next_stage.tokens]

    # 語には先頭から word_index を振る(鳥 = 0、猫 = 1)。テキストは何も持たない
    assert shape == [
        ("鳥", None, 0),
        ("と", None, None),
        ("ネコ", 1, None),
        ("科", 1, None),
        ("の", 1, None),
        ("動物", 1, None),
    ]


def test_replaced_outcome_has_synset_and_representative_lemma(
    expander: StageExpander, extractor: WordExtractor
) -> None:
    result = _expand(expander, extractor, "猫")
    (outcome,) = result.outcomes
    assert (outcome.synset_id, outcome.representative_lemma) == (lx.CAT, "ネコ")


def test_excluded_lemma_is_carried(
    expander: StageExpander, extractor: WordExtractor, repo: DictionaryRepository
) -> None:
    cat = repo.find_lemma_id("猫", "n")
    assert cat is not None

    result = _expand(expander, extractor, "猫が走った。", excluded=frozenset({cat}))

    assert _text(result) == "猫が速く進んだ。"
    assert _statuses(result) == ["excluded", "replaced"]


def test_sense_override(
    expander: StageExpander, extractor: WordExtractor, repo: DictionaryRepository
) -> None:
    cat = repo.find_lemma_id("猫", "n")
    assert cat is not None

    result = _expand(expander, extractor, "猫", overrides={cat: lx.CAT_BEAST})

    assert _text(result) == "小さな獣"
    assert result.outcomes[0].synset_id == lx.CAT_BEAST


def test_override_to_empty_definition_keeps_word(
    expander: StageExpander, extractor: WordExtractor, repo: DictionaryRepository
) -> None:
    # 定義文が空の語義は自動では選ばれず、上書きで選んでも差し込むものが無いため置き換えない
    mystery = repo.find_lemma_id("謎", "n")
    assert mystery is not None

    result = _expand(expander, extractor, "謎だ", overrides={mystery: lx.MYSTERY_EMPTY})

    assert _text(result) == "謎だ"
    assert _statuses(result) == ["no_usable_sense"]


class _NoSense(SenseSelector):
    def select(self, lemma_id: int, override: str | None = None) -> str | None:
        return None


def test_no_usable_sense(repo: DictionaryRepository, extractor: WordExtractor) -> None:
    expander = StageExpander(repo, _NoSense(repo), Inflector())

    result = _expand(expander, extractor, "猫")

    assert _text(result) == "猫"
    assert _statuses(result) == ["no_usable_sense"]


def test_stops_when_stage_is_too_long(repo: DictionaryRepository, extractor: WordExtractor) -> None:
    # Given: 1段の上限を10文字にする(「ネコ科の動物が速く進んだ。」は13文字)
    expander = StageExpander(repo, SenseSelector(repo), Inflector(), max_stage_chars=10)

    result = _expand(expander, extractor, "猫が走った。")

    assert result.next_stage is None
    assert result.generated_chars > 10
    assert result.generated_chars < len("ネコ科の動物が速く進んだ。")  # 超えた時点でやめる


def test_definitions_words_can_be_expanded_again(
    expander: StageExpander, extractor: WordExtractor
) -> None:
    # 深さ1の「ネコ科の動物」の「ネコ」「動物」も、深さ2で置き換えられる
    first = _expand(expander, extractor, "猫")
    assert first.next_stage is not None

    second = expander.expand(first.next_stage, frozenset(), {})

    assert second.next_stage is not None
    assert second.next_stage.depth == 2
    assert second.outcomes[0].status == "replaced"


# --- 名詞の位置に入った末尾の動詞(機能設計書「3. 名詞の置き換え」) ---


@pytest.mark.parametrize(
    ("text", "expected_text", "form"),
    [
        ("走者たち", "速く走るたち", "attributive"),  # 直後が接尾辞なら連体形
        ("走者が来た", "速く走るが来た", "terminal"),
        ("走者", "速く走る", "terminal"),  # 段の最後
    ],
)
def test_verb_ending_in_noun_slot_gets_form(
    expander: StageExpander, extractor: WordExtractor, text: str, expected_text: str, form: str
) -> None:
    result = _expand(expander, extractor, text)

    assert _text(result) == expected_text
    assert result.next_stage is not None
    run = next(t.token for t in result.next_stage.tokens if t.token.surface == "走る")
    assert run.word is not None
    assert run.word.form == form


def test_verb_ending_in_noun_slot_can_be_replaced_again(
    expander: StageExpander, extractor: WordExtractor
) -> None:
    first = _expand(expander, extractor, "走者たち")
    assert first.next_stage is not None

    second = expander.expand(first.next_stage, frozenset(), {})

    # 語は「速く」「走る」の順。「走る」(連体形)は、次の段で「速く進む」に置き換わる
    # (form が無いと cannot_inflect になる)。「速く」は定義文が助詞で終わるため合わせられない
    assert [o.status for o in second.outcomes] == ["cannot_inflect", "replaced"]
    assert second.next_stage is not None
    assert "".join(t.token.display_surface for t in second.next_stage.tokens).endswith("進むたち")


# --- 付け替え・除く・語が続く場合 ---


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("猫物", "ネコ科の動物形のある物"),  # 名詞が続く(後ろの語は付け替えない)
        (
            "話が完了すれば、猫",
            "話が全部が済んだら、ネコ科の動物",
        ),  # 「ば」を除いた後のテキストは残る
        ("美しくて", "見て心地よくて"),  # 元の語が形容詞なら、後ろの「て」を除く
        ("静かで、猫", "音がしなくて穏やかで、ネコ科の動物"),
    ],
)
def test_next_token_handling(
    expander: StageExpander, extractor: WordExtractor, text: str, expected: str
) -> None:
    assert _text(_expand(expander, extractor, text)) == expected


def test_char_count_includes_copula(expander: StageExpander, extractor: WordExtractor) -> None:
    result = _expand(expander, extractor, "静かな夜")
    assert result.next_stage is not None
    assert result.next_stage.char_count == len("音がしなくて穏やかな夜")


def test_stage_of_exactly_max_chars_is_made(
    repo: DictionaryRepository, extractor: WordExtractor
) -> None:
    # 「ネコ科の動物が速く進んだ。」は13文字。ちょうど上限は作り、1文字でも超えたら作らない
    exact = StageExpander(repo, SenseSelector(repo), Inflector(), max_stage_chars=13)
    under = StageExpander(repo, SenseSelector(repo), Inflector(), max_stage_chars=12)

    made = _expand(exact, extractor, "猫が走った。")
    stopped = _expand(under, extractor, "猫が走った。")

    assert made.next_stage is not None
    assert made.next_stage.char_count == 13
    assert stopped.next_stage is None
    assert stopped.generated_chars == 13
