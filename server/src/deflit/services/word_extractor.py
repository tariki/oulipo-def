"""文章から置換対象の語(名詞・動詞・形容詞)の候補を見つけ、Token の列にする(WordExtractor)。

機能設計書「1. 語の抽出」の実装。辞書ビルダーが定義文を解析するときにも同じものを使う
(入力文と定義文で語の見つけ方をそろえるため)。変えたら辞書のバージョンを上げる。
"""

from collections.abc import Sequence
from typing import Final

from deflit.adapters.tokenizer import Tokenizer
from deflit.domain.dictionary import LemmaIndex
from deflit.domain.text import Morpheme
from deflit.domain.token import ConjClass, MorphInfo, Token, WordInfo, WordPos
from deflit.services.form_classifier import classify_form
from deflit.services.noun_matcher import NounMatch, is_noun_candidate, is_sahen_noun, merge_longest
from deflit.services.sudachi_names import COPULA_CONJ_TYPE, conj_class_of

# 複合動詞として1回に試す形態素の数の上限(機能設計書「1.」ステップ3)
MAX_COMPOUND_VERB_MORPHEMES: Final = 4
_NON_INDEPENDENT: Final = "非自立可能"
_AUXILIARY_STEM: Final = "助動詞語幹"
_SURU: Final = "する"


class WordExtractor:
    """文章を、置換対象の語の候補とテキストの Token の列にする。"""

    def __init__(self, tokenizer: Tokenizer, index: LemmaIndex) -> None:
        """形態素解析と、見出し語の引き当てを受け取る。

        Args:
            tokenizer: 形態素解析(モードA)。
            index: 表記と品詞から見出し語を引く。
        """
        self._tokenizer = tokenizer
        self._index = index

    def extract(self, text: str) -> tuple[Token, ...]:
        """文章を Token の列にする。

        Args:
            text: 入力文か定義文。

        Returns:
            Token の列。表記(形状詞の語は copula の表記も)をつなげると text に戻る。
            テキストの Token は形態素1つ。
        """
        morphemes = self._tokenizer.tokenize(text)
        tokens: list[Token] = []
        i = 0
        while i < len(morphemes):
            # 機能設計書「規則を当てはめる順」: 名詞 → 動詞 → 形状詞 + 「だ」 → 形容詞 → テキスト
            if is_noun_candidate(morphemes[i]):
                i = self._take_nouns(morphemes, i, tokens)
                continue
            word, length = self._match_word(morphemes, i)
            tokens.append(_text_token(morphemes[i]) if word is None else word)
            i += length
        return tuple(tokens)

    def _take_nouns(self, morphemes: Sequence[Morpheme], start: int, tokens: list[Token]) -> int:
        """候補区間を名詞にまとめて tokens に足し、次の位置を返す(最後の名詞はサ変動詞にしうる)。"""
        end = start
        while end < len(morphemes) and is_noun_candidate(morphemes[end]):
            end += 1
        items = merge_longest(morphemes[start:end], self._index)
        last = items[-1]
        if isinstance(last, NounMatch) and _is_followed_by_suru(last, morphemes, end):
            # 区間の最後の名詞 + 「する」はサ変動詞の候補(名詞にはしない)
            tokens.extend(_noun_or_text(item) for item in items[:-1])
            tokens.append(self._sahen_verb(last, morphemes, end))
            return end + 1
        tokens.extend(_noun_or_text(item) for item in items)
        return end

    def _match_word(self, morphemes: Sequence[Morpheme], i: int) -> tuple[Token | None, int]:
        """位置 i から始まる動詞・形状詞 + 「だ」・形容詞の語と、その形態素の数。"""
        m = morphemes[i]
        if m.pos1 == "動詞" and m.pos[1] != _NON_INDEPENDENT:
            return self._verb(morphemes, i)
        if m.pos1 == "形状詞" and m.pos[1] != _AUXILIARY_STEM:
            word = self._adjectival_noun(morphemes, i)
            return word, 2 if word is not None else 1
        if m.pos1 == "形容詞" and m.pos[1] != _NON_INDEPENDENT:
            lemma_id = self._lookup_inflected(m, "a")
            return self._inflected_word(morphemes, range(i, i + 1), "a", lemma_id), 1
        return None, 1

    def _verb(self, morphemes: Sequence[Morpheme], i: int) -> tuple[Token | None, int]:
        """複合動詞の最長一致。無ければ単独の動詞。"""
        end = i + 1
        while (
            end < len(morphemes)
            and end - i < MAX_COMPOUND_VERB_MORPHEMES
            and morphemes[end - 1].conj_form.startswith("連用形")
            and morphemes[end].pos1 == "動詞"
        ):
            end += 1
        # 長い方から試し、無ければ先頭の動詞だけを単独の動詞にする(機能設計書「1.」ステップ3)
        for last in range(end - 1, i, -1):
            key = "".join(m.surface for m in morphemes[i:last]) + morphemes[last].dictionary_form
            lemma_id = self._index.find_lemma_id(key, "v")
            if lemma_id is not None:
                word = self._inflected_word(morphemes, range(i, last + 1), "v", lemma_id, key)
                # 末尾の活用型が表に無ければ語にせず、先頭の形態素だけをテキストにする
                return word, (last - i + 1) if word is not None else 1
        lemma_id = self._lookup_inflected(morphemes[i], "v")
        return self._inflected_word(morphemes, range(i, i + 1), "v", lemma_id), 1

    def _sahen_verb(self, noun: NounMatch, morphemes: Sequence[Morpheme], suru: int) -> Token:
        """サ変可能の名詞 + 「する」を1つの動詞の語にする。"""
        lemma_id = self._find_first(noun.surface, noun.surface + _SURU, pos="v")
        surface = noun.surface + morphemes[suru].surface
        word = WordInfo(
            pos="v",
            lemma_id=lemma_id,
            form=classify_form("sahen", morphemes[suru].conj_form, _morph_at(morphemes, suru + 1)),
            conj="sahen",
            base=noun.surface + _SURU,
        )
        return Token(surface, word, MorphInfo.of(morphemes[suru]))

    def _adjectival_noun(self, morphemes: Sequence[Morpheme], i: int) -> Token | None:
        """形状詞 + 活用型「助動詞-ダ」の助動詞。助動詞は copula に持つ。"""
        head = morphemes[i]
        copula = morphemes[i + 1] if i + 1 < len(morphemes) else None
        if copula is None or copula.conj_type != COPULA_CONJ_TYPE:
            return None
        word = WordInfo(
            pos="a",
            lemma_id=self._find_first(head.surface, head.normalized_form, pos="a"),
            form=classify_form("adjectival_noun", copula.conj_form, _morph_at(morphemes, i + 2)),
            conj="adjectival_noun",
            base=head.dictionary_form,
            copula=_text_token(copula),
        )
        return Token(head.surface, word, MorphInfo.of(head))

    def _inflected_word(
        self,
        morphemes: Sequence[Morpheme],
        span: range,
        pos: WordPos,
        lemma_id: int | None,
        base: str | None = None,
    ) -> Token | None:
        """morphemes[span] を1つの動詞・形容詞の語にする。活用型が表に無ければNone。

        Args:
            morphemes: 形態素の列。
            span: 語になる形態素の範囲(複合動詞なら複数)。
            pos: 品詞。
            lemma_id: 引き当てた見出し語の番号。
            base: 活用の基になる表記。省けば先頭の形態素の辞書形。
        """
        tail = morphemes[span[-1]]
        conj: ConjClass | None = conj_class_of(tail.conj_type)
        if conj is None:
            return None
        word = WordInfo(
            pos=pos,
            lemma_id=lemma_id,
            form=classify_form(conj, tail.conj_form, _morph_at(morphemes, span[-1] + 1)),
            conj=conj,
            base=base or morphemes[span[0]].dictionary_form,
        )
        surface = "".join(morphemes[k].surface for k in span)
        return Token(surface, word, MorphInfo.of(tail))

    def _lookup_inflected(self, m: Morpheme, pos: WordPos) -> int | None:
        """動詞・形容詞の見出し語を、辞書形 → 正規化表記の順に引く。"""
        return self._find_first(m.dictionary_form, m.normalized_form, pos=pos)

    def _find_first(self, *surfaces: str, pos: WordPos) -> int | None:
        """表記を順に引き、最初に見つかった見出し語の番号を返す。"""
        for surface in dict.fromkeys(surfaces):
            lemma_id = self._index.find_lemma_id(surface, pos)
            if lemma_id is not None:
                return lemma_id
        return None


def _is_followed_by_suru(noun: NounMatch, morphemes: Sequence[Morpheme], end: int) -> bool:
    """名詞の最後の形態素がサ変可能で、直後が動詞「する」(活用形は問わない)か。"""
    following = morphemes[end] if end < len(morphemes) else None
    return (
        is_sahen_noun(noun.morphemes[-1])
        and following is not None
        and following.pos1 == "動詞"
        and following.dictionary_form == _SURU
    )


def _noun_or_text(item: NounMatch | Morpheme) -> Token:
    if isinstance(item, NounMatch):
        word = WordInfo(pos="n", lemma_id=item.lemma_id)
        return Token(item.surface, word, MorphInfo.of(item.morphemes[-1]))
    return _text_token(item)


def _text_token(m: Morpheme) -> Token:
    return Token(m.surface, None, MorphInfo.of(m))


def _morph_at(morphemes: Sequence[Morpheme], i: int) -> MorphInfo | None:
    """位置 i の形態素の品詞の情報。文末ならNone。"""
    return MorphInfo.of(morphemes[i]) if i < len(morphemes) else None
