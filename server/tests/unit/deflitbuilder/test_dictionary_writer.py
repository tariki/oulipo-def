# 流用元: oulipo-s-7@b2c3771 server/tests/unit/s7builder/test_dictionary_writer.py
"""変換用辞書の書き出しと検査(dictionary_writer)のテスト。"""

import sqlite3
from collections.abc import Callable
from contextlib import closing
from dataclasses import replace
from pathlib import Path

import pytest

from deflit.domain.dictionary import DictionaryMeta, Ending, Lemma, Sense, Synset
from deflit.domain.token import MorphInfo, Token, WordInfo
from deflit.repositories.dictionary_schema import (
    FORMAT_VERSION,
    META_LICENSE_WORDNET,
    SCHEMA_SQL,
    decode_body,
    decode_ending,
)
from deflitbuilder.dictionary_writer import (
    DictionaryContents,
    verify_dictionary,
    write_dictionary,
)
from deflitbuilder.errors import BuildError

LEMMAS = (Lemma(0, "美しい", "a"), Lemma(1, "猫", "n"), Lemma(2, "消える", "v"))
VANISH = Token(
    "消える",
    WordInfo("v", 2, conj="ichidan", base="消える"),
    MorphInfo("動詞", "消える", "下一段-ア行"),
)
CAT_BODY = (
    Token("猫", WordInfo("n", 1), MorphInfo("名詞", "猫", "*")),
    Token("が", None, MorphInfo("助詞", "が", "*")),
)
SYNSETS = (
    Synset("1-n", "n", "ネコ科の動物", (), None, "猫"),
    Synset("2-v", "v", "猫が消える", CAT_BODY, Ending(VANISH, "ichidan"), "消える"),
    Synset("3-a", "a", "見て心地よい", (), None, "美しい"),
)
SENSES = (
    Sense(0, "3-a", 0, 0, True),
    Sense(1, "1-n", 5, 0, True),
    Sense(2, "2-v", 0, 0, False),
)
META = DictionaryMeta(
    dictionary_version="2026.12.0",
    wordnet_version="wnjpn-1.1",
    sudachidict_version="core-20261015",
    built_at="2026-12-14",
    format_version=FORMAT_VERSION,
    lemma_count=3,
    lemma_count_by_pos={"a": 1, "n": 1, "v": 1},
    synset_count=3,
)
CONTENTS = DictionaryContents(LEMMAS, SYNSETS, SENSES, META, "ライセンス全文")


def _rows(path: Path, sql: str) -> list[tuple[object, ...]]:
    connection = sqlite3.connect(path)
    try:
        return connection.execute(sql).fetchall()
    finally:
        connection.close()


def test_writes_tables(tmp_path: Path) -> None:
    output = tmp_path / "build" / "deflit-dict.sqlite"

    write_dictionary(CONTENTS, output)

    assert _rows(output, "SELECT id, surface, pos FROM lemma ORDER BY id") == [
        (0, "美しい", "a"),
        (1, "猫", "n"),
        (2, "消える", "v"),
    ]
    assert _rows(output, "SELECT * FROM sense ORDER BY lemma_id") == [
        (0, "3-a", 0, 0, 1),
        (1, "1-n", 5, 0, 1),
        (2, "2-v", 0, 0, 0),
    ]
    synsets = _rows(
        output,
        "SELECT id, pos, definition, body, ending, representative_lemma FROM synset ORDER BY id",
    )
    assert [row[:3] + row[5:] for row in synsets] == [
        ("1-n", "n", "ネコ科の動物", "猫"),
        ("2-v", "v", "猫が消える", "消える"),
        ("3-a", "a", "見て心地よい", "美しい"),
    ]
    assert synsets[0][3:5] == ("[]", None)
    assert decode_body(str(synsets[1][3])) == CAT_BODY
    assert decode_ending(str(synsets[1][4])) == Ending(VANISH, "ichidan")
    meta = {str(k): str(v) for k, v in _rows(output, "SELECT key, value FROM meta")}
    assert meta[META_LICENSE_WORDNET] == "ライセンス全文"
    assert meta["lemma_count_by_pos"] == '{"a":1,"n":1,"v":1}'


def test_written_schema_is_the_shared_ddl(tmp_path: Path) -> None:
    output = tmp_path / "deflit-dict.sqlite"
    write_dictionary(CONTENTS, output)

    sql = "SELECT type, name, sql FROM sqlite_master ORDER BY name"
    with closing(sqlite3.connect(":memory:")) as expected:
        expected.executescript(SCHEMA_SQL)
        assert _rows(output, sql) == expected.execute(sql).fetchall()


def test_same_contents_in_any_order_give_same_bytes(tmp_path: Path) -> None:
    first = tmp_path / "a.sqlite"
    second = tmp_path / "b.sqlite"
    shuffled = DictionaryContents(
        LEMMAS[::-1], SYNSETS[::-1], SENSES[::-1], META, CONTENTS.wordnet_license
    )

    write_dictionary(CONTENTS, first)
    write_dictionary(shuffled, second)

    assert first.read_bytes() == second.read_bytes()


def test_output_is_readable_by_others_and_leaves_no_temporary(tmp_path: Path) -> None:
    output = tmp_path / "deflit-dict.sqlite"
    write_dictionary(CONTENTS, output)

    assert output.stat().st_mode & 0o777 == 0o644
    assert [p.name for p in tmp_path.iterdir()] == ["deflit-dict.sqlite"]


def _drop_sense_of_lemma(lemma_id: int) -> Callable[[DictionaryContents], DictionaryContents]:
    return lambda c: replace(c, senses=[s for s in c.senses if s.lemma_id != lemma_id])


def _with_synset(synset: Synset) -> Callable[[DictionaryContents], DictionaryContents]:
    return lambda c: replace(c, synsets=[*c.synsets, synset])


def _with_meta(**changes: object) -> Callable[[DictionaryContents], DictionaryContents]:
    return lambda c: replace(c, meta=replace(c.meta, **changes))  # type: ignore[arg-type]


DANGLING_COPULA = Token(
    "立派",
    WordInfo("a", 0, copula=Token("な", WordInfo("n", 99), MorphInfo("助動詞", "だ", "助動詞-ダ"))),
    MorphInfo("形状詞", "立派", "*"),
)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        pytest.param(
            lambda c: replace(c, senses=[*c.senses, Sense(9, "1-n", 0, 1, True)]),
            r"参照先の無い行があります: 1件\(最初の行: sense",
            id="sense-to-missing-lemma",
        ),
        pytest.param(
            lambda c: replace(c, senses=[*c.senses, Sense(1, "9-n", 0, 1, True)]),
            r"参照先の無い行があります: 1件\(最初の行: sense",
            id="sense-to-missing-synset",
        ),
        pytest.param(
            lambda c: replace(c, senses=[*c.senses[:2], replace(c.senses[2], rank=1)]),
            r"語義の順位が0から続かない見出し語があります: 1件\(最初の id: 2\)",
            id="rank-not-from-zero",
        ),
        pytest.param(
            lambda c: replace(
                c,
                synsets=[*c.synsets, Synset("4-n", "n", "x", (), None, "猫")],
                senses=[*c.senses, Sense(1, "4-n", 0, 0, True)],
            ),
            "語義の順位が0から続かない見出し語",
            id="rank-duplicated",
        ),
        pytest.param(
            lambda c: replace(c, wordnet_license="  "),
            "license_wordnet がありません",
            id="empty-license",
        ),
        pytest.param(
            _drop_sense_of_lemma(1),
            r"語義の無い見出し語があります: 1件\(最初の id: 1\)",
            id="lemma-without-sense",
        ),
        pytest.param(
            _with_synset(Synset("4-n", "n", "x", (), None, "猫")),
            r"語義の無い概念があります: 1件\(最初の id: 4-n\)",
            id="synset-without-sense",
        ),
        pytest.param(
            lambda c: replace(
                c,
                synsets=[
                    *c.synsets,
                    Synset(
                        "4-n",
                        "n",
                        "x",
                        (Token("y", WordInfo("n", 99), MorphInfo("名詞", "y", "*")),),
                        None,
                        "猫",
                    ),
                ],
                senses=[*c.senses, Sense(1, "4-n", 0, 1, True)],
            ),
            r"無い見出し語を指す語がある概念があります: 1件\(最初の概念: 4-n\)",
            id="body-to-missing-lemma",
        ),
        pytest.param(
            lambda c: replace(
                c,
                synsets=[
                    *c.synsets,
                    Synset("4-n", "n", "x", (), Ending(DANGLING_COPULA, "nominal"), "猫"),
                ],
                senses=[*c.senses, Sense(1, "4-n", 0, 1, True)],
            ),
            "無い見出し語を指す語がある概念",
            id="copula-in-ending-to-missing-lemma",
        ),
        pytest.param(
            _with_meta(lemma_count=4),
            "meta の値がテーブルと合いません: lemma_count",
            id="lemma-count",
        ),
        pytest.param(
            _with_meta(lemma_count_by_pos={"a": 0, "n": 2, "v": 1}),
            "合いません: lemma_count_by_pos",
            id="by-pos",
        ),
        pytest.param(_with_meta(synset_count=2), "合いません: synset_count", id="synset-count"),
        pytest.param(
            _with_meta(format_version=2), "合いません: format_version", id="format-version"
        ),
        pytest.param(
            lambda c: replace(c, lemmas=[*c.lemmas, Lemma(3, "猫", "n")]),
            "書けない行があります: UNIQUE constraint failed",
            id="duplicate-surface-and-pos",
        ),
    ],
)
def test_invalid_contents_fail_and_keep_previous_file(
    tmp_path: Path, change: Callable[[DictionaryContents], DictionaryContents], message: str
) -> None:
    # Given: 前のビルドの辞書がある
    output = tmp_path / "deflit-dict.sqlite"
    output.write_bytes(b"previous")

    # When / Then
    with pytest.raises(BuildError, match=message):
        write_dictionary(change(CONTENTS), output)
    assert output.read_bytes() == b"previous"
    assert [p.name for p in tmp_path.iterdir()] == ["deflit-dict.sqlite"]


def test_malformed_definition_json_fails(tmp_path: Path) -> None:
    # Given: 書いた後に壊す(書く側の関数では作れない形のため、検査だけを確かめる)
    output = tmp_path / "deflit-dict.sqlite"
    write_dictionary(CONTENTS, output)
    connection = sqlite3.connect(output)
    connection.execute("UPDATE synset SET body = '[{}]' WHERE id = '2-v'")

    with pytest.raises(BuildError, match="概念 2-v の定義文が形式に合いません"):
        verify_dictionary(connection)
    connection.close()


@pytest.mark.parametrize(
    ("sql", "message"),
    [
        ("DELETE FROM meta WHERE key = 'license_wordnet'", "license_wordnet がありません"),
        ("UPDATE meta SET value = 'x' WHERE key = 'lemma_count'", "meta が形式に合いません"),
    ],
)
def test_malformed_meta_fails(tmp_path: Path, sql: str, message: str) -> None:
    output = tmp_path / "deflit-dict.sqlite"
    write_dictionary(CONTENTS, output)
    connection = sqlite3.connect(output)
    connection.execute(sql)

    with pytest.raises(BuildError, match=message):
        verify_dictionary(connection)
    connection.close()
