# 流用元: oulipo-s-7@b2c3771 server/src/s7/services/transform_service.py
"""変換全体の流れをまとめる(TransformService)。

機能設計書「6. 段の展開」の手順1・3〜5と「7. レスポンスの組み立て」。入力文から深さ0の段を作り、
指定の深さまで展開し、打ち切りを決める。区切りの組み立ては response_builder に任せる。
"""

import threading
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Final

from deflit.domain.errors import RateLimitedError
from deflit.domain.limits import (
    DEPTH_MAX,
    DEPTH_MIN,
    TRANSFORM_MAX_CONCURRENCY,
    TRANSFORM_RETRY_AFTER_SECONDS,
    TRANSFORM_WAIT_SECONDS,
)
from deflit.domain.transform import (
    StageToken,
    StageTokens,
    TransformResult,
    Truncation,
    WordOutcome,
)
from deflit.repositories.dictionary_repository import DictionaryRepository
from deflit.services.response_builder import StageCounts, StageView, build_stages, count_first_stage
from deflit.services.stage_expander import StageExpander
from deflit.services.word_extractor import WordExtractor

_UNEXPANDED: Final = WordOutcome("unexpanded", None, None)


@dataclass(frozen=True, slots=True)
class TransformView:
    """レスポンスの区切りと集計。

    Attributes:
        stages: 深さ0から作れた最も深い段まで。
        first_stage: 深さ0→1の置き換えの集計(TransformMeta.firstStage)。
    """

    stages: tuple[StageView, ...]
    first_stage: StageCounts


class TransformService:
    """文章を変換する。"""

    def __init__(
        self,
        extractor: WordExtractor,
        expander: StageExpander,
        repository: DictionaryRepository,
        max_concurrency: int = TRANSFORM_MAX_CONCURRENCY,
        wait_seconds: float = TRANSFORM_WAIT_SECONDS,
    ) -> None:
        """変換に使う部品を受け取る。

        Args:
            extractor: 入力文の語の抽出。
            expander: 段の展開。
            repository: 変換用辞書(区切りの見出し語の表記と、辞書のバージョンに使う)。
            max_concurrency: 同時に動かす変換の数(1以上)。
            wait_seconds: 空きを待つ上限の秒数。

        Raises:
            ValueError: max_concurrency が1未満のとき(0だとすべての変換が待ち続けるため)。
        """
        if max_concurrency < 1:
            raise ValueError("max_concurrency は1以上にしてください")
        self._extractor = extractor
        self._expander = expander
        self._repository = repository
        self._wait_seconds = wait_seconds
        # ルーターは同期関数でスレッドプールから呼ばれるため、スレッドのセマフォで数を抑える
        self._slots = threading.BoundedSemaphore(max_concurrency)

    @property
    def dictionary_version(self) -> str:
        """変換用辞書のバージョン(レスポンスの meta に入れる)。"""
        return self._repository.meta().dictionary_version

    def transform(
        self,
        text: str,
        depth: int,
        excluded: frozenset[int] = frozenset(),
        sense_overrides: Mapping[int, str] | None = None,
    ) -> TransformResult:
        """文章を、深さ1から指定の深さまで段ごとに定義文に置き換える。

        Args:
            text: 入力文(検証済み)。
            depth: 深さ(1〜5)。
            excluded: 置き換えない見出し語の番号(F6)。
            sense_overrides: 見出し語の番号 → 使う語義の概念ID(F7)。

        Returns:
            変換の結果。段の文字数が上限を超えたら、作れた最も深い段までを返す。

        Raises:
            ValueError: depth が1〜5でないとき(入力の検証はAPIで行う)。
            RateLimitedError: 同時実行の空きを待つ上限を超えたとき。
        """
        if not DEPTH_MIN <= depth <= DEPTH_MAX:
            raise ValueError(f"depth は{DEPTH_MIN}〜{DEPTH_MAX}にしてください: {depth}")
        if not self._slots.acquire(timeout=self._wait_seconds):
            raise RateLimitedError(TRANSFORM_RETRY_AFTER_SECONDS)
        try:
            return self._transform(text, depth, excluded, sense_overrides or {})
        finally:
            self._slots.release()

    def view(self, result: TransformResult) -> TransformView:
        """変換の結果を、レスポンスの区切りと集計にする(機能設計書「7.」)。"""
        return TransformView(
            stages=build_stages(result, lambda lemma_id: self._repository.lemma(lemma_id).surface),
            first_stage=count_first_stage(result),
        )

    def _transform(
        self, text: str, depth: int, excluded: frozenset[int], overrides: Mapping[int, str]
    ) -> TransformResult:
        first = StageTokens(
            depth=0,
            tokens=tuple(StageToken(t, None, None) for t in self._extractor.extract(text)),
            char_count=len(text),
        )
        stages = [first]
        outcomes: list[tuple[WordOutcome, ...]] = []
        generated = 0
        truncation: Truncation | None = None
        for next_depth in range(1, depth + 1):
            expansion = self._expander.expand(stages[-1], excluded, overrides)
            generated += expansion.generated_chars
            if expansion.next_stage is None:
                truncation = Truncation(depth=next_depth, reason="stage_too_long")
                break
            outcomes.append(expansion.outcomes)
            stages.append(expansion.next_stage)
        # 返す最も深い段の語は、次の段を作っていない(手順4)
        outcomes.append(tuple(_UNEXPANDED for _ in _words(stages[-1])))
        return TransformResult(tuple(stages), tuple(outcomes), truncation, generated)


def _words(stage: StageTokens) -> list[StageToken]:
    return [t for t in stage.tokens if t.token.word is not None]
