"""語義の一覧(SenseService。機能設計書「SenseService」)。"""

import pytest

from deflit.domain.errors import LemmaNotFoundError
from deflit.repositories.dictionary_repository import DictionaryRepository
from deflit.services.sense_service import SenseService
from fixtures import lexicon as lx
from fixtures.sample_wordnet import SmallDictionary


def test_lists_senses_in_rank_order(small_dictionary: SmallDictionary) -> None:
    repository = DictionaryRepository.load(small_dictionary.path)
    service = SenseService(repository)
    lemma_id = repository.find_lemma_id("猫", "n")
    assert lemma_id is not None
    expected = repository.senses_of(lemma_id)

    result = service.list_senses("猫", "n")

    assert (result.lemma, result.pos) == ("猫", "n")
    assert [s.synset_id for s in result.senses] == [s.synset_id for s in expected]
    assert [s.rank for s in result.senses] == sorted(s.rank for s in result.senses)
    first = result.senses[0]
    assert first.definition == repository.synset(first.synset_id).definition
    assert "猫" in first.lemmas
    assert [s.auto_selectable for s in result.senses] == [s.auto_selectable for s in expected]


@pytest.mark.parametrize(("surface", "pos"), [("存在しない語", "n"), ("猫", "v")])
def test_unknown_lemma_raises(small_dictionary: SmallDictionary, surface: str, pos: str) -> None:
    service = SenseService(DictionaryRepository.load(small_dictionary.path))

    with pytest.raises(LemmaNotFoundError):
        service.list_senses(surface, pos)  # type: ignore[arg-type]


def test_non_auto_selectable_senses_are_listed(small_dictionary: SmallDictionary) -> None:
    # 走るの語義 FLEE は定義文に除外リストの語を含み、自動では選ばれないが一覧には出す(PRDのF7)
    result = SenseService(DictionaryRepository.load(small_dictionary.path)).list_senses("走る", "v")

    by_id = {s.synset_id: s for s in result.senses}
    assert by_id[lx.FLEE].auto_selectable is False
    assert by_id[lx.RUN].auto_selectable is True
