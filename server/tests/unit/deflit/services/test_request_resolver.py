"""見出し語の指定の解決(RequestResolver。機能設計書「8. 除外と語義の指定の検証」)。"""

from deflit.repositories.dictionary_repository import DictionaryRepository
from deflit.services.request_resolver import LemmaRef, RequestResolver, SenseRef
from fixtures import lexicon as lx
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


def test_resolves_overrides(small_dictionary: SmallDictionary) -> None:
    # Given
    repository = DictionaryRepository.load(small_dictionary.path)
    resolver = RequestResolver(repository)
    cat_id = repository.find_lemma_id("猫", "n")
    run_id = repository.find_lemma_id("走る", "v")
    assert cat_id is not None
    assert run_id is not None
    first = SenseRef("猫", "n", lx.CAT)
    later = SenseRef("猫", "n", lx.CAT_BEAST)
    not_its_sense = SenseRef("走る", "v", lx.CAT)
    unknown = SenseRef("存在しない語", "n", lx.CAT)
    for_excluded = SenseRef("走る", "v", lx.FLEE)

    # When: 同じ見出し語への2つの指定、その見出し語の語義でない概念、辞書に無い見出し語、
    # 除外した見出し語
    resolved = resolver.resolve_overrides(
        [first, not_its_sense, later, unknown, unknown], excluded=frozenset()
    )
    with_excluded = resolver.resolve_overrides([for_excluded, later], excluded=frozenset({run_id}))

    # Then: 後の指定を使い、使えない指定は指定の順に1つずつ返す。除外した見出し語への指定は
    # 黙って使わない
    assert resolved.by_lemma_id == {cat_id: lx.CAT_BEAST}
    assert resolved.ignored == (not_its_sense, unknown)
    assert with_excluded.by_lemma_id == {cat_id: lx.CAT_BEAST}
    assert with_excluded.ignored == ()
