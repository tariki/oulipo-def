"""日本語WordNetの読み込み(wordnet_reader)のテスト。小さな wnjpn_sample.sql を使う。"""

import sqlite3
from pathlib import Path

import pytest

from deflitbuilder.errors import BuildError
from deflitbuilder.wordnet_reader import WordNetData, read_wordnet
from fixtures import lexicon as lx
from fixtures.sample_wordnet import create_sample_wordnet


@pytest.fixture
def sample_db(tmp_path: Path) -> Path:
    return create_sample_wordnet(tmp_path / "wnjpn.db")


@pytest.fixture
def data(sample_db: Path) -> WordNetData:
    return read_wordnet(sample_db)


def test_reads_lemmas_of_nouns_verbs_and_adjectives(data: WordNetData) -> None:
    assert dict(data.lemma_synsets) == {
        ("a", "立派"): (lx.SPLENDID,),
        ("a", "美しい"): (lx.BEAUTIFUL,),
        ("a", "速い"): (lx.FAST,),
        ("a", "静か"): (lx.QUIET,),
        ("n", "ネコ"): (lx.CAT,),
        ("n", "動物"): (lx.ANIMAL,),
        ("n", "図書館"): (lx.LIBRARY,),
        ("n", "星印"): (lx.ASTERISK,),
        ("n", "物"): (lx.THING,),
        ("n", "犬"): (lx.DOG, lx.DOG_SPY),
        ("n", "走者"): (lx.RUNNER,),
        ("n", "猫"): (lx.CAT, lx.CAT_BEAST),
        ("n", "禁止語"): (lx.BANNED_WORD,),
        ("n", "謎"): (lx.MYSTERY_EMPTY, lx.MYSTERY),
        ("n", "関与"): (lx.INVOLVEMENT,),
        ("v", "怒る"): (lx.ANGER,),
        ("v", "完了"): (lx.END,),
        ("v", "走る"): (lx.RUN, lx.FLEE),
        ("v", "隠れる"): (lx.HIDE,),
        ("v", "消える"): (lx.VANISH,),
        ("v", "関与"): (lx.INVOLVE,),
    }


def test_keys_are_in_code_point_order(data: WordNetData) -> None:
    keys = list(data.lemma_synsets)
    assert keys == sorted(keys)


def test_reads_first_sentence_choosing_shortest_version(data: WordNetData) -> None:
    assert data.definitions[lx.CAT] == "ネコ科の動物。"  # sid = 1 の文は使わない。加工はしない
    assert data.definitions[lx.BEAUTIFUL] == "見て心地よい"  # 最も短い版。空白だけの版は無視
    assert data.definitions[lx.SPLENDID] == "優れたさま"  # 同じ長さなら文字コード順で先
    assert data.definitions[lx.THING] == "形のある物"  # 前後の空白を除く
    assert data.definitions[lx.LIBRARY] == "本を集めて貸す建物（公共の（市の））"


def test_reads_definitions_only_for_synsets_with_japanese_lemmas(data: WordNetData) -> None:
    assert set(data.definitions) == {s for ids in data.lemma_synsets.values() for s in ids}
    assert lx.NO_JAPANESE_LEMMA not in data.definitions
    assert lx.SLOWLY not in data.definitions


def test_sums_english_frequencies_per_synset(data: WordNetData) -> None:
    assert dict(data.english_frequencies) == {
        lx.CAT: 5,
        lx.CAT_BEAST: 5,
        lx.DOG: 2,  # NULL は0として数える
        lx.DOG_SPY: 9,
        lx.NO_JAPANESE_LEMMA: 4,
        lx.RUN: 1,
    }


def test_fails_when_file_is_missing(tmp_path: Path) -> None:
    missing = tmp_path / "wnjpn.db"
    with pytest.raises(BuildError, match="ファイルがありません"):
        read_wordnet(missing)
    assert not missing.exists()  # 空のデータベースを作らない


def test_fails_when_file_is_not_wordnet(tmp_path: Path) -> None:
    broken = tmp_path / "wnjpn.db"
    broken.write_bytes(b"not a database" * 100)
    with pytest.raises(BuildError, match="日本語WordNetとして読めません"):
        read_wordnet(broken)


def test_fails_when_tables_are_missing(tmp_path: Path) -> None:
    empty = tmp_path / "wnjpn.db"
    with sqlite3.connect(empty) as connection:
        connection.execute("CREATE TABLE other (x)")
    connection.close()
    with pytest.raises(BuildError, match="日本語WordNetとして読めません"):
        read_wordnet(empty)


def test_fails_when_synset_has_no_first_sentence(sample_db: Path) -> None:
    with sqlite3.connect(sample_db) as connection:
        connection.execute(
            "UPDATE synset_def SET sid = '1' WHERE synset IN (?, ?)", (lx.RUN, lx.DOG)
        )
    connection.close()
    with pytest.raises(BuildError, match=rf"2件\(最初の概念: {lx.DOG}\)"):
        read_wordnet(sample_db)
