"""定義文の末尾の種類(機能設計書「4.」ステップ2・「5.」)を、本物のSudachiで確かめる。

EndingClass は Sudachi の品詞と活用型の名前で決まるため、FakeTokenizer ではなく本物を使う。
"""

import pytest

from deflit.adapters.sudachi_tokenizer import SudachiTokenizer
from deflit.domain.dictionary import EndingClass
from deflit.domain.token import WordPos
from deflit.services.word_extractor import WordExtractor
from deflitbuilder.definition_analyzer import AnalyzedDefinition, DefinitionAnalyzer
from fixtures.lemma_index import MapLemmaIndex

pytestmark = pytest.mark.sudachi

LEXICON: tuple[tuple[str, WordPos], ...] = (
    ("消える", "v"),
    ("減少", "v"),
    ("這い出す", "v"),
    ("怒る", "v"),
    ("書く", "v"),
    ("済む", "v"),
    ("見える", "v"),
    ("来る", "v"),
    ("美しい", "a"),
    ("穏やか", "a"),
    ("立派", "a"),
    ("動物", "n"),
    ("文字", "n"),
)


@pytest.fixture(scope="module")
def analyzer() -> DefinitionAnalyzer:
    return DefinitionAnalyzer(WordExtractor(SudachiTokenizer(), MapLemmaIndex(LEXICON)))


def _surfaces(analyzed: AnalyzedDefinition) -> list[str]:
    return [token.surface for token in analyzed.body]


# 定義文 → (末尾の表記(辞書形), 末尾の種類, 五段の行, 末尾が語か)
EndingShape = tuple[str, EndingClass, str | None, bool]
CASES: list[tuple[str, EndingShape]] = [
    ("急速に減少し、消える。", ("消える", "ichidan", None, True)),
    ("穴から這い出す", ("這い出す", "godan", "サ", True)),  # 複合動詞の語全体
    ("急速に減少する", ("減少する", "sahen", None, True)),  # サ変動詞の語全体
    ("手紙を書く", ("書く", "godan", "カ", True)),
    ("こちらへ来る", ("来る", "kahen", None, False)),  # 「来る」は非自立可能(語の候補にしない)
    ("見て美しい", ("美しい", "adjective", None, True)),
    ("音がしなくて穏やかだ", ("穏やか", "copula", None, True)),  # 形状詞 + 「だ」の語全体
    ("人を怒らせる", ("せる", "ichidan", None, False)),  # 助動詞だけが末尾
    ("人に書かれる", ("れる", "ichidan", None, False)),
    ("姿が見えない", ("ない", "adjective", None, False)),
    # 濁った「だ」の辞書形は「だ」。判定詞の「だ」とは活用型(助動詞-タ)で区別する
    ("全部が済んだ", ("だ", "past", None, False)),
    ("生きて動く動物", ("動物", "nominal", None, True)),
    ("立派なさま", ("さま", "nominal", None, True)),  # 辞書に無い名詞の候補
    ("速く行くために", ("に", "other", None, False)),
    ("ゆっくりです", ("です", "other", None, False)),
    ("印刷で使われる星形の文字＊", ("＊", "other", None, False)),
    # 接尾辞(本物の定義文で約4,000件)
    ("自然を研究する物理学者", ("者", "nominal", None, False)),
    ("影響されやすい", ("やすい", "adjective", None, False)),
    ("春めく", ("めく", "godan", "カ", False)),
    # 形状詞の後ろの「だ」の系列と、判定詞の「だ」
    ("とても穏やかに", ("穏やか", "copula", None, True)),
    ("とても穏やかで", ("穏やか", "copula", None, True)),
    ("急に消えるように", ("だ", "copula", None, False)),  # 「ように」の「に」は判定詞の「だ」
    ("とても穏やかである", ("ある", "godan", "ラ", False)),  # 「ある」は非自立可能
    ("ゆっくり消えます", ("ます", "other", None, False)),
    ("技術が欠如している、", ("いる", "ichidan", None, False)),  # 末尾の読点を除く
    ("それを使っていた", ("た", "past", None, False)),
]


@pytest.mark.parametrize(("text", "expected"), CASES)
def test_ending_class_with_real_sudachi(
    analyzer: DefinitionAnalyzer, text: str, expected: EndingShape
) -> None:
    ending = analyzer.analyze(text).ending

    assert ending is not None
    actual = (ending.token.surface, ending.ending_class, ending.godan_row, ending.token.is_word)
    assert actual == expected


def test_verb_before_auxiliary_stays_in_body_as_word(analyzer: DefinitionAnalyzer) -> None:
    analyzed = analyzer.analyze("人を怒らせる")

    last = analyzed.body[-1]
    assert last.surface == "怒ら"
    assert last.word is not None
    assert last.word.form == "passive_causative"  # 直後の「せる」で決まる(入力文と同じ)


def test_past_ending_keeps_preceding_verb_in_body(analyzer: DefinitionAnalyzer) -> None:
    analyzed = analyzer.analyze("全部が済んだ")

    assert _surfaces(analyzed) == ["全部", "が", "済ん"]
    assert analyzed.body[-1].word is not None
    assert analyzed.body[-1].word.form == "te_ta"


def test_adjectival_noun_ending_keeps_copula_in_dictionary_form(
    analyzer: DefinitionAnalyzer,
) -> None:
    analyzed = analyzer.analyze("とても立派な")

    assert analyzed.ending is not None
    word = analyzed.ending.token.word
    assert word is not None
    assert word.copula is not None
    assert (analyzed.ending.token.surface, word.copula.surface) == ("立派", "だ")
    assert word.form is None


def test_word_endings_have_no_form(analyzer: DefinitionAnalyzer) -> None:
    for text in ["急速に減少する", "穴から這い出す", "見て美しい", "音がしなくて穏やかだ"]:
        ending = analyzer.analyze(text).ending
        assert ending is not None
        assert ending.token.word is not None
        assert ending.token.word.form is None, text


def test_auxiliary_ending_rebuilds_analysis_except_surface(analyzer: DefinitionAnalyzer) -> None:
    # Given: 末尾の「た」の前に「使っ」「て」「い」が残る
    analyzed = analyzer.analyze("それを使っていた")

    # Then: 末尾の Token の表記だけが辞書形になり、それ以外は解析結果と同じ
    assert _surfaces(analyzed) == ["それ", "を", "使っ", "て", "い"]
    assert analyzed.ending is not None
    assert analyzed.ending.token.morph.conj_type == "助動詞-タ"
