# 流用元: oulipo-s-7@b2c3771 server/src/s7/repositories/dictionary_repository.py
"""変換用辞書(deflit-dict.sqlite)を読み込み、メモリ上の索引から引く(DictionaryRepository)。

起動時に一度だけ読み込み、実行時はSQLiteを引かない(S+7と同じ)。中身の検査は辞書ビルダーが
書き出した後に行うため、起動時は形式の版・メタ情報・件数だけを確かめる(機能設計書
「DictionaryRepository」の検査の分担)。概念の body・ending は、初めて使うときにTokenの列に戻して
覚える(本物の辞書で、起動時にすべて戻すと約13秒・約240MB増えるため。docs/architecture.md
「コールドスタート対策」)。
"""

import sqlite3
from collections import Counter, defaultdict
from collections.abc import Mapping
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from typing import Self, get_args

from deflit.domain.dictionary import DictionaryMeta, Lemma, Sense, Synset
from deflit.domain.errors import DictionaryIntegrityError
from deflit.domain.token import WordPos
from deflit.repositories.dictionary_schema import (
    FORMAT_VERSION,
    META_LICENSE_WORDNET,
    decode_body,
    decode_ending,
    decode_meta,
)

_POS_VALUES: tuple[WordPos, ...] = get_args(WordPos)


@dataclass(frozen=True, slots=True)
class _SynsetRow:
    """まだTokenの列に戻していない概念の行。"""

    pos: WordPos
    definition: str
    body: str
    ending: str | None
    representative_lemma: str


class DictionaryRepository:
    """変換用辞書の索引。LemmaIndex を実装する。"""

    def __init__(
        self,
        lemmas: tuple[Lemma, ...],
        synsets: Mapping[str, _SynsetRow],
        senses: tuple[Sense, ...],
        meta: DictionaryMeta,
        wordnet_license: str,
    ) -> None:
        """読み込んだ行から索引を作る。load から呼ぶ。"""
        self._lemmas = lemmas
        self._rows = synsets
        self._meta = meta
        self._license = wordnet_license
        self._lemma_ids = {(lemma.surface, lemma.pos): lemma.id for lemma in lemmas}
        by_lemma: defaultdict[int, list[Sense]] = defaultdict(list)
        by_synset: defaultdict[str, list[int]] = defaultdict(list)
        for sense in sorted(senses, key=lambda s: (s.lemma_id, s.rank)):
            by_lemma[sense.lemma_id].append(sense)
            by_synset[sense.synset_id].append(sense.lemma_id)
        self._senses = {lemma_id: tuple(items) for lemma_id, items in by_lemma.items()}
        self._synset_lemmas = {k: tuple(sorted(v)) for k, v in by_synset.items()}
        # 初めて引かれた概念を覚える。同時に戻しても同じ値を2回作るだけ(値は書き換えない)
        self._synsets: dict[str, Synset] = {}

    @classmethod
    def load(cls, path: Path) -> Self:
        """変換用辞書のファイルを読み取り専用で開いて読み込む。

        Args:
            path: deflit-dict.sqlite のパス。

        Returns:
            読み込んだ辞書。

        Raises:
            FileNotFoundError: ファイルが無いとき(SQLiteが空のファイルを作らないよう、開く前に
                確かめる)。
            DictionaryIntegrityError: 変換用辞書として読めない、または形式の版・メタ情報・件数が
                合わないとき。
        """
        if not path.is_file():
            raise FileNotFoundError(path)
        uri = f"{path.resolve().as_uri()}?mode=ro"
        try:
            return cls._read(sqlite3.connect(uri, uri=True))
        except sqlite3.DatabaseError as error:
            # 壊れたファイル・テーブルの無いファイル
            raise DictionaryIntegrityError(
                path.name, kind="ファイル", reason="を変換用辞書として読めません"
            ) from error

    @classmethod
    def _read(cls, opened: sqlite3.Connection) -> Self:
        with closing(opened) as connection:
            values = dict(connection.execute("SELECT key, value FROM meta").fetchall())
            meta = _read_meta(values)
            lemmas = tuple(
                Lemma(id=row[0], surface=row[1], pos=_pos(row[2]))
                for row in connection.execute("SELECT id, surface, pos FROM lemma ORDER BY id")
            )
            synsets = {
                row[0]: _SynsetRow(_pos(row[1]), row[2], row[3], row[4], row[5])
                for row in connection.execute(
                    "SELECT id, pos, definition, body, ending, representative_lemma FROM synset"
                )
            }
            senses = tuple(
                Sense(row[0], row[1], row[2], row[3], bool(row[4]))
                for row in connection.execute(
                    "SELECT lemma_id, synset_id, score, rank, auto_selectable FROM sense"
                )
            )
        _check_counts(lemmas, synsets, meta)
        return cls(lemmas, synsets, senses, meta, values[META_LICENSE_WORDNET])

    def find_lemma_id(self, surface: str, pos: WordPos) -> int | None:
        """表記と品詞から見出し語の番号を引く(LemmaIndex)。辞書に無ければNone。"""
        return self._lemma_ids.get((surface, pos))

    def find_lemma(self, surface: str, pos: WordPos) -> Lemma | None:
        """表記と品詞から見出し語を引く。辞書に無ければNone。"""
        lemma_id = self.find_lemma_id(surface, pos)
        return None if lemma_id is None else self._lemmas[lemma_id]

    def lemma(self, lemma_id: int) -> Lemma:
        """番号から見出し語を引く。

        Raises:
            DictionaryIntegrityError: 番号が範囲外のとき(負の番号も、末尾から数えずに断る)。
        """
        if not 0 <= lemma_id < len(self._lemmas):
            raise DictionaryIntegrityError(str(lemma_id), kind="見出し語")
        return self._lemmas[lemma_id]

    def senses_of(self, lemma_id: int) -> tuple[Sense, ...]:
        """見出し語の語義(rank の順)。"""
        return self._senses.get(lemma_id, ())

    def synset(self, synset_id: str) -> Synset:
        """概念を引く。初めて引かれたときに body・ending をTokenの列に戻す。

        Raises:
            DictionaryIntegrityError: 概念が無い、または body・ending が形式に合わないとき。
        """
        cached = self._synsets.get(synset_id)
        if cached is not None:
            return cached
        row = self._rows.get(synset_id)
        if row is None:
            raise DictionaryIntegrityError(synset_id)
        try:
            synset = Synset(
                id=synset_id,
                pos=row.pos,
                definition=row.definition,
                body=decode_body(row.body),
                ending=decode_ending(row.ending),
                representative_lemma=row.representative_lemma,
            )
        except ValueError as error:
            raise DictionaryIntegrityError(
                synset_id, reason="の定義文が形式に合いません"
            ) from error
        self._synsets[synset_id] = synset
        return synset

    def lemmas_of_synset(self, synset_id: str) -> tuple[Lemma, ...]:
        """概念を語義に持つ見出し語(Lemma.id の順)。"""
        return tuple(self._lemmas[i] for i in self._synset_lemmas.get(synset_id, ()))

    def meta(self) -> DictionaryMeta:
        """辞書のメタ情報。"""
        return self._meta

    def wordnet_license(self) -> str:
        """日本語WordNetのライセンス全文。"""
        return self._license


def _pos(value: str) -> WordPos:
    for pos in _POS_VALUES:
        if value == pos:
            return pos
    raise DictionaryIntegrityError(value, kind="品詞")


def _read_meta(values: Mapping[str, str]) -> DictionaryMeta:
    try:
        meta = decode_meta(values)
    except ValueError as error:
        raise DictionaryIntegrityError(
            "meta", kind="テーブル", reason="が形式に合いません"
        ) from error
    if meta.format_version != FORMAT_VERSION:
        raise DictionaryIntegrityError(
            str(meta.format_version), kind="形式の版", reason="を読めません(知らない版です)"
        )
    if not values.get(META_LICENSE_WORDNET, "").strip():
        raise DictionaryIntegrityError(META_LICENSE_WORDNET, kind="メタ情報", reason="がありません")
    return meta


def _check_counts(
    lemmas: tuple[Lemma, ...], synsets: Mapping[str, _SynsetRow], meta: DictionaryMeta
) -> None:
    if any(lemma.id != index for index, lemma in enumerate(lemmas)):
        raise DictionaryIntegrityError(
            "id", kind="見出し語の", reason="が0からの連番ではありません"
        )
    by_pos = Counter(lemma.pos for lemma in lemmas)
    if len(lemmas) != meta.lemma_count or any(
        by_pos[pos] != meta.lemma_count_by_pos.get(pos, 0) for pos in _POS_VALUES
    ):
        raise DictionaryIntegrityError(
            str(len(lemmas)), kind="見出し語の数", reason="がメタ情報と合いません"
        )
    if len(synsets) != meta.synset_count:
        raise DictionaryIntegrityError(
            str(len(synsets)), kind="概念の数", reason="がメタ情報と合いません"
        )
