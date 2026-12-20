"""小さな wnjpn.db から、読み込み → 番号 → 除外 → 順位 → 書き出しをつないで確かめる。

定義文の解析(次の作業の DefinitionAnalyzer)がまだ無いため、概念の body は空、ending は None、
definition は読んだ文のままにする。DictionaryBuilder ができたら、そのテストに置き換える。
"""

import sqlite3
from collections import Counter
from pathlib import Path

import pytest

from deflit.domain.dictionary import DictionaryMeta, Synset
from deflit.repositories.dictionary_schema import FORMAT_VERSION, decode_meta
from deflitbuilder.build_report import summarize_senses
from deflitbuilder.dictionary_writer import DictionaryContents, write_dictionary
from deflitbuilder.excluded_lemma_filter import find_unselectable, read_excluded_lemmas
from deflitbuilder.lemma_indexer import LemmaIndexer
from deflitbuilder.sense_ranker import rank_senses
from deflitbuilder.version import BUILT_AT, DICTIONARY_VERSION, WORDNET_VERSION
from deflitbuilder.wordnet_reader import read_wordnet
from fixtures import lexicon as lx
from fixtures.sample_wordnet import SAMPLE_EXCLUDED, create_sample_wordnet


@pytest.fixture(scope="module")
def dictionary(tmp_path_factory: pytest.TempPathFactory) -> Path:
    work = tmp_path_factory.mktemp("build")
    excluded_path = work / "excluded.txt"
    excluded_path.write_text(SAMPLE_EXCLUDED, encoding="utf-8")

    wordnet = read_wordnet(create_sample_wordnet(work / "wnjpn.db"))
    excluded = read_excluded_lemmas(excluded_path)
    indexer = LemmaIndexer(wordnet.lemma_synsets)
    unselectable = find_unselectable(wordnet.definitions, excluded)
    senses = [
        sense
        for lemma in indexer.lemmas
        for sense in rank_senses(
            lemma.id,
            wordnet.lemma_synsets[lemma.pos, lemma.surface],
            wordnet.english_frequencies,
            unselectable,
        )
    ]
    representatives = indexer.representative_lemmas(wordnet.lemma_synsets)
    pos_of = {synset: pos for (pos, _), ids in wordnet.lemma_synsets.items() for synset in ids}
    synsets = [
        Synset(synset_id, pos_of[synset_id], definition, (), None, representatives[synset_id])
        for synset_id, definition in wordnet.definitions.items()
    ]
    by_pos = Counter(lemma.pos for lemma in indexer.lemmas)
    meta = DictionaryMeta(
        dictionary_version=DICTIONARY_VERSION,
        wordnet_version=WORDNET_VERSION,
        sudachidict_version="core-test",
        built_at=BUILT_AT,
        format_version=FORMAT_VERSION,
        lemma_count=len(indexer.lemmas),
        lemma_count_by_pos=by_pos,
        synset_count=len(synsets),
    )
    assert summarize_senses(senses).no_usable_sense_lemma_count == 0
    output = work / "deflit-dict.sqlite"
    write_dictionary(DictionaryContents(indexer.lemmas, synsets, senses, meta, "license"), output)
    return output


def _query(path: Path, sql: str) -> list[tuple[object, ...]]:
    connection = sqlite3.connect(path)
    try:
        return connection.execute(sql).fetchall()
    finally:
        connection.close()


def test_lemmas_are_numbered_by_pos_then_surface(dictionary: Path) -> None:
    assert _query(dictionary, "SELECT pos, surface FROM lemma ORDER BY id") == [
        ("a", "立派"),
        ("a", "美しい"),
        ("n", "ネコ"),
        ("n", "動物"),
        ("n", "図書館"),
        ("n", "物"),
        ("n", "犬"),
        ("n", "猫"),
        ("n", "禁止語"),
        ("n", "関与"),
        ("v", "消える"),  # 「消」U+6D88 は「走」U+8D70 より先
        ("v", "走る"),
        ("v", "関与"),
    ]


def test_senses_are_ranked_and_marked(dictionary: Path) -> None:
    rows = _query(
        dictionary,
        "SELECT l.pos, l.surface, s.synset_id, s.score, s.rank, s.auto_selectable"
        " FROM sense AS s JOIN lemma AS l ON l.id = s.lemma_id"
        " WHERE l.surface IN ('猫', '犬', '走る') ORDER BY l.id, s.rank",
    )
    assert rows == [
        ("n", "犬", lx.DOG_SPY, 9, 0, 1),
        ("n", "犬", lx.DOG, 2, 1, 1),
        ("n", "猫", lx.CAT, 5, 0, 1),  # 同点は概念IDの順
        ("n", "猫", lx.CAT_BEAST, 5, 1, 1),
        ("v", "走る", lx.RUN, 1, 0, 1),
        ("v", "走る", lx.FLEE, 0, 1, 0),  # 定義文に除外リストの語
    ]


def test_synsets_have_representative_lemma(dictionary: Path) -> None:
    rows = {
        str(k): str(v) for k, v in _query(dictionary, "SELECT id, representative_lemma FROM synset")
    }
    assert rows[lx.CAT] == "ネコ"  # 「ネコ」の id が「猫」より小さい
    assert rows[lx.INVOLVE] == "関与"
    assert lx.NO_JAPANESE_LEMMA not in rows
    assert lx.SLOWLY not in rows


def test_meta_matches_tables(dictionary: Path) -> None:
    values = {str(k): str(v) for k, v in _query(dictionary, "SELECT key, value FROM meta")}
    meta = decode_meta(values)
    assert meta.lemma_count == 13
    assert dict(meta.lemma_count_by_pos) == {"a": 2, "n": 8, "v": 3}
    assert meta.synset_count == 15
