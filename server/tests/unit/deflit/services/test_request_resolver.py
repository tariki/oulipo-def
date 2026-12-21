"""見出し語の指定の解決(RequestResolver。機能設計書「8. 除外と語義の指定の検証」)。"""

from deflit.repositories.dictionary_repository import DictionaryRepository
from deflit.services.request_resolver import LemmaRef, RequestResolver
from fixtures.sample_wordnet import SmallDictionary


def test_resolves_lemmas_and_ignores_unknown(small_dictionary: SmallDictionary) -> None:
    # Given
    repository = DictionaryRepository.load(small_dictionary.path)
    resolver = RequestResolver(repository)
    cat = LemmaRef("猫", "n")
    run = LemmaRef("走る", "v")
    unknown = LemmaRef("存在しない語", "n")
    wrong_pos = LemmaRef("猫", "v")

    # When: 重複と、辞書に無い見出し語・品詞違いを含む
    resolved = resolver.resolve_excluded([cat, unknown, run, cat, wrong_pos, unknown])

    # Then: 番号に直し、使えない指定は指定の順に1つずつ返す
    assert resolved.lemma_ids == frozenset(
        {repository.find_lemma_id("猫", "n"), repository.find_lemma_id("走る", "v")}
    )
    assert resolved.ignored == (unknown, wrong_pos)


def test_empty(small_dictionary: SmallDictionary) -> None:
    resolver = RequestResolver(DictionaryRepository.load(small_dictionary.path))

    resolved = resolver.resolve_excluded([])

    assert resolved.lemma_ids == frozenset()
    assert resolved.ignored == ()
