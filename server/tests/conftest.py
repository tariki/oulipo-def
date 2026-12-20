"""テスト全体で使うフィクスチャ。

小さな変換用辞書(wnjpn_sample.sql から作る)を、セッションごとに1回ビルドする
(docs/development-guidelines.md「テスト用の辞書とモック」)。定義文の解析には本物のSudachiを使う。
"""

from typing import Final

import pytest

from deflit.adapters.sudachi_tokenizer import SudachiTokenizer
from deflit.composition import build_transform_service
from deflit.services.transform_service import TransformService
from deflitbuilder.__main__ import REPO_ROOT
from deflitbuilder.dictionary_builder import DictionaryBuilder
from fixtures.sample_wordnet import SmallDictionary, write_sample_inputs

SAMPLE_LICENSE = "テスト用のライセンス文"
SAMPLE_SUDACHIDICT_VERSION = "core-test"
# 本物の変換用辞書(スナップショットと性能のテストで使う。scripts/build-dictionary.sh で作る)
REAL_DICTIONARY: Final = REPO_ROOT / "data" / "build" / "deflit-dict.sqlite"


def pytest_addoption(parser: pytest.Parser) -> None:
    """スナップショットの期待値を作り直すオプション(S+7と同じ)。"""
    parser.addoption(
        "--update-snapshots",
        action="store_true",
        default=False,
        help="スナップショットテストの期待値を書き直す(tests/snapshot/expected/)",
    )


@pytest.fixture(scope="session")
def small_dictionary(tmp_path_factory: pytest.TempPathFactory) -> SmallDictionary:
    """wnjpn_sample.sql から作った小さな変換用辞書。"""
    work = tmp_path_factory.mktemp("small-dictionary")
    wordnet, excluded = write_sample_inputs(work)
    output = work / "deflit-dict.sqlite"
    builder = DictionaryBuilder(SudachiTokenizer(), SAMPLE_SUDACHIDICT_VERSION, SAMPLE_LICENSE)
    report = builder.build(wordnet, excluded, output)
    return SmallDictionary(path=output, report=report)


@pytest.fixture(scope="session")
def real_service() -> TransformService:
    """本物の変換用辞書で組み立てた変換処理(マーカー snapshot・performance のテスト用)。"""
    if not REAL_DICTIONARY.is_file():
        pytest.fail(
            f"本物の変換用辞書がありません: {REAL_DICTIONARY}"
            "(scripts/fetch-wordnet.sh と scripts/build-dictionary.sh で作ってください)"
        )
    return build_transform_service(REAL_DICTIONARY)
