# 流用元: oulipo-s-7@b2c3771 server/src/s7builder/wordnet_reader.py
"""日本語WordNet(wnjpn.db)から、変換用辞書に必要なデータを読む(WordNetReader)。

機能設計書「DictionaryBuilder」の WordNetReader。S+7との違い: 名詞・動詞・形容詞を読む。
定義文は sid = 0 の文だけを読み、上位語の関係と英語の定義文は読まない。
"""

import sqlite3
from collections import defaultdict
from collections.abc import Iterable, Mapping
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from typing import Final, get_args

from deflit.domain.token import WordPos
from deflitbuilder.errors import BuildError

_POS_VALUES: Final[tuple[WordPos, ...]] = get_args(WordPos)

# 概念IDの末尾は品詞の記号(本物では、日本語の語義の概念IDの末尾と word.pos の食い違いは0件)
_LEMMAS_SQL: Final = """
SELECT w.pos, w.lemma, s.synset FROM word AS w JOIN sense AS s ON s.wordid = w.wordid
WHERE w.lang = 'jpn' AND w.pos IN ('n', 'v', 'a') AND s.lang = 'jpn'
  AND substr(s.synset, -1) = w.pos
"""
_DEFINITIONS_SQL: Final = "SELECT synset, def FROM synset_def WHERE lang = 'jpn' AND sid = '0'"
_FREQUENCIES_SQL: Final = """
SELECT synset, SUM(COALESCE(freq, 0)) FROM sense
WHERE lang = 'eng' AND substr(synset, -1) IN ('n', 'v', 'a') GROUP BY synset
"""


@dataclass(frozen=True, slots=True)
class WordNetData:
    """日本語WordNetから読んだデータ。どの並びもキーの順(コードポイント順)。

    Attributes:
        lemma_synsets: (品詞, 表記) → その見出し語の語義の概念ID(並べ替え済み)。
        definitions: 日本語の見出し語を持つ概念ID → sid = 0 の日本語の定義文(前後の空白を除く)。
        english_frequencies: 概念ID → 英語の語義の頻度の合計。
    """

    lemma_synsets: Mapping[tuple[WordPos, str], tuple[str, ...]]
    definitions: Mapping[str, str]
    english_frequencies: Mapping[str, int]


def read_wordnet(path: Path) -> WordNetData:
    """wnjpn.db を読み取り専用で開いて読む。

    Args:
        path: wnjpn.db のパス。

    Returns:
        読んだデータ。

    Raises:
        BuildError: ファイルが無い(SQLiteが空のデータベースを作らないよう、開く前に確かめる)、
            日本語WordNetとして読めない、または日本語の見出し語を持つのに sid = 0 の日本語の
            定義文が無い概念があるとき。
    """
    if not path.is_file():
        raise BuildError(f"日本語WordNetのファイルがありません: {path}")
    try:
        data = _read(path)
    except sqlite3.DatabaseError as error:
        raise BuildError(f"日本語WordNetとして読めません: {path}") from error
    _check_definitions(data)
    return data


def _read(path: Path) -> WordNetData:
    uri = f"{path.resolve().as_uri()}?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as connection:
        lemma_synsets = _group_sorted(
            ((_pos(pos), lemma), synset) for pos, lemma, synset in connection.execute(_LEMMAS_SQL)
        )
        synsets = {synset for synset_ids in lemma_synsets.values() for synset in synset_ids}
        definitions = _choose_definitions(
            (synset, text)
            for synset, text in connection.execute(_DEFINITIONS_SQL)
            if synset in synsets
        )
        frequencies = {synset: int(total) for synset, total in connection.execute(_FREQUENCIES_SQL)}
    return WordNetData(
        lemma_synsets=lemma_synsets,
        definitions=definitions,
        english_frequencies=dict(sorted(frequencies.items())),
    )


def _pos(value: str) -> WordPos:
    for pos in _POS_VALUES:
        if value == pos:
            return pos
    # SQLで品詞を絞っているため、ここには来ない
    raise AssertionError(value)  # pragma: no cover


def _group_sorted(
    pairs: Iterable[tuple[tuple[WordPos, str], str]],
) -> dict[tuple[WordPos, str], tuple[str, ...]]:
    grouped: defaultdict[tuple[WordPos, str], set[str]] = defaultdict(set)
    for key, value in pairs:
        grouped[key].add(value)
    return {key: tuple(sorted(grouped[key])) for key in sorted(grouped)}


def _choose_definitions(rows: Iterable[tuple[str, str | None]]) -> dict[str, str]:
    """概念ごとに、最も短い版(同じ長さなら文字コード順で先の版)を選ぶ。

    同じ (概念, sid) に複数の版があることがある(S+7で英語の定義文に見つかった形。本物の日本語の
    sid = 0 には無いが、同じ規則で選ぶ)。空白だけの版は無視する。
    """
    chosen: dict[str, str] = {}
    for synset, raw in rows:
        text = (raw or "").strip()
        if not text:
            continue
        current = chosen.get(synset)
        if current is None or (len(text), text) < (len(current), current):
            chosen[synset] = text
    return dict(sorted(chosen.items()))


def _check_definitions(data: WordNetData) -> None:
    synsets = sorted({synset for ids in data.lemma_synsets.values() for synset in ids})
    missing = [synset for synset in synsets if synset not in data.definitions]
    if missing:
        raise BuildError(
            f"日本語の見出し語を持つのに、sid = 0 の日本語の定義文が無い概念があります: "
            f"{len(missing)}件(最初の概念: {missing[0]})"
        )
