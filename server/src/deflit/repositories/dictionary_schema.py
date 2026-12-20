# 流用元: oulipo-s-7@b2c3771 server/src/s7/repositories/dictionary_schema.py
"""変換用辞書の形式。辞書ビルダーとサーバーで共有する。

機能設計書「変換用辞書のテーブル定義」と「`body`・`ending` のJSONの形式」の実装。
変えたら機能設計書も直し、辞書のバージョンを上げる(docs/repository-structure.md
「辞書のバージョンを上げる条件」)。
"""

import json
import re
from collections.abc import Iterable, Mapping
from typing import Final, get_args

from deflit.domain.dictionary import DictionaryMeta, Ending, EndingClass
from deflit.domain.token import ConjClass, Form, MorphInfo, Token, WordInfo, WordPos

# body・ending のJSONの形式の版(DictionaryMeta.format_version)。形式を変えたら上げる
FORMAT_VERSION: Final = 1

SCHEMA_SQL: Final = """
CREATE TABLE lemma (
  id       INTEGER PRIMARY KEY,
  surface  TEXT NOT NULL,
  pos      TEXT NOT NULL CHECK (pos IN ('n', 'v', 'a')),
  UNIQUE (surface, pos)
);
CREATE TABLE synset (
  id                    TEXT PRIMARY KEY,
  pos                   TEXT NOT NULL CHECK (pos IN ('n', 'v', 'a')),
  definition            TEXT NOT NULL,
  body                  TEXT NOT NULL,
  ending                TEXT,
  representative_lemma  TEXT NOT NULL
);
CREATE TABLE sense (
  lemma_id         INTEGER NOT NULL REFERENCES lemma(id),
  synset_id        TEXT NOT NULL REFERENCES synset(id),
  score            INTEGER NOT NULL,
  rank             INTEGER NOT NULL,
  auto_selectable  INTEGER NOT NULL CHECK (auto_selectable IN (0, 1)),
  PRIMARY KEY (lemma_id, synset_id)
);
-- キーと値の組。DictionaryMetaの各項目と、license_wordnet(日本語WordNetのライセンス全文)
CREATE TABLE meta (
  key   TEXT PRIMARY KEY,
  value TEXT NOT NULL
);
"""

# 書き込み・比較のときに使うテーブルの一覧(外部キーの参照先が先)
TABLES: Final = ("lemma", "synset", "sense", "meta")

# meta テーブルのうち、DictionaryMeta 以外の項目のキー
META_LICENSE_WORDNET: Final = "license_wordnet"

_POS_VALUES: Final[tuple[WordPos, ...]] = get_args(WordPos)
_FORM_VALUES: Final[tuple[Form, ...]] = get_args(Form)
_CONJ_VALUES: Final[tuple[ConjClass, ...]] = get_args(ConjClass)
_ENDING_CLASS_VALUES: Final[tuple[EndingClass, ...]] = get_args(EndingClass)

_META_TEXT_KEYS: Final = (
    "built_at",
    "dictionary_version",
    "sudachidict_version",
    "wordnet_version",
)
_META_INT_KEYS: Final = ("format_version", "lemma_count", "synset_count")
_META_BY_POS_KEY: Final = "lemma_count_by_pos"
_META_KEYS: Final = frozenset((*_META_TEXT_KEYS, *_META_INT_KEYS, _META_BY_POS_KEY))
# 0以上の整数の10進表記(先頭の0や符号は認めない)
_DECIMAL: Final = re.compile(r"0|[1-9][0-9]*")


# --- 書く ---


def encode_body(tokens: Iterable[Token]) -> str:
    """Token の列を synset.body のJSONにする。"""
    return _dumps([_token_to_json(token) for token in tokens])


def encode_ending(ending: Ending | None) -> str | None:
    """Ending を synset.ending のJSONにする。末尾の語が無ければNone(NULL)。"""
    if ending is None:
        return None
    value: dict[str, object] = {"t": _token_to_json(ending.token), "e": ending.ending_class}
    if ending.godan_row is not None:
        value["g"] = ending.godan_row
    return _dumps(value)


def encode_meta(meta: DictionaryMeta) -> dict[str, str]:
    """DictionaryMeta を meta テーブルのキーと値にする(license_wordnet は含まない)。"""
    by_pos = {pos: meta.lemma_count_by_pos[pos] for pos in sorted(meta.lemma_count_by_pos)}
    return {
        "built_at": meta.built_at,
        "dictionary_version": meta.dictionary_version,
        "format_version": str(meta.format_version),
        "lemma_count": str(meta.lemma_count),
        _META_BY_POS_KEY: _dumps(by_pos),
        "sudachidict_version": meta.sudachidict_version,
        "synset_count": str(meta.synset_count),
        "wordnet_version": meta.wordnet_version,
    }


def _token_to_json(token: Token) -> dict[str, object]:
    morph = token.morph
    value: dict[str, object] = {
        "s": token.surface,
        "m": [morph.pos1, morph.dictionary_form, morph.conj_type],
    }
    if token.word is not None:
        value["w"] = _word_to_json(token.word)
    return value


def _word_to_json(word: WordInfo) -> dict[str, object]:
    value: dict[str, object] = {"p": word.pos}
    optional: tuple[tuple[str, object], ...] = (
        ("l", word.lemma_id),
        ("f", word.form),
        ("c", word.conj),
        ("b", word.base),
    )
    value.update((key, item) for key, item in optional if item is not None)
    if word.copula is not None:
        value["k"] = _token_to_json(word.copula)
    return value


def _dumps(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


# --- 読む ---


def decode_body(text: str) -> tuple[Token, ...]:
    """synset.body のJSONを Token の列に戻す。

    Raises:
        ValueError: JSONとして読めない、または形式に合わないとき。
    """
    value = _loads(text, "body")
    if not isinstance(value, list):
        raise ValueError("body が配列ではありません")
    return tuple(_token_from_json(item) for item in value)


def decode_ending(text: str | None) -> Ending | None:
    """synset.ending のJSONを Ending に戻す。NULL ならNone。

    Raises:
        ValueError: JSONとして読めない、または形式に合わないとき。
    """
    if text is None:
        return None
    value = _object(_loads(text, "ending"), "ending", required={"t", "e"}, optional={"g"})
    ending_class = _choice(value["e"], _ENDING_CLASS_VALUES, "ending の e")
    godan_row = _text(value["g"], "ending の g") if "g" in value else None
    # 五段の行は godan のときだけ持つ(機能設計書「Ending」)
    if (ending_class == "godan") != (godan_row is not None):
        raise ValueError("ending の g は、e が godan のときだけ必要です")
    return Ending(
        token=_token_from_json(value["t"]),
        ending_class=ending_class,
        godan_row=godan_row,
    )


def decode_meta(values: Mapping[str, str]) -> DictionaryMeta:
    """テーブル meta のキーと値を DictionaryMeta に戻す。license_wordnet は無視する。

    Raises:
        ValueError: 項目が足りない・余分にある、または値の形が違うとき。
    """
    keys = set(values) - {META_LICENSE_WORDNET}
    if missing := sorted(_META_KEYS - keys):
        raise ValueError(f"meta に項目がありません: {', '.join(missing)}")
    if unknown := sorted(keys - _META_KEYS):
        raise ValueError(f"meta に知らない項目があります: {', '.join(unknown)}")
    numbers = {key: _decimal(values[key], f"meta の {key}") for key in _META_INT_KEYS}
    return DictionaryMeta(
        dictionary_version=values["dictionary_version"],
        wordnet_version=values["wordnet_version"],
        sudachidict_version=values["sudachidict_version"],
        built_at=values["built_at"],
        format_version=numbers["format_version"],
        lemma_count=numbers["lemma_count"],
        lemma_count_by_pos=_decode_by_pos(values[_META_BY_POS_KEY]),
        synset_count=numbers["synset_count"],
    )


def _decode_by_pos(text: str) -> dict[WordPos, int]:
    where = f"meta の {_META_BY_POS_KEY}"
    value = _object(_loads(text, where), where, required=set(_POS_VALUES), optional=set())
    return {pos: _count(value[pos], f"{where} の {pos}") for pos in _POS_VALUES}


def _token_from_json(value: object) -> Token:
    item = _object(value, "Token", required={"s", "m"}, optional={"w"})
    morph = item["m"]
    if not (
        isinstance(morph, list) and len(morph) == 3 and all(isinstance(x, str) for x in morph)  # noqa: PLR2004
    ):
        raise ValueError("Token の m が3つの文字列の配列ではありません")
    return Token(
        surface=_text(item["s"], "Token の s"),
        word=_word_from_json(item["w"]) if "w" in item else None,
        morph=MorphInfo(pos1=morph[0], dictionary_form=morph[1], conj_type=morph[2]),
    )


def _word_from_json(value: object) -> WordInfo:
    item = _object(value, "WordInfo", required={"p"}, optional={"l", "f", "c", "b", "k"})
    return WordInfo(
        pos=_choice(item["p"], _POS_VALUES, "WordInfo の p"),
        lemma_id=_count(item["l"], "WordInfo の l") if "l" in item else None,
        form=_choice(item["f"], _FORM_VALUES, "WordInfo の f") if "f" in item else None,
        conj=_choice(item["c"], _CONJ_VALUES, "WordInfo の c") if "c" in item else None,
        base=_text(item["b"], "WordInfo の b") if "b" in item else None,
        copula=_token_from_json(item["k"]) if "k" in item else None,
    )


def _loads(text: object, where: str) -> object:
    # SQLiteの列は型を強制しないため、文字列以外(BLOBなど)もここで断る
    if not isinstance(text, str):
        raise ValueError(f"{where} が文字列ではありません")
    try:
        value: object = json.loads(text)
    except (json.JSONDecodeError, RecursionError) as error:
        # RecursionError: copula を極端に深く入れ子にしたJSON
        raise ValueError(f"{where} がJSONとして読めません") from error
    return value


def _object(
    value: object, where: str, *, required: set[str], optional: set[str]
) -> dict[str, object]:
    if not isinstance(value, dict):
        raise ValueError(f"{where} がオブジェクトではありません")
    keys = set(value)
    if missing := sorted(required - keys):
        raise ValueError(f"{where} にキーがありません: {', '.join(missing)}")
    if unknown := sorted(keys - required - optional):
        raise ValueError(f"{where} に知らないキーがあります: {', '.join(unknown)}")
    return value


def _choice[T: str](value: object, choices: tuple[T, ...], where: str) -> T:
    for choice in choices:
        if value == choice:
            return choice
    raise ValueError(f"{where} の値が知らないものです")


def _text(value: object, where: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{where} が文字列ではありません")
    return value


def _count(value: object, where: str) -> int:
    # bool は int の一種のため除く
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise ValueError(f"{where} が0以上の整数ではありません")
    return value


def _decimal(text: str, where: str) -> int:
    if not _DECIMAL.fullmatch(text):
        raise ValueError(f"{where} が0以上の整数ではありません")
    return int(text)
