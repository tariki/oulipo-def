"""段の Token の列から、レスポンスの区切りを組み立てる関数。

機能設計書「7. レスポンスの組み立て」。APIの型(Pydantic)は、この型から作る(Web API の作業)。
区切りの性質は docs/development-guidelines.md「6. 段の対応を壊さない」。
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from deflit.domain.token import WordPos
from deflit.domain.transform import (
    StageToken,
    StageTokens,
    TransformResult,
    WordOutcome,
    WordStatus,
)


@dataclass(frozen=True, slots=True)
class TextSegment:
    """語以外の文字列の区切り。

    Attributes:
        text: 表記。空にはならない。
        origin: 前の段のどの語の定義文から来たか。前の段から引き継いだ文字列ならNone。
    """

    text: str
    origin: int | None


@dataclass(frozen=True, slots=True)
class WordSegment:
    """語の区切り。

    Attributes:
        word_index: 段の中の語の通し番号(0始まり)。
        text: この段での表記(形状詞の語は形状詞 + 後ろの「だ」の系列)。
        pos: 品詞。
        lemma: 引き当てた見出し語の表記。辞書に無ければNone。
        status: この語が次の段でどうなったか。
        synset_id: 次の段で使った語義の概念ID。replaced のときだけ。
        representative_lemma: その概念の代表語。replaced のときだけ。
        origin: 前の段のどの語の定義文から来たか。
        carried_from: 前の段から置き換わらずに引き継いだ語なら、前の段での word_index。
    """

    word_index: int
    text: str
    pos: WordPos
    lemma: str | None
    status: WordStatus
    synset_id: str | None
    representative_lemma: str | None
    origin: int | None
    carried_from: int | None


Segment = TextSegment | WordSegment


@dataclass(frozen=True, slots=True)
class StageView:
    """レスポンスの1つの段。

    Attributes:
        depth: 深さ(原文は0)。
        text: 段の文章(区切りの text を順につなげたもの)。
        char_count: text のコードポイント数。
        segments: 区切り。
    """

    depth: int
    text: str
    char_count: int
    segments: tuple[Segment, ...]


@dataclass(frozen=True, slots=True)
class StageCounts:
    """深さ0→1の置き換えの集計(TransformMeta.firstStage。KPIの品質指標)。

    Attributes:
        word_count: 深さ0の語の数。
        excluded_count: そのうち excluded。
        replaced_count: そのうち replaced。
        cannot_inflect_count: そのうち cannot_inflect。
        inflectable_count: そのうち動詞・形容詞で、活用の判定まで進んだ語(replaced か
            cannot_inflect。合わせ損ない率の分母)。
    """

    word_count: int
    excluded_count: int
    replaced_count: int
    cannot_inflect_count: int
    inflectable_count: int


def build_stages(
    result: TransformResult, lemma_surface: Callable[[int], str]
) -> tuple[StageView, ...]:
    """変換の結果の各段を、区切りの列にする。

    Args:
        result: 変換の結果。
        lemma_surface: 見出し語の番号 → 表記(WordSegment.lemma)。

    Returns:
        深さ0から作れた最も深い段までの段。
    """
    return tuple(
        _build_stage(stage, outcomes, lemma_surface)
        for stage, outcomes in zip(result.stages, result.outcomes, strict=True)
    )


def count_first_stage(result: TransformResult) -> StageCounts:
    """深さ0の語の扱いを数える。深さ1を作れなかった(段が1つだけ)なら、すべて0。"""
    if len(result.stages) < 2:  # noqa: PLR2004  深さ0と深さ1
        return StageCounts(0, 0, 0, 0, 0)
    words = [t.token.word for t in result.stages[0].tokens if t.token.word is not None]
    pairs = list(zip(words, result.outcomes[0], strict=True))
    statuses = [o.status for o in result.outcomes[0]]
    return StageCounts(
        word_count=len(statuses),
        excluded_count=statuses.count("excluded"),
        replaced_count=statuses.count("replaced"),
        cannot_inflect_count=statuses.count("cannot_inflect"),
        inflectable_count=sum(
            word.pos != "n" and o.status in {"replaced", "cannot_inflect"} for word, o in pairs
        ),
    )


def _build_stage(
    stage: StageTokens,
    outcomes: Sequence[WordOutcome],
    lemma_surface: Callable[[int], str],
) -> StageView:
    segments: list[Segment] = []
    pending: list[str] = []  # まとめているテキストの表記
    pending_origin: int | None = None
    word_index = 0
    for current in stage.tokens:
        token = current.token
        if token.word is None:
            if pending and pending_origin != current.origin:
                segments.append(TextSegment("".join(pending), pending_origin))
                pending = []
            pending.append(token.surface)
            pending_origin = current.origin
            continue
        if pending:
            segments.append(TextSegment("".join(pending), pending_origin))
            pending = []
        segments.append(_word_segment(current, word_index, outcomes[word_index], lemma_surface))
        word_index += 1
    if pending:
        segments.append(TextSegment("".join(pending), pending_origin))
    text = "".join(s.text for s in segments)
    return StageView(stage.depth, text, len(text), tuple(s for s in segments if s.text))


def _word_segment(
    current: StageToken,
    word_index: int,
    outcome: WordOutcome,
    lemma_surface: Callable[[int], str],
) -> WordSegment:
    token = current.token
    word = token.word
    assert word is not None  # noqa: S101  呼び出し側で語だけを渡す
    return WordSegment(
        word_index=word_index,
        text=token.display_surface,
        pos=word.pos,
        lemma=None if word.lemma_id is None else lemma_surface(word.lemma_id),
        status=outcome.status,
        synset_id=outcome.synset_id,
        representative_lemma=outcome.representative_lemma,
        origin=current.origin,
        carried_from=current.carried_from,
    )
