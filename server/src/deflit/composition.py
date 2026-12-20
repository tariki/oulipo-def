"""変換処理の部品を組み立てる。

app.py・辞書ビルダーの品質の報告・tools/analysis/ の計測スクリプトが同じ組み立てを使い、同時実行数や
辞書のバージョンの渡し方がずれないようにする(docs/repository-structure.md「composition.py」)。
api/・config.py には依存しない(パスなどは引数で受け取る)。
"""

from pathlib import Path

from deflit.adapters.sudachi_tokenizer import SudachiTokenizer
from deflit.domain.limits import TRANSFORM_MAX_CONCURRENCY
from deflit.repositories.dictionary_repository import DictionaryRepository
from deflit.services.inflector import Inflector
from deflit.services.sense_selector import SenseSelector
from deflit.services.stage_expander import StageExpander
from deflit.services.transform_service import TransformService
from deflit.services.word_extractor import WordExtractor


def build_transform_service(
    dictionary_path: Path, max_concurrency: int = TRANSFORM_MAX_CONCURRENCY
) -> TransformService:
    """変換用辞書を読み込み、変換処理を組み立てる。

    Args:
        dictionary_path: 変換用辞書(deflit-dict.sqlite)のパス。
        max_concurrency: 変換の同時実行の数。

    Returns:
        変換処理。

    Raises:
        FileNotFoundError: 変換用辞書が無いとき。
        DictionaryIntegrityError: 変換用辞書の形式の版・メタ情報・件数が合わないとき。
    """
    repository = DictionaryRepository.load(dictionary_path)
    extractor = WordExtractor(SudachiTokenizer(), repository)
    expander = StageExpander(repository, SenseSelector(repository), Inflector())
    return TransformService(extractor, expander, repository, max_concurrency=max_concurrency)
