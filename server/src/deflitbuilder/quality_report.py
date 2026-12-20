# 流用元: oulipo-s-7@b2c3771 server/src/s7builder/quality_report.py
"""品質の報告(data/reports/quality-report.json)。QualityReporter。

作った変換用辞書で、標準の文章3本(data/standard-texts/)を深さ3で変換し、深さ1の置換率と活用の
合わせ損ない率を記録する(PRDの「辞書の品質の基準」、機能設計書「品質の報告」)。辞書を変えたときの
影響を差分で確かめるため、コミットする。毎回変わる値(時刻など)は入れない。

変換はサーバーと同じ組み立て(deflit.composition)で行う。辞書ビルダーの中で deflit.composition を
使ってよいのはこのモジュールだけ(docs/repository-structure.md「server/src/deflitbuilder/」)。
S+7との違い: モードとNの代わりに深さ3。率は置換率と合わせ損ない率。品詞ごとの内訳と段の文字数を
足す。
"""

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, fields, is_dataclass
from pathlib import Path
from typing import Final, get_args

from deflit.composition import build_transform_service
from deflit.domain.limits import MAX_CHARS
from deflit.domain.token import WordInfo, WordPos
from deflit.domain.transform import StageTokens, TransformResult, WordOutcome

# 品質の報告で変換する深さ(機能設計書「品質の報告」)
QUALITY_DEPTH: Final = 3
# 基準値からこれ以上悪くなったら知らせる(百分率のポイント。PRDの「辞書の品質の基準」)
CHANGE_THRESHOLD: Final = 5.0
_RATE_DIGITS: Final = 2
_POS_VALUES: Final[tuple[WordPos, ...]] = get_args(WordPos)


@dataclass(frozen=True, slots=True)
class StageQuality:
    """深さkの語が、深さk+1でどうなったかの集計。

    Attributes:
        word_count: 深さkの語の数。
        excluded_count: そのうち excluded。
        replaced_count: そのうち replaced。
        cannot_inflect_count: そのうち cannot_inflect。
        inflectable_count: そのうち動詞・形容詞で、活用の判定まで進んだ語(replaced か
            cannot_inflect)。
        replaced_rate: 置換率(replaced ÷ (word − excluded)。百分率・小数2桁。分母が0なら0)。
        cannot_inflect_rate: 合わせ損ない率(cannot_inflect ÷ inflectable。同上)。
    """

    word_count: int
    excluded_count: int
    replaced_count: int
    cannot_inflect_count: int
    inflectable_count: int
    replaced_rate: float
    cannot_inflect_rate: float


@dataclass(frozen=True, slots=True)
class PosQuality:
    """深さ1の置き換えの、品詞ごとの内訳。

    Attributes:
        word_count: 深さ0のその品詞の語の数。
        replaced_count: そのうち replaced。
        cannot_inflect_count: そのうち cannot_inflect。
        replaced_rate: 置換率(百分率・小数2桁。語が無ければ0)。
    """

    word_count: int
    replaced_count: int
    cannot_inflect_count: int
    replaced_rate: float


@dataclass(frozen=True, slots=True)
class TextQuality:
    """標準の文章1本の結果。

    Attributes:
        name: 文章の名前(ファイル名から拡張子を除いたもの)。
        chars: 本文の文字数(コードポイント数。冒頭の出典を除く)。
        stage_chars: 深さ0から作れた最も深い段までの、段ごとの文字数。
        truncated_depth: 打ち切った最初の段の深さ。打ち切らなければNone。
        first_stage: 深さ0→1の集計(基準値と比べる)。
        later_stages: 参考の、深さ1→2、2→3の集計(基準値とは比べない。作れた段まで)。
        by_pos: 深さ0→1の品詞ごとの内訳。
    """

    name: str
    chars: int
    stage_chars: tuple[int, ...]
    truncated_depth: int | None
    first_stage: StageQuality
    later_stages: tuple[StageQuality, ...]
    by_pos: Mapping[WordPos, PosQuality]


@dataclass(frozen=True, slots=True)
class QualityReport:
    """品質の報告。

    Attributes:
        dictionary_version: 変換用辞書のバージョン。
        depth: 変換に使った深さ。
        texts: 文章ごとの結果(名前の順)。
    """

    dictionary_version: str
    depth: int
    texts: tuple[TextQuality, ...]


def read_standard_text(path: Path) -> str:
    """標準の文章の本文を読む。冒頭の '#' で始まる行(出典)と、その直後の空行は除く。"""
    lines = path.read_text(encoding="utf-8").splitlines()
    start = 0
    while start < len(lines) and lines[start].startswith("#"):
        start += 1
    while start < len(lines) and lines[start] == "":
        start += 1
    return "\n".join(lines[start:])


def list_standard_texts(texts_dir: Path) -> list[tuple[str, str]]:
    """標準の文章の名前と本文を、名前の順に返す(`*.txt` だけ)。"""
    return [(path.stem, read_standard_text(path)) for path in sorted(texts_dir.glob("*.txt"))]


class QualityReporter:
    """作った変換用辞書で標準の文章を変換し、置換率と合わせ損ない率を数える。"""

    def report(self, dictionary: Path, texts_dir: Path) -> QualityReport:
        """標準の文章を深さ3で変換し、報告を作る。

        Args:
            dictionary: 変換用辞書(deflit-dict.sqlite)。
            texts_dir: 標準の文章のディレクトリ。

        Returns:
            品質の報告。

        Raises:
            FileNotFoundError: 変換用辞書が無いとき。
            DictionaryIntegrityError: 変換用辞書が読めないとき。
            ValueError: 標準の文章が空か、入力の上限(2,000文字)を超えるとき。
        """
        standard_texts = list_standard_texts(texts_dir)
        for name, text in standard_texts:
            if not 0 < len(text) <= MAX_CHARS:
                # 変換は入力の検証を前提にするため、上限を超えた文章はここで断る
                raise ValueError(
                    f"標準の文章 {name} が1〜{MAX_CHARS}文字ではありません: {len(text)}"
                )
        service = build_transform_service(dictionary)
        texts = tuple(
            _measure_text(name, text, service.transform(text, QUALITY_DEPTH))
            for name, text in standard_texts
        )
        return QualityReport(
            dictionary_version=service.dictionary_version, depth=QUALITY_DEPTH, texts=texts
        )


def _measure_text(name: str, text: str, result: TransformResult) -> TextQuality:
    # 最も深い段の語は unexpanded のため、集計は「次の段を作った段」だけ
    expanded = list(zip(result.stages[:-1], result.outcomes[:-1], strict=True))
    pairs = [_pairs(stage, outcomes) for stage, outcomes in expanded]
    stages = tuple(_measure_stage(p) for p in pairs)
    empty = StageQuality(0, 0, 0, 0, 0, 0.0, 0.0)
    first_pairs = pairs[0] if pairs else []
    return TextQuality(
        name=name,
        chars=len(text),
        stage_chars=tuple(stage.char_count for stage in result.stages),
        truncated_depth=None if result.truncation is None else result.truncation.depth,
        first_stage=stages[0] if stages else empty,
        later_stages=stages[1:],
        by_pos={pos: _measure_pos(first_pairs, pos) for pos in _POS_VALUES},
    )


def _pairs(
    stage: StageTokens, outcomes: Sequence[WordOutcome]
) -> list[tuple[WordInfo, WordOutcome]]:
    words = [t.token.word for t in stage.tokens if t.token.word is not None]
    return list(zip(words, outcomes, strict=True))


def _measure_stage(pairs: Sequence[tuple[WordInfo, WordOutcome]]) -> StageQuality:
    """機能設計書の StageCounts と同じ定義で数える(response_builder.count_first_stage と同じ)。"""
    statuses = [o.status for _, o in pairs]
    excluded = statuses.count("excluded")
    replaced = statuses.count("replaced")
    cannot = statuses.count("cannot_inflect")
    inflectable = sum(
        word.pos != "n" and o.status in {"replaced", "cannot_inflect"} for word, o in pairs
    )
    return StageQuality(
        word_count=len(pairs),
        excluded_count=excluded,
        replaced_count=replaced,
        cannot_inflect_count=cannot,
        inflectable_count=inflectable,
        replaced_rate=_rate(replaced, len(pairs) - excluded),
        cannot_inflect_rate=_rate(cannot, inflectable),
    )


def _measure_pos(pairs: Sequence[tuple[WordInfo, WordOutcome]], pos: WordPos) -> PosQuality:
    statuses = [o.status for word, o in pairs if word.pos == pos]
    replaced = statuses.count("replaced")
    return PosQuality(
        word_count=len(statuses),
        replaced_count=replaced,
        cannot_inflect_count=statuses.count("cannot_inflect"),
        replaced_rate=_rate(replaced, len(statuses) - statuses.count("excluded")),
    )


def _rate(count: int, total: int) -> float:
    return 0.0 if total == 0 else round(count / total * 100, _RATE_DIGITS)


def write_quality_report(report: QualityReport, path: Path) -> None:
    """報告をJSONで書く。キーを並べ替え、差分を読みやすくする(ビルドの報告と同じ書き方)。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(_to_json(report), ensure_ascii=False, indent=2, sort_keys=True)
    # 途中で失敗しても前の報告を壊さないよう、一時ファイルに書いてから置き換える
    temporary = path.with_name(f".{path.name}.tmp")
    try:
        temporary.write_text(text + "\n", encoding="utf-8")
        temporary.replace(path)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise


def _to_json(value: object) -> object:
    # json は dataclass・tuple・dict 以外の Mapping を書けないため、写す
    if is_dataclass(value) and not isinstance(value, type):
        return {f.name: _to_json(getattr(value, f.name)) for f in fields(value)}
    if isinstance(value, Mapping):
        return {key: _to_json(item) for key, item in value.items()}
    if isinstance(value, tuple | list):
        return [_to_json(item) for item in value]
    return value


def find_drops(
    report: QualityReport,
    baseline: Mapping[str, object],
    threshold: float = CHANGE_THRESHOLD,
) -> list[str]:
    """深さ1の率が、基準値から threshold ポイント以上悪くなった値を、説明の文で返す。

    基準値の形は `{"texts": {"<名前>": {"replaced_rate": 率, "cannot_inflect_rate": 率}}}`
    (報告の first_stage と同じキー。報告のキーを変えたら基準値の形も直す)。置換率は下がったら、
    合わせ損ない率は上がったら知らせる。基準値に無い文章・項目は比べない(標準の文章を差し替えたときは、
    基準値もまとめて取り直すため)。差は小数2桁に丸めてから比べる(率は小数2桁で、浮動小数点の
    誤差で「ちょうど5ポイント」を見逃さないため)。

    Args:
        report: 今回の報告。
        baseline: 基準値(quality-baseline.json を読んだもの)。
        threshold: 知らせる変化の幅(ポイント)。

    Returns:
        悪くなった値ごとの説明。無ければ空。
    """
    changes: list[str] = []
    for text, base in _matched(report, baseline):
        replaced = _number(base.get("replaced_rate"))
        if replaced is not None:
            drop = round(replaced - text.first_stage.replaced_rate, _RATE_DIGITS)
            if drop >= threshold:
                changes.append(
                    f"{text.name}: 置換率 {text.first_stage.replaced_rate:.2f}% が基準値 "
                    f"{replaced:.2f}% から {drop:.2f} ポイント下がりました"
                )
        cannot = _number(base.get("cannot_inflect_rate"))
        if cannot is not None:
            rise = round(text.first_stage.cannot_inflect_rate - cannot, _RATE_DIGITS)
            if rise >= threshold:
                changes.append(
                    f"{text.name}: 合わせ損ない率 {text.first_stage.cannot_inflect_rate:.2f}% が"
                    f"基準値 {cannot:.2f}% から {rise:.2f} ポイント上がりました"
                )
    return changes


def count_compared(report: QualityReport, baseline: Mapping[str, object]) -> int:
    """基準値と比べられた文章の数(基準値の形の誤りで、比較が黙って無効になるのを見つけるため)。"""
    return sum(
        any(_number(base.get(key)) is not None for key in ("replaced_rate", "cannot_inflect_rate"))
        for _, base in _matched(report, baseline)
    )


def baseline_from(report: QualityReport) -> dict[str, object]:
    """報告から基準値を作る(最初の基準値・更新の専用プルリクエストで使う形)。"""
    return {
        "texts": {
            text.name: {
                "replaced_rate": text.first_stage.replaced_rate,
                "cannot_inflect_rate": text.first_stage.cannot_inflect_rate,
            }
            for text in report.texts
        }
    }


def _matched(
    report: QualityReport, baseline: Mapping[str, object]
) -> list[tuple[TextQuality, Mapping[str, object]]]:
    texts = baseline.get("texts")
    if not isinstance(texts, Mapping):
        return []
    pairs: list[tuple[TextQuality, Mapping[str, object]]] = []
    for text in report.texts:
        base = texts.get(text.name)
        if isinstance(base, Mapping):
            pairs.append((text, base))
    return pairs


def _number(value: object) -> float | None:
    # bool は int の一種のため除く
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return float(value)
