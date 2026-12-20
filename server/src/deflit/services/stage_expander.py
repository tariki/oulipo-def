"""ある段の Token の列から、次の段の Token の列を作る(StageExpander)。

機能設計書「6. 段の展開」の手順2・3。語ごとに、語義を選び、定義文を取り出し、末尾を活用させて
差し込む。2段目以降は形態素解析をせず、Token の列を差し替えるだけ。
"""

from collections.abc import Mapping
from dataclasses import dataclass, replace
from typing import Final

from deflit.domain.dictionary import Synset
from deflit.domain.limits import MAX_STAGE_CHARS
from deflit.domain.token import Token
from deflit.domain.transform import (
    ExpansionResult,
    StageToken,
    StageTokens,
    WordOutcome,
    WordStatus,
)
from deflit.repositories.dictionary_repository import DictionaryRepository
from deflit.services.form_classifier import classify_form
from deflit.services.inflector import Inflector
from deflit.services.sense_selector import SenseSelector


@dataclass(frozen=True, slots=True)
class _Replacement:
    """1つの語の置き換えの結果。"""

    outcome: WordOutcome
    tokens: tuple[Token, ...]  # 差し込む Token。置き換えなければ元の語だけ
    next_token: Token | None = None  # 後ろのテキストの Token の付け替え
    drop_next: bool = False


# 辞書形の Sudachi の活用形の名前(名詞の位置に入った末尾の語の form を決めるため)
_TERMINAL: Final = "終止形-一般"
_ATTRIBUTIVE: Final = "連体形-一般"
# 直後がこれらなら、辞書形の動詞・形容詞は連体形(「消える音」)
_NOUN_POS1: Final = frozenset({"名詞", "代名詞", "接尾辞"})


class StageExpander:
    """段を1つ展開する。"""

    def __init__(
        self,
        repository: DictionaryRepository,
        selector: SenseSelector,
        inflector: Inflector,
        max_stage_chars: int = MAX_STAGE_CHARS,
    ) -> None:
        """展開に使う部品を受け取る。

        Args:
            repository: 変換用辞書。
            selector: 語義の選択。
            inflector: 活用の合わせ。
            max_stage_chars: 1段の文字数の上限(PRDのF3)。超えたら段を作らない。
        """
        self._repository = repository
        self._selector = selector
        self._inflector = inflector
        self._max_stage_chars = max_stage_chars

    def expand(
        self,
        stage: StageTokens,
        excluded: frozenset[int],
        sense_overrides: Mapping[int, str],
    ) -> ExpansionResult:
        """次の段を作る。

        Args:
            stage: 前の段。
            excluded: 置き換えない見出し語の番号(F6)。
            sense_overrides: 見出し語の番号 → 使う語義の概念ID(F7)。

        Returns:
            展開の結果。次の段の文字数が上限を超えたら next_stage はNone(作るのをやめる)。
        """
        outcomes: list[WordOutcome] = []
        tokens: list[StageToken] = []
        chars = 0
        pending: _Replacement | None = None  # 直前の語の置き換えによる、後ろの語の付け替え
        for position, current in enumerate(stage.tokens):
            token = current.token
            word = token.word
            if word is None:
                kept = _carry_text(token, pending)
                pending = None
                if kept is not None:
                    tokens.append(StageToken(kept, None, None))
                    chars += len(kept.surface)
            else:
                word_index = len(outcomes)
                following = _next_token(stage, position)
                replacement = self._replace(token, following, excluded, sense_overrides)
                outcomes.append(replacement.outcome)
                pending = replacement
                if replacement.outcome.status == "replaced":
                    new = [StageToken(t, word_index, None) for t in replacement.tokens]
                else:
                    new = [StageToken(token, None, word_index)]
                tokens.extend(new)
                chars += sum(_char_count(t.token) for t in new)
            if chars > self._max_stage_chars:
                return ExpansionResult(tuple(outcomes), None, chars)
        next_stage = StageTokens(depth=stage.depth + 1, tokens=tuple(tokens), char_count=chars)
        return ExpansionResult(tuple(outcomes), next_stage, chars)

    def _replace(
        self,
        token: Token,
        following: Token | None,
        excluded: frozenset[int],
        sense_overrides: Mapping[int, str],
    ) -> _Replacement:
        """語の状態を決め、差し込む Token を作る(機能設計書「6.」手順2の判定の順)。"""
        word = token.word
        assert word is not None  # noqa: S101  呼び出し側で語だけを渡す
        synset = self._choose_synset(word.lemma_id, excluded, sense_overrides)
        if isinstance(synset, str):
            return _kept(token, synset)
        outcome = WordOutcome("replaced", synset.id, synset.representative_lemma)
        if word.pos == "n":
            # 機能設計書「3. 名詞の置き換え」: body と ending をそのままつなげる
            ending = (
                () if synset.ending is None else (_in_noun_slot(synset.ending.token, following),)
            )
            return _Replacement(outcome, (*synset.body, *ending))
        previous = synset.body[-1] if synset.body else None
        inflection = self._inflector.inflect(synset.ending, word, following, previous)
        if inflection is None:
            return _kept(token, "cannot_inflect")
        return _Replacement(
            outcome,
            (*synset.body, *inflection.tokens),
            next_token=inflection.next_token,
            drop_next=inflection.drop_next,
        )

    def _choose_synset(
        self, lemma_id: int | None, excluded: frozenset[int], sense_overrides: Mapping[int, str]
    ) -> Synset | WordStatus:
        """手順2の1〜3。使う概念か、置き換えない理由の状態を返す。"""
        if lemma_id is not None and lemma_id in excluded:
            return "excluded"
        if lemma_id is None:
            return "not_in_dictionary"
        synset_id = self._selector.select(lemma_id, sense_overrides.get(lemma_id))
        if synset_id is None:
            return "no_usable_sense"
        synset = self._repository.synset(synset_id)
        if not synset.body and synset.ending is None:
            # 定義文が空の語義(上書きでだけ選ばれる)は、差し込むものが無いため置き換えない
            return "no_usable_sense"
        return synset


def _kept(token: Token, status: WordStatus) -> _Replacement:
    """置き換えなかった語。そのまま引き継ぐ。"""
    return _Replacement(WordOutcome(status, None, None), (token,))


def _carry_text(token: Token, pending: _Replacement | None) -> Token | None:
    """テキストの Token を引き継ぐ。直前の語の置き換えで除く・付け替えるなら反映する。"""
    if pending is None:
        return token
    if pending.drop_next:
        return None
    return pending.next_token or token


def _next_token(stage: StageTokens, position: int) -> Token | None:
    following = position + 1
    return stage.tokens[following].token if following < len(stage.tokens) else None


def _char_count(token: Token) -> int:
    return len(token.display_surface)


def _in_noun_slot(ending: Token, following: Token | None) -> Token:
    """名詞の位置に辞書形のまま入る末尾の語の form を、直後の語から決め直す。

    機能設計書「3. 名詞の置き換え」。末尾が動詞・形容詞の語なら、ステップ1の規則(classify_form)
    で決める(辞書形のため、直後が名詞なら attributive、それ以外は terminal)。決められなければ
    unsupported(次の段で cannot_inflect になる)。
    """
    word = ending.word
    if word is None or word.conj is None:
        return ending
    next_morph = following.morph if following is not None else None
    conj_form = (
        _ATTRIBUTIVE if next_morph is not None and next_morph.pos1 in _NOUN_POS1 else _TERMINAL
    )
    return replace(ending, word=replace(word, form=classify_form(word.conj, conj_form, next_morph)))
