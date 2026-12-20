# 流用元: oulipo-s-7@b2c3771 server/tests/unit/s7/services/test_transform_service.py
"""変換全体(TransformService)のテスト。小さな辞書(small_dictionary)と本物のSudachiを使う。

段の対応の性質(docs/development-guidelines.md「6. 段の対応を壊さない」)も、ここで確かめる。
"""

import threading
import time
from collections.abc import Mapping

import pytest

from deflit.adapters.sudachi_tokenizer import SudachiTokenizer
from deflit.composition import build_transform_service
from deflit.domain.errors import RateLimitedError
from deflit.domain.transform import ExpansionResult, StageTokens, TransformResult
from deflit.repositories.dictionary_repository import DictionaryRepository
from deflit.services.inflector import Inflector
from deflit.services.response_builder import TextSegment, WordSegment
from deflit.services.sense_selector import SenseSelector
from deflit.services.stage_expander import StageExpander
from deflit.services.transform_service import TransformService, TransformView
from deflit.services.word_extractor import WordExtractor
from fixtures.sample_wordnet import SmallDictionary

TEXTS = [
    "猫が走った。",
    "犬と猫は図書館で関与した。",
    "立派な動物が静かに消えた。\n美しい物を見て、人が怒った。",
    "鳥が速い車に乗る。",
    "話が完了すれば、謎が消えるように隠れる。",
    # 付け替え・除くが多い文、語が続く文、段の最後が語の文
    "美しくて立派だ。静かで、早くない走者たち",
    "猫物犬が走って消えれば、美しくない",
    "走者",
]


@pytest.fixture(scope="module")
def service(small_dictionary: SmallDictionary) -> TransformService:
    return build_transform_service(small_dictionary.path)


@pytest.fixture(scope="module")
def repo(small_dictionary: SmallDictionary) -> DictionaryRepository:
    return DictionaryRepository.load(small_dictionary.path)


@pytest.fixture(scope="module")
def extractor(repo: DictionaryRepository) -> WordExtractor:
    return WordExtractor(SudachiTokenizer(), repo)


def _service(
    repo: DictionaryRepository,
    extractor: WordExtractor,
    expander: StageExpander | None = None,
    **kwargs: float,
) -> TransformService:
    """部品を差し替えた変換処理(上限・同時実行・待ちを変えるテスト用)。"""
    expander = expander or StageExpander(repo, SenseSelector(repo), Inflector())
    return TransformService(extractor, expander, repo, **kwargs)  # type: ignore[arg-type]


def _view(service: TransformService, text: str, depth: int) -> TransformView:
    return service.view(service.transform(text, depth))


@pytest.mark.parametrize("depth", [1, 2, 3, 4, 5])
def test_makes_every_stage_up_to_depth(service: TransformService, depth: int) -> None:
    result = service.transform("猫が走った。", depth)

    assert [s.depth for s in result.stages] == list(range(depth + 1))
    assert len(result.outcomes) == depth + 1
    assert result.truncation is None
    # 最も深い段の語は、次の段を作っていない
    assert {o.status for o in result.outcomes[-1]} == {"unexpanded"}
    assert result.generated_chars == sum(s.char_count for s in result.stages[1:])


def test_first_stage_text(service: TransformService) -> None:
    view = _view(service, "猫が走った。", 1)

    assert [s.text for s in view.stages] == ["猫が走った。", "ネコ科の動物が速く進んだ。"]
    assert view.first_stage.word_count == 2
    assert view.first_stage.replaced_count == 2
    assert view.first_stage.inflectable_count == 1


@pytest.mark.parametrize("text", TEXTS)
def test_stage_correspondence_properties(service: TransformService, text: str) -> None:
    """段の対応の性質(開発ガイドライン「6.」)を、深さ5のすべての段で確かめる。"""
    result = service.transform(text, 5)
    view = service.view(result)

    assert view.stages[0].text == text
    previous_word_count: int | None = None
    for stage, outcomes in zip(view.stages, result.outcomes, strict=True):
        # 区切りの text をつなげると段の text になり、文字数はコードポイント数
        assert "".join(s.text for s in stage.segments) == stage.text
        assert stage.char_count == len(stage.text)
        assert all(s.text for s in stage.segments)
        words = [s for s in stage.segments if isinstance(s, WordSegment)]
        assert [w.word_index for w in words] == list(range(len(words)))
        assert len(words) == len(outcomes)
        for segment in stage.segments:
            origin = segment.origin
            carried = segment.carried_from if isinstance(segment, WordSegment) else None
            if previous_word_count is None:
                assert (origin, carried) == (None, None)  # 深さ0はどちらも持たない
                continue
            for ref in (origin, carried):
                assert ref is None or 0 <= ref < previous_word_count
            if isinstance(segment, WordSegment):
                assert (origin is None) != (carried is None)  # どちらか一方だけ
        _assert_same_origin_is_contiguous(stage.segments)
        previous_word_count = len(words)


def _assert_same_origin_is_contiguous(segments: tuple[TextSegment | WordSegment, ...]) -> None:
    seen: set[int] = set()
    last: int | None = None
    for segment in segments:
        origin = segment.origin
        if origin is not None and origin != last:
            assert origin not in seen, "同じ origin の区切りが途中で切れている"
            seen.add(origin)
        last = origin


def test_is_deterministic(service: TransformService) -> None:
    first = _view(service, TEXTS[2], 5)
    second = _view(service, TEXTS[2], 5)
    assert first == second


def test_truncates_when_stage_is_too_long(
    repo: DictionaryRepository, extractor: WordExtractor
) -> None:
    # Given: 1段の上限を20文字にする
    expander = StageExpander(repo, SenseSelector(repo), Inflector(), max_stage_chars=20)
    service = _service(repo, extractor, expander)

    result = service.transform("猫が走った。", 5)  # 深さ1は13文字、深さ2で20文字を超える

    assert result.truncation is not None
    assert (result.truncation.depth, result.truncation.reason) == (2, "stage_too_long")
    assert [s.depth for s in result.stages] == [0, 1]
    assert {o.status for o in result.outcomes[-1]} == {"unexpanded"}
    assert result.generated_chars > result.stages[1].char_count  # 捨てた段の分も数える


def test_truncation_at_depth_one_returns_only_original(
    repo: DictionaryRepository, extractor: WordExtractor
) -> None:
    expander = StageExpander(repo, SenseSelector(repo), Inflector(), max_stage_chars=5)
    service = _service(repo, extractor, expander)

    result = service.transform("猫が走った。", 3)
    view = service.view(result)

    assert [s.depth for s in result.stages] == [0]
    assert result.truncation is not None
    assert result.truncation.depth == 1
    assert {o.status for o in result.outcomes[0]} == {"unexpanded"}
    assert view.first_stage.word_count == 0  # 集計に影響しないように0


@pytest.mark.parametrize("depth", [0, 6, -1])
def test_rejects_depth_out_of_range(service: TransformService, depth: int) -> None:
    with pytest.raises(ValueError, match="depth"):
        service.transform("猫", depth)


def test_rejects_zero_concurrency(repo: DictionaryRepository, extractor: WordExtractor) -> None:
    with pytest.raises(ValueError, match="max_concurrency"):
        _service(repo, extractor, max_concurrency=0)


def test_waits_then_rate_limits_when_slots_are_busy(
    repo: DictionaryRepository, extractor: WordExtractor
) -> None:
    # Given: 同時実行1、待ちの上限0.05秒。1つ目の変換の途中で止めておく
    started = threading.Event()
    release = threading.Event()
    limited = _service(
        repo,
        extractor,
        _BlockingExpander(repo, started, release),
        max_concurrency=1,
        wait_seconds=0.05,
    )
    worker = threading.Thread(target=limited.transform, args=("猫", 1))
    worker.start()
    assert started.wait(5)

    # When / Then: 2つ目は空きを待ってから429になる
    begin = time.monotonic()
    with pytest.raises(RateLimitedError) as caught:
        limited.transform("猫", 1)
    assert time.monotonic() - begin >= 0.05
    assert caught.value.retry_after == 5

    release.set()
    worker.join(5)
    # 1つ目が終われば、また変換できる
    assert isinstance(limited.transform("猫", 1), TransformResult)


class _BlockingExpander(StageExpander):
    """最初の展開の途中で、release されるまで止まる。"""

    def __init__(
        self, repo: DictionaryRepository, started: threading.Event, release: threading.Event
    ) -> None:
        super().__init__(repo, SenseSelector(repo), Inflector())
        self._started = started
        self._release = release

    def expand(
        self, stage: StageTokens, excluded: frozenset[int], sense_overrides: Mapping[int, str]
    ) -> ExpansionResult:
        if not self._started.is_set():
            self._started.set()
            self._release.wait(5)
        return super().expand(stage, excluded, sense_overrides)


def test_dictionary_version(service: TransformService, small_dictionary: SmallDictionary) -> None:
    assert service.dictionary_version == small_dictionary.report.meta.dictionary_version
