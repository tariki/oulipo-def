# 流用元: oulipo-s-7@b2c3771 server/tests/integration/builder/test_build_sample.py
"""小さな wnjpn.db から DictionaryBuilder で作った変換用辞書を確かめる。

辞書は conftest.py の small_dictionary(セッションごとに1回ビルドする)。

定義文の解析には本物のSudachiを使う。
"""

import sqlite3
from contextlib import closing

from deflit.domain.dictionary import Ending
from deflit.domain.token import Token
from deflit.repositories.dictionary_schema import decode_body, decode_ending, decode_meta
from fixtures import lexicon as lx
from fixtures.sample_wordnet import SmallDictionary


def _query(dictionary: SmallDictionary, sql: str) -> list[tuple[object, ...]]:
    with closing(sqlite3.connect(dictionary.path)) as connection:
        return connection.execute(sql).fetchall()


def _synset(
    dictionary: SmallDictionary, synset_id: str
) -> tuple[str, tuple[Token, ...], Ending | None]:
    with closing(sqlite3.connect(dictionary.path)) as connection:
        definition, body, ending = connection.execute(
            "SELECT definition, body, ending FROM synset WHERE id = ?", (synset_id,)
        ).fetchone()
    return definition, decode_body(body), decode_ending(ending)


def _lemma_surface(dictionary: SmallDictionary, lemma_id: int | None) -> str | None:
    if lemma_id is None:
        return None
    with closing(sqlite3.connect(dictionary.path)) as connection:
        row = connection.execute("SELECT surface FROM lemma WHERE id = ?", (lemma_id,)).fetchone()
    return str(row[0])


def test_lemmas_are_numbered_by_pos_then_surface(small_dictionary: SmallDictionary) -> None:
    rows = _query(small_dictionary, "SELECT pos, surface FROM lemma ORDER BY id")
    assert rows == sorted(rows)  # (品詞, 表記) のコードポイント順
    verbs = [surface for pos, surface in rows if pos == "v"]
    assert verbs == [
        "完了",
        "怒る",
        "消える",
        "走る",
        "関与",
        "隠れる",
    ]  # 「消」U+6D88 <「走」U+8D70
    assert ("n", "関与") in rows
    assert ("v", "関与") in rows  # 同じ表記で品詞が違えば別の見出し語
    assert len(rows) == 21


def test_senses_are_ranked_and_marked(small_dictionary: SmallDictionary) -> None:
    rows = _query(
        small_dictionary,
        "SELECT l.surface, s.synset_id, s.score, s.rank, s.auto_selectable"
        " FROM sense AS s JOIN lemma AS l ON l.id = s.lemma_id"
        " WHERE l.surface IN ('猫', '走る', '謎') ORDER BY l.id, s.rank",
    )
    assert rows == [
        ("猫", lx.CAT, 5, 0, 1),  # 同点は概念IDの順
        ("猫", lx.CAT_BEAST, 5, 1, 1),
        ("謎", lx.MYSTERY_EMPTY, 0, 0, 0),  # 加工すると空になった定義文
        ("謎", lx.MYSTERY, 0, 1, 1),
        ("走る", lx.RUN, 1, 0, 1),
        ("走る", lx.FLEE, 0, 1, 0),  # 加工した定義文に除外リストの語
    ]


def test_definitions_are_cleaned(small_dictionary: SmallDictionary) -> None:
    assert _synset(small_dictionary, lx.CAT)[0] == "ネコ科の動物"  # 末尾の「。」
    assert _synset(small_dictionary, lx.LIBRARY)[0] == "本を集めて貸す建物"  # 入れ子の括弧書き
    assert _synset(small_dictionary, lx.MYSTERY_EMPTY) == ("", (), None)


def test_verb_definition_ending_is_inflectable(small_dictionary: SmallDictionary) -> None:
    definition, body, ending = _synset(small_dictionary, lx.ANGER)

    assert definition == "人を怒らせる"
    assert ending is not None
    assert (ending.token.surface, ending.ending_class) == ("せる", "ichidan")
    # 直前の動詞は body に語として残り、ビルド中の見出し語で引き当てられている
    last = body[-1]
    assert last.word is not None
    assert (last.surface, _lemma_surface(small_dictionary, last.word.lemma_id)) == ("怒ら", "怒る")
    assert last.word.form == "passive_causative"


def test_ending_classes(small_dictionary: SmallDictionary) -> None:
    expected = {
        lx.VANISH: ("なる", "godan", "ラ"),  # 「なる」は非自立可能のためテキスト
        lx.RUN: ("進む", "godan", "マ"),
        lx.HIDE: ("ない", "adjective", None),
        lx.END: ("だ", "past", None),
        lx.BEAUTIFUL: ("心地よい", "adjective", None),
        lx.QUIET: ("穏やか", "copula", None),
        lx.FAST: ("に", "other", None),
        lx.ASTERISK: ("＊", "other", None),
        lx.CAT: ("動物", "nominal", None),
    }
    for synset_id, shape in expected.items():
        ending = _synset(small_dictionary, synset_id)[2]
        assert ending is not None, synset_id
        assert (ending.token.surface, ending.ending_class, ending.godan_row) == shape, synset_id


def test_synsets_have_representative_lemma(small_dictionary: SmallDictionary) -> None:
    rows = {
        str(k): str(v)
        for k, v in _query(small_dictionary, "SELECT id, representative_lemma FROM synset")
    }
    assert rows[lx.CAT] == "ネコ"  # 「ネコ」の id が「猫」より小さい
    assert lx.NO_JAPANESE_LEMMA not in rows
    assert lx.SLOWLY not in rows


def test_meta_and_report(small_dictionary: SmallDictionary) -> None:
    values = {str(k): str(v) for k, v in _query(small_dictionary, "SELECT key, value FROM meta")}
    meta = decode_meta(values)
    report = small_dictionary.report

    assert meta == report.meta
    assert dict(meta.lemma_count_by_pos) == {"a": 4, "n": 11, "v": 6}
    assert meta.synset_count == 24
    assert meta.sudachidict_version == "core-test"
    assert report.excluded_list_size == 2
    assert report.non_auto_selectable_sense_count == 2
    assert report.no_usable_sense_lemma_count == 0  # 謎は2つ目の語義が使える
    assert report.empty_definition_count == 1
    assert report.parenthetical_removed_count == 2
    assert report.ending_class_counts == {
        "a": {"adjective": 1, "copula": 1, "nominal": 1, "other": 1},
        "n": {"godan": 1, "nominal": 10, "other": 1},  # 走者の定義文は動詞で終わる
        "v": {"adjective": 1, "godan": 3, "ichidan": 2, "past": 1},
    }
