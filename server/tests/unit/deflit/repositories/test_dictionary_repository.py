# 流用元: oulipo-s-7@b2c3771 server/tests/unit/s7/repositories/test_dictionary_repository.py
"""変換用辞書の読み込み(DictionaryRepository)のテスト。小さな辞書(small_dictionary)を使う。"""

import shutil
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from deflit.domain.errors import DictionaryIntegrityError
from deflit.repositories.dictionary_repository import DictionaryRepository
from fixtures import lexicon as lx
from fixtures.sample_wordnet import SmallDictionary


@pytest.fixture(scope="module")
def repo(small_dictionary: SmallDictionary) -> DictionaryRepository:
    return DictionaryRepository.load(small_dictionary.path)


def test_finds_lemmas_by_surface_and_pos(repo: DictionaryRepository) -> None:
    noun = repo.find_lemma("関与", "n")
    verb = repo.find_lemma("関与", "v")
    assert noun is not None
    assert verb is not None
    assert noun.id != verb.id
    assert repo.find_lemma_id("関与", "v") == verb.id
    assert repo.find_lemma("関与", "a") is None
    assert repo.lemma(noun.id) == noun


@pytest.mark.parametrize("lemma_id", [-1, 21])
def test_lemma_out_of_range_is_integrity_error(repo: DictionaryRepository, lemma_id: int) -> None:
    with pytest.raises(DictionaryIntegrityError):
        repo.lemma(lemma_id)


def test_senses_are_in_rank_order(repo: DictionaryRepository) -> None:
    cat = repo.find_lemma_id("猫", "n")
    assert cat is not None
    assert [(s.synset_id, s.rank) for s in repo.senses_of(cat)] == [(lx.CAT, 0), (lx.CAT_BEAST, 1)]
    assert repo.senses_of(9999) == ()


def test_synset_is_decoded_once_and_cached(repo: DictionaryRepository) -> None:
    synset = repo.synset(lx.ANGER)

    assert synset.definition == "人を怒らせる"
    assert [t.surface for t in synset.body] == ["人", "を", "怒ら"]
    assert synset.ending is not None
    assert synset.ending.token.surface == "せる"
    assert repo.synset(lx.ANGER) is synset


def test_missing_synset_is_integrity_error(repo: DictionaryRepository) -> None:
    with pytest.raises(DictionaryIntegrityError):
        repo.synset("99999999-n")


def test_lemmas_of_synset_in_id_order(repo: DictionaryRepository) -> None:
    assert [lemma.surface for lemma in repo.lemmas_of_synset(lx.CAT)] == ["ネコ", "猫"]
    assert repo.lemmas_of_synset("99999999-n") == ()


def test_meta_and_license(repo: DictionaryRepository, small_dictionary: SmallDictionary) -> None:
    assert repo.meta() == small_dictionary.report.meta
    assert repo.wordnet_license() == "テスト用のライセンス文"


def test_missing_file(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        DictionaryRepository.load(tmp_path / "missing.sqlite")
    assert not (tmp_path / "missing.sqlite").exists()


@pytest.mark.parametrize(
    "sql",
    [
        pytest.param(
            "UPDATE meta SET value = '2' WHERE key = 'format_version'", id="format-version"
        ),
        pytest.param("DELETE FROM meta WHERE key = 'synset_count'", id="missing-meta"),
        pytest.param("UPDATE meta SET value = 'x' WHERE key = 'lemma_count'", id="bad-meta"),
        pytest.param(
            "UPDATE meta SET value = '' WHERE key = 'license_wordnet'", id="empty-license"
        ),
        pytest.param("DELETE FROM synset WHERE id = '91000001-n'", id="synset-count"),
        pytest.param("DELETE FROM lemma WHERE id = 19", id="lemma-count"),
        pytest.param("UPDATE lemma SET id = 100 WHERE id = 19", id="lemma-id-gap"),
        pytest.param("UPDATE lemma SET pos = 'a' WHERE id = 19", id="lemma-count-by-pos"),
    ],
)
def test_broken_dictionary_stops_loading(
    small_dictionary: SmallDictionary, tmp_path: Path, sql: str
) -> None:
    # Given: 小さな辞書のコピーを壊す
    copy = _copy_with(small_dictionary, tmp_path, sql)

    # When / Then
    with pytest.raises(DictionaryIntegrityError):
        DictionaryRepository.load(copy)


def test_broken_body_is_found_when_used(small_dictionary: SmallDictionary, tmp_path: Path) -> None:
    # Given: body の不備は読み込みでは見つけない(起動を短くするため。検査は辞書ビルダーが行う)
    copy = _copy_with(
        small_dictionary, tmp_path, "UPDATE synset SET body = '[{}]' WHERE id = '92000005-v'"
    )
    repo = DictionaryRepository.load(copy)

    # When / Then: 使うときに見つける
    with pytest.raises(DictionaryIntegrityError, match="92000005-v の定義文が形式に合いません"):
        repo.synset("92000005-v")


@pytest.mark.parametrize("content", [b"not a database" * 100, b""])
def test_unreadable_file_stops_loading(tmp_path: Path, content: bytes) -> None:
    broken = tmp_path / "deflit-dict.sqlite"
    broken.write_bytes(content)
    with pytest.raises(DictionaryIntegrityError, match="変換用辞書として読めません"):
        DictionaryRepository.load(broken)


def _copy_with(small_dictionary: SmallDictionary, tmp_path: Path, sql: str) -> Path:
    copy = tmp_path / "deflit-dict.sqlite"
    shutil.copy(small_dictionary.path, copy)
    with closing(sqlite3.connect(copy)) as connection:
        connection.execute(sql)
        connection.commit()
    return copy
