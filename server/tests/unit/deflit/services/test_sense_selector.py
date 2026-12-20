"""語義の選択(SenseSelector)のテスト。小さな辞書(small_dictionary)を使う。"""

import pytest

from deflit.repositories.dictionary_repository import DictionaryRepository
from deflit.services.sense_selector import SenseSelector
from fixtures import lexicon as lx
from fixtures.sample_wordnet import SmallDictionary


@pytest.fixture(scope="module")
def repo(small_dictionary: SmallDictionary) -> DictionaryRepository:
    return DictionaryRepository.load(small_dictionary.path)


@pytest.fixture(scope="module")
def selector(repo: DictionaryRepository) -> SenseSelector:
    return SenseSelector(repo)


def _id(repo: DictionaryRepository, surface: str, pos: str = "n") -> int:
    lemma_id = repo.find_lemma_id(surface, pos)  # type: ignore[arg-type]
    assert lemma_id is not None
    return lemma_id


def test_selects_rank_zero(repo: DictionaryRepository, selector: SenseSelector) -> None:
    assert selector.select(_id(repo, "猫")) == lx.CAT
    assert selector.select(_id(repo, "犬")) == lx.DOG_SPY


def test_skips_senses_not_auto_selectable(
    repo: DictionaryRepository, selector: SenseSelector
) -> None:
    # 謎の順位0は定義文が空、走るの順位1は除外リストの語を含む
    assert selector.select(_id(repo, "謎")) == lx.MYSTERY
    assert selector.select(_id(repo, "走る", "v")) == lx.RUN


def test_override_uses_lemmas_own_sense_even_if_not_auto_selectable(
    repo: DictionaryRepository, selector: SenseSelector
) -> None:
    assert selector.select(_id(repo, "猫"), lx.CAT_BEAST) == lx.CAT_BEAST
    assert selector.select(_id(repo, "走る", "v"), lx.FLEE) == lx.FLEE  # 利用者が意図して選ぶ


def test_override_of_other_lemmas_sense_is_not_used(
    repo: DictionaryRepository, selector: SenseSelector
) -> None:
    assert selector.select(_id(repo, "猫"), lx.DOG) == lx.CAT


def test_no_usable_sense_is_none(selector: SenseSelector) -> None:
    assert selector.select(9999) is None
