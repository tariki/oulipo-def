# 流用元: oulipo-s-7@b2c3771 server/src/s7builder/dictionary_writer.py
"""変換用辞書(deflit-dict.sqlite)を書き出し、中身を検査する。

機能設計書「変換用辞書のテーブル定義」と「DictionaryRepository」の整合性の検査の分担。中身の検査は
辞書ビルダーが書いた後に行い、不備があればビルドを失敗させる(サーバーの起動を短くするため)。
"""

import os
import sqlite3
import tempfile
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from deflit.domain.dictionary import DictionaryMeta, Lemma, Sense, Synset
from deflit.domain.token import Token
from deflit.repositories.dictionary_schema import (
    FORMAT_VERSION,
    META_LICENSE_WORDNET,
    SCHEMA_SQL,
    decode_body,
    decode_ending,
    decode_meta,
    encode_body,
    encode_ending,
    encode_meta,
)
from deflitbuilder.errors import BuildError

_POS_ORDER: Final = ("a", "n", "v")


@dataclass(frozen=True, slots=True)
class DictionaryContents:
    """変換用辞書に書く中身。並びは問わない(書くときに主キーの順に並べる)。

    Attributes:
        lemmas: 見出し語。
        synsets: 概念。
        senses: 語義。
        meta: メタ情報。
        wordnet_license: 日本語WordNetのライセンス全文。
    """

    lemmas: Sequence[Lemma]
    synsets: Sequence[Synset]
    senses: Sequence[Sense]
    meta: DictionaryMeta
    wordnet_license: str


def write_dictionary(contents: DictionaryContents, output: Path) -> None:
    """変換用辞書を書き、中身を検査する。

    同じディレクトリの一時ファイルに書いて検査し、通ったら置き換える(途中で失敗しても前の辞書を
    壊さない)。同じ中身からは同じバイト列のファイルができる(ビルドの決定性)。

    Args:
        contents: 書く中身。
        output: 出力先のパス。

    Raises:
        BuildError: 書けない行(主キー・一意の重なりなど)があるか、検査に通らないとき。
    """
    output.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=f".{output.name}.", dir=output.parent)
    os.close(fd)
    try:
        connection = sqlite3.connect(temporary)
        try:
            connection.executescript(SCHEMA_SQL)
            with connection:
                _insert_rows(connection, contents)
            verify_dictionary(connection)
        finally:
            connection.close()
        # mkstemp は所有者だけが読める権限で作る。コンテナの実行ユーザーも読めるようにする
        Path(temporary).chmod(0o644)
        Path(temporary).replace(output)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise


def _insert_rows(connection: sqlite3.Connection, contents: DictionaryContents) -> None:
    try:
        connection.executemany(
            "INSERT INTO lemma (id, surface, pos) VALUES (?, ?, ?)",
            [(x.id, x.surface, x.pos) for x in sorted(contents.lemmas, key=lambda x: x.id)],
        )
        connection.executemany(
            "INSERT INTO synset (id, pos, definition, body, ending, representative_lemma)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            [
                (
                    x.id,
                    x.pos,
                    x.definition,
                    encode_body(x.body),
                    encode_ending(x.ending),
                    x.representative_lemma,
                )
                for x in sorted(contents.synsets, key=lambda x: x.id)
            ],
        )
        connection.executemany(
            "INSERT INTO sense (lemma_id, synset_id, score, rank, auto_selectable)"
            " VALUES (?, ?, ?, ?, ?)",
            [
                (x.lemma_id, x.synset_id, x.score, x.rank, int(x.auto_selectable))
                for x in sorted(contents.senses, key=lambda x: (x.lemma_id, x.synset_id))
            ],
        )
        meta = {**encode_meta(contents.meta), META_LICENSE_WORDNET: contents.wordnet_license}
        connection.executemany("INSERT INTO meta (key, value) VALUES (?, ?)", sorted(meta.items()))
    except sqlite3.IntegrityError as error:
        # SQLiteのメッセージは制約の名前(例: UNIQUE constraint failed: lemma.surface, lemma.pos)
        # だけで、表記などの値を含まない
        raise BuildError(f"変換用辞書に書けない行があります: {error}") from error


def verify_dictionary(connection: sqlite3.Connection) -> None:
    """書いた変換用辞書の中身を検査する。

    外部キー(1行ずつではなく、書き終えてからまとめて確かめる。S+7で、1行ずつだと遅かった)、
    すべての見出し語と概念に語義があること、語義の順位が見出し語ごとに0から続くこと、
    body・ending が形式どおりで中の見出し語の番号が存在すること、meta が形式どおりで件数が
    テーブルと合い、ライセンス文があること。

    Args:
        connection: 書き終えた変換用辞書。

    Raises:
        BuildError: 不備があるとき。メッセージには件数・表名・概念IDだけを入れる。
    """
    violations = connection.execute("PRAGMA foreign_key_check").fetchall()
    if violations:
        table, rowid, parent, _ = violations[0]
        raise BuildError(
            f"参照先の無い行があります: {len(violations)}件"
            f"(最初の行: {table} の rowid {rowid} → {parent})"
        )
    _check_every_row_has_senses(connection)
    _check_ranks(connection)
    _check_definitions(connection)
    _check_meta(connection)


def _check_every_row_has_senses(connection: sqlite3.Connection) -> None:
    for table, key, label in (("lemma", "lemma_id", "見出し語"), ("synset", "synset_id", "概念")):
        count, first = connection.execute(
            f"SELECT COUNT(*), MIN(id) FROM {table} WHERE id NOT IN (SELECT {key} FROM sense)"  # noqa: S608
        ).fetchone()
        if count:
            raise BuildError(f"語義の無い{label}があります: {count}件(最初の id: {first})")


def _check_ranks(connection: sqlite3.Connection) -> None:
    # サーバーは rank の順に語義を並べるため、見出し語ごとに 0 から重ならずに続く
    count, first = connection.execute(
        "SELECT COUNT(*), MIN(lemma_id) FROM ("
        " SELECT lemma_id FROM sense GROUP BY lemma_id"
        " HAVING MIN(rank) <> 0 OR MAX(rank) <> COUNT(*) - 1 OR COUNT(DISTINCT rank) <> COUNT(*))"
    ).fetchone()
    if count:
        raise BuildError(
            f"語義の順位が0から続かない見出し語があります: {count}件(最初の id: {first})"
        )


def _check_definitions(connection: sqlite3.Connection) -> None:
    lemma_ids = {row[0] for row in connection.execute("SELECT id FROM lemma")}
    dangling: list[str] = []
    rows = connection.execute("SELECT id, body, ending FROM synset ORDER BY id")
    for synset_id, body, ending in rows:
        try:
            tokens = list(decode_body(body))
            decoded = decode_ending(ending)
        except ValueError as error:
            raise BuildError(f"概念 {synset_id} の定義文が形式に合いません: {error}") from error
        if decoded is not None:
            tokens.append(decoded.token)
        if not set(_lemma_ids(tokens)) <= lemma_ids:
            dangling.append(synset_id)
    if dangling:
        raise BuildError(
            f"定義文の中に、無い見出し語を指す語がある概念があります: {len(dangling)}件"
            f"(最初の概念: {dangling[0]})"
        )


def _lemma_ids(tokens: Iterable[Token]) -> Iterable[int]:
    for token in tokens:
        if token.word is None:
            continue
        if token.word.lemma_id is not None:
            yield token.word.lemma_id
        if token.word.copula is not None:
            yield from _lemma_ids([token.word.copula])


def _check_meta(connection: sqlite3.Connection) -> None:
    values: dict[str, str] = dict(connection.execute("SELECT key, value FROM meta").fetchall())
    if not values.get(META_LICENSE_WORDNET, "").strip():
        raise BuildError(f"meta に {META_LICENSE_WORDNET} がありません(または空です)")
    try:
        meta = decode_meta(values)
    except ValueError as error:
        raise BuildError(f"meta が形式に合いません: {error}") from error
    by_pos = dict.fromkeys(_POS_ORDER, 0)
    by_pos.update(connection.execute("SELECT pos, COUNT(*) FROM lemma GROUP BY pos").fetchall())
    actual = {
        "format_version": FORMAT_VERSION,
        "lemma_count": sum(by_pos.values()),
        "lemma_count_by_pos": by_pos,
        "synset_count": connection.execute("SELECT COUNT(*) FROM synset").fetchone()[0],
    }
    recorded = {
        "format_version": meta.format_version,
        "lemma_count": meta.lemma_count,
        "lemma_count_by_pos": dict(meta.lemma_count_by_pos),
        "synset_count": meta.synset_count,
    }
    if mismatched := [key for key in actual if actual[key] != recorded[key]]:
        raise BuildError(f"meta の値がテーブルと合いません: {', '.join(mismatched)}")
