"""変換処理の部品を組み立てる。

app.py・辞書ビルダーの品質の報告・tools/analysis/ の計測スクリプトが同じ組み立てを使い、同時実行数や
辞書のバージョンの渡し方がずれないようにする(docs/repository-structure.md「composition.py」)。
api/・config.py には依存しない(パスなどは引数で受け取る)。
"""

from dataclasses import dataclass
from pathlib import Path

from deflit.adapters.sudachi_tokenizer import SudachiTokenizer
from deflit.domain.limits import TRANSFORM_MAX_CONCURRENCY
from deflit.repositories.dictionary_repository import DictionaryRepository
from deflit.services.inflector import Inflector
from deflit.services.request_resolver import RequestResolver
from deflit.services.sense_selector import SenseSelector
from deflit.services.sense_service import SenseService
from deflit.services.stage_expander import StageExpander
from deflit.services.transform_service import TransformService
from deflit.services.word_extractor import WordExtractor


@dataclass(frozen=True, slots=True)
class AppServices:
    """Web API が使う、変換用辞書を共有するサービス(app.py が組み立てる)。"""

    transform: TransformService
    resolver: RequestResolver
    senses: SenseService


def build_app_services(
    dictionary_path: Path, max_concurrency: int = TRANSFORM_MAX_CONCURRENCY
) -> AppServices:
    """変換用辞書を1回だけ読み込み、変換処理・見出し語の指定の解決・語義の一覧を組み立てる。

    Args:
        dictionary_path: 変換用辞書(deflit-dict.sqlite)のパス。
        max_concurrency: 変換の同時実行の数。

    Returns:
        変換処理、見出し語の指定の解決([P1] F6・F7)、語義の一覧([P1] F7)。

    Raises:
        FileNotFoundError: 変換用辞書が無いとき。
        DictionaryIntegrityError: 変換用辞書の形式の版・メタ情報・件数が合わないとき。
    """
    repository = DictionaryRepository.load(dictionary_path)
    return AppServices(
        transform=_build_transform(repository, max_concurrency),
        resolver=RequestResolver(repository),
        senses=SenseService(repository),
    )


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
    return _build_transform(DictionaryRepository.load(dictionary_path), max_concurrency)


def _build_transform(repository: DictionaryRepository, max_concurrency: int) -> TransformService:
    extractor = WordExtractor(SudachiTokenizer(), repository)
    expander = StageExpander(repository, SenseSelector(repository), Inflector())
    return TransformService(extractor, expander, repository, max_concurrency=max_concurrency)
