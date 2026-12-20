"""定義文の末尾の語から Ending を作る(EndingClass の判定)。辞書ビルダーと共有する。

機能設計書「4. 活用の合わせ」ステップ2と「5. 定義文の事前解析」の手順5。判定は Sudachi の名前の
対応表(sudachi_names.py)で行う。
"""

from dataclasses import replace

from deflit.domain.dictionary import Ending
from deflit.domain.token import Token
from deflit.services.sudachi_names import ending_class_of, godan_row_of

# 活用しない語の活用型(Sudachiの名前)
_NOT_CONJUGATED = "*"


def classify_ending(token: Token) -> Ending:
    """定義文の末尾の Token から Ending を作る。

    - 種類: 形状詞の語(後ろに「だ」の系列を持つ語)は、その「だ」の活用型で決める(「…が立派だ」は
      copula)。それ以外は Token の品詞と活用型で決める
    - 表記: 辞書形にする(機能設計書「Ending」)。語は辞書形(base)にし、活用形(form)は持たない
      (置き換えるときに決める)。形状詞の語の「だ」も辞書形にする。活用するテキスト(助動詞など)は
      辞書形、活用しないテキスト(名詞・助詞・記号)はそのまま

    Args:
        token: 定義文を解析した Token の列の、最後の Token。

    Returns:
        末尾の語。
    """
    word = token.word
    copula = word.copula if word is not None else None
    morph = copula.morph if copula is not None else token.morph
    ending_class = ending_class_of(morph.pos1, morph.conj_type)
    godan_row = godan_row_of(morph.conj_type) if ending_class == "godan" else None
    return Ending(token=_to_dictionary_form(token), ending_class=ending_class, godan_row=godan_row)


def _to_dictionary_form(token: Token) -> Token:
    word = token.word
    if word is None:
        if token.morph.conj_type == _NOT_CONJUGATED:
            return token
        return replace(token, surface=token.morph.dictionary_form)
    copula = word.copula
    if copula is not None:
        # 形状詞の表記は活用しないため、そのまま。後ろの「だ」の系列だけを辞書形にする
        return replace(token, word=replace(word, form=None, copula=_to_dictionary_form(copula)))
    surface = word.base if word.base is not None else token.surface
    return replace(token, surface=surface, word=replace(word, form=None))
