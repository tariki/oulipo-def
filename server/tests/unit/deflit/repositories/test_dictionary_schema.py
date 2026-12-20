"""変換用辞書の形式(dictionary_schema)のテスト。

機能設計書「変換用辞書のテーブル定義」「`body`・`ending` のJSONの形式」。
"""

import json
import sqlite3
from collections.abc import Callable
from contextlib import closing
from typing import Any

import pytest

from deflit.domain.dictionary import DictionaryMeta, Ending
from deflit.domain.token import MorphInfo, Token, WordInfo
from deflit.repositories.dictionary_schema import (
    FORMAT_VERSION,
    META_LICENSE_WORDNET,
    SCHEMA_SQL,
    TABLES,
    decode_body,
    decode_ending,
    decode_meta,
    encode_body,
    encode_ending,
    encode_meta,
)

NOUN = Token("急速", WordInfo("n", 1234), MorphInfo("名詞", "急速", "*"))
PARTICLE = Token("に", None, MorphInfo("助詞", "に", "*"))
VERB = Token(
    "減少し",
    WordInfo("v", 5678, form="continuative", conj="sahen", base="減少する"),
    MorphInfo("動詞", "する", "サ行変格"),
)
UNKNOWN_NOUN = Token("ほげ", WordInfo("n", None), MorphInfo("名詞", "ほげ", "*"))
ADJECTIVAL_NOUN = Token(
    "立派",
    WordInfo(
        "a",
        7,
        form="attributive",
        conj="adjectival_noun",
        base="立派",
        copula=Token("な", None, MorphInfo("助動詞", "だ", "助動詞-ダ")),
    ),
    MorphInfo("形状詞", "立派", "*"),
)
ENDING_TOKEN = Token(
    "消える",
    WordInfo("v", 4321, conj="ichidan", base="消える"),
    MorphInfo("動詞", "消える", "下一段-ア行"),
)
META = DictionaryMeta(
    dictionary_version="2026.12.0",
    wordnet_version="wnjpn-1.1",
    sudachidict_version="core-20261015",
    built_at="2026-12-14",
    format_version=FORMAT_VERSION,
    lemma_count=55,
    lemma_count_by_pos={"v": 20, "n": 30, "a": 5},
    synset_count=40,
)
# copula を極端に深く入れ子にした body(json が RecursionError を投げる深さ)
DEEP_COPULA = "[" + '{"s":"a","m":["形状詞","a","*"],"w":{"p":"a","k":' * 100_000 + "]"


# --- テーブル定義 ---


def test_schema_creates_tables_in_order() -> None:
    with closing(sqlite3.connect(":memory:")) as connection:
        connection.executescript(SCHEMA_SQL)
        rows = connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        names = {row[0] for row in rows}
    assert names == set(TABLES)
    assert TABLES[-1] == "meta"


def test_schema_rejects_same_surface_and_pos_twice() -> None:
    with closing(sqlite3.connect(":memory:")) as connection:
        connection.executescript(SCHEMA_SQL)
        connection.execute("INSERT INTO lemma VALUES (0, '関与', 'n')")
        connection.execute("INSERT INTO lemma VALUES (1, '関与', 'v')")  # 品詞が違えば別の見出し語
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute("INSERT INTO lemma VALUES (2, '関与', 'n')")


# --- body・ending ---


def test_encode_body_matches_documented_example() -> None:
    text = encode_body([NOUN, PARTICLE, VERB])
    assert json.loads(text) == [
        {"s": "急速", "m": ["名詞", "急速", "*"], "w": {"p": "n", "l": 1234}},
        {"s": "に", "m": ["助詞", "に", "*"]},
        {
            "s": "減少し",
            "m": ["動詞", "する", "サ行変格"],
            "w": {"p": "v", "l": 5678, "f": "continuative", "c": "sahen", "b": "減少する"},
        },
    ]
    # 小さくするため、空白を入れず、日本語をそのまま書く
    assert " " not in text
    assert "急速" in text


def test_encode_ending_matches_documented_example() -> None:
    ending = Ending(ENDING_TOKEN, "ichidan")
    assert json.loads(encode_ending(ending) or "") == {
        "t": {
            "s": "消える",
            "m": ["動詞", "消える", "下一段-ア行"],
            "w": {"p": "v", "l": 4321, "c": "ichidan", "b": "消える"},
        },
        "e": "ichidan",
    }


def test_encode_omits_none_values() -> None:
    assert json.loads(encode_body([UNKNOWN_NOUN])) == [
        {"s": "ほげ", "m": ["名詞", "ほげ", "*"], "w": {"p": "n"}}
    ]


@pytest.mark.parametrize(
    "tokens",
    [
        (),
        (NOUN, PARTICLE, VERB),
        (UNKNOWN_NOUN,),
        (ADJECTIVAL_NOUN, PARTICLE),
    ],
)
def test_body_round_trips(tokens: tuple[Token, ...]) -> None:
    assert decode_body(encode_body(tokens)) == tokens


@pytest.mark.parametrize(
    "ending",
    [
        None,
        Ending(ENDING_TOKEN, "ichidan"),
        Ending(
            Token(
                "書く",
                WordInfo("v", 3, conj="godan", base="書く"),
                MorphInfo("動詞", "書く", "五段-カ行"),
            ),
            "godan",
            "カ",
        ),
        Ending(Token("た", None, MorphInfo("助動詞", "た", "助動詞-タ")), "past"),
        Ending(ADJECTIVAL_NOUN, "nominal"),
    ],
)
def test_ending_round_trips(ending: Ending | None) -> None:
    assert decode_ending(encode_ending(ending)) == ending


def test_encoding_is_deterministic() -> None:
    assert encode_body([VERB, ADJECTIVAL_NOUN]) == encode_body([VERB, ADJECTIVAL_NOUN])


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("[", "JSONとして読めません"),
        ('{"s": "a"}', "配列ではありません"),
        ('["a"]', "オブジェクトではありません"),
        ('[{"s": "a"}]', "キーがありません: m"),
        ('[{"s": "a", "m": ["名詞", "a", "*"], "x": 1}]', "知らないキーがあります: x"),
        ('[{"s": 1, "m": ["名詞", "a", "*"]}]', "s が文字列ではありません"),
        ('[{"s": "a", "m": ["名詞", "a"]}]', "m が3つの文字列の配列ではありません"),
        ('[{"s": "a", "m": ["名詞", "a", 1]}]', "m が3つの文字列の配列ではありません"),
        ('[{"s": "a", "m": ["名詞", "a", "*"], "w": {}}]', "キーがありません: p"),
        ('[{"s": "a", "m": ["名詞", "a", "*"], "w": {"p": "r"}}]', "p の値が知らないものです"),
        ('[{"s": "a", "m": ["名詞", "a", "*"], "w": {"p": "n", "l": -1}}]', "l が0以上の整数"),
        ('[{"s": "a", "m": ["名詞", "a", "*"], "w": {"p": "n", "l": true}}]', "l が0以上の整数"),
        ('[{"s": "a", "m": ["名詞", "a", "*"], "w": {"p": "n", "l": "1"}}]', "l が0以上の整数"),
        ('[{"s": "a", "m": ["動詞", "a", "*"], "w": {"p": "v", "f": "past"}}]', "f の値が知らない"),
        ('[{"s": "a", "m": ["動詞", "a", "*"], "w": {"p": "v", "c": "x"}}]', "c の値が知らない"),
        (
            '[{"s": "a", "m": ["動詞", "a", "*"], "w": {"p": "v", "b": 1}}]',
            "b が文字列ではありません",
        ),
        (
            '[{"s": "a", "m": ["形状詞", "a", "*"], "w": {"p": "a", "k": {"s": "な"}}}]',
            "キーがありません: m",
        ),
        (
            '[{"s": "a", "m": ["動詞", "a", "*"], "w": {"p": "v", "b": null}}]',
            "b が文字列ではありません",  # 値が None のキーは書かないため、null は不正
        ),
        ('[{"s": "a", "m": ["名詞", "a", "*"], "w": {"p": "n", "l": null}}]', "l が0以上の整数"),
        (DEEP_COPULA, "JSONとして読めません"),
    ],
)
def test_decode_body_rejects_malformed_json(text: str, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        decode_body(text)


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("{", "JSONとして読めません"),
        ("[]", "オブジェクトではありません"),
        ('{"t": {"s": "た", "m": ["助動詞", "た", "助動詞-タ"]}}', "キーがありません: e"),
        ('{"t": {"s": "た", "m": ["助動詞", "た", "助動詞-タ"]}, "e": "x"}', "e の値が知らない"),
        (
            '{"t": {"s": "た", "m": ["助動詞", "た", "助動詞-タ"]}, "e": "past", "g": 1}',
            "g が文字列",
        ),
        (
            '{"t": {"s": "た", "m": ["助動詞", "た", "助動詞-タ"]}, "e": "past", "z": 1}',
            "知らないキー",
        ),
        (
            '{"t": {"s": "た", "m": ["助動詞", "た", "助動詞-タ"]}, "e": "past", "g": null}',
            "g が文字列",
        ),
        (
            '{"t": {"s": "た", "m": ["助動詞", "た", "助動詞-タ"]}, "e": "past", "g": "カ"}',
            "godan のときだけ",
        ),
        (
            '{"t": {"s": "書く", "m": ["動詞", "書く", "五段-カ行"]}, "e": "godan"}',
            "godan のときだけ",
        ),
    ],
)
def test_decode_ending_rejects_malformed_json(text: str, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        decode_ending(text)


@pytest.mark.parametrize("decode", [decode_body, decode_ending])
def test_decode_rejects_non_string_column(decode: Callable[[str], object]) -> None:
    # SQLiteの列は型を強制しないため、BLOB で入っていることがありうる
    blob: Any = b"[]"
    with pytest.raises(ValueError, match="文字列ではありません"):
        decode(blob)


# --- meta ---


def test_encode_meta_writes_strings_with_sorted_counts_by_pos() -> None:
    values = encode_meta(META)
    assert values == {
        "built_at": "2026-12-14",
        "dictionary_version": "2026.12.0",
        "format_version": str(FORMAT_VERSION),
        "lemma_count": "55",
        "lemma_count_by_pos": '{"a":5,"n":30,"v":20}',
        "sudachidict_version": "core-20261015",
        "synset_count": "40",
        "wordnet_version": "wnjpn-1.1",
    }
    assert META_LICENSE_WORDNET not in values


def test_meta_round_trips_and_ignores_license() -> None:
    values = {**encode_meta(META), META_LICENSE_WORDNET: "ライセンス全文"}
    assert decode_meta(values) == META


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"synset_count": None}, "項目がありません: synset_count"),
        ({"extra": "1"}, "知らない項目があります: extra"),
        ({"lemma_count": "-1"}, "lemma_count が0以上の整数ではありません"),
        ({"lemma_count": "01"}, "lemma_count が0以上の整数ではありません"),
        ({"format_version": "1.0"}, "format_version が0以上の整数ではありません"),
        ({"lemma_count_by_pos": "{"}, "JSONとして読めません"),
        ({"lemma_count_by_pos": '{"n": 1, "v": 2}'}, "キーがありません: a"),
        ({"lemma_count_by_pos": '{"a": 1, "n": 1, "v": 2, "r": 3}'}, "知らないキーがあります: r"),
        ({"lemma_count_by_pos": '{"a": 1.5, "n": 1, "v": 2}'}, "a が0以上の整数ではありません"),
    ],
)
def test_decode_meta_rejects_malformed_values(change: dict[str, str | None], message: str) -> None:
    values: dict[str, str] = encode_meta(META)
    for key, value in change.items():
        if value is None:
            del values[key]
        else:
            values[key] = value
    with pytest.raises(ValueError, match=message):
        decode_meta(values)
