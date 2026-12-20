"""テスト全体で使うフィクスチャ。

小さな変換用辞書(wnjpn_sample.sql から作る)を、セッションごとに1回ビルドする
(docs/development-guidelines.md「テスト用の辞書とモック」)。定義文の解析には本物のSudachiを使う。
"""

import pytest

from deflit.adapters.sudachi_tokenizer import SudachiTokenizer
from deflitbuilder.dictionary_builder import DictionaryBuilder
from fixtures.sample_wordnet import SmallDictionary, write_sample_inputs

SAMPLE_LICENSE = "テスト用のライセンス文"
SAMPLE_SUDACHIDICT_VERSION = "core-test"


@pytest.fixture(scope="session")
def small_dictionary(tmp_path_factory: pytest.TempPathFactory) -> SmallDictionary:
    """wnjpn_sample.sql から作った小さな変換用辞書。"""
    work = tmp_path_factory.mktemp("small-dictionary")
    wordnet, excluded = write_sample_inputs(work)
    output = work / "deflit-dict.sqlite"
    builder = DictionaryBuilder(SudachiTokenizer(), SAMPLE_SUDACHIDICT_VERSION, SAMPLE_LICENSE)
    report = builder.build(wordnet, excluded, output)
    return SmallDictionary(path=output, report=report)
