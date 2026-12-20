# 流用元: oulipo-s-7@b2c3771 server/src/s7/services/sense_selector.py
"""見出し語の語義から使う1つを選ぶ(SenseSelector)。

機能設計書「2. 語義の選択」。S+7との違い: 自動では選ばない語義(auto_selectable が偽)を飛ばし、
使える語義が無ければNoneを返す。上書き指定(F7)は auto_selectable が偽の語義でも使う。
"""

from deflit.repositories.dictionary_repository import DictionaryRepository


class SenseSelector:
    """語義を選ぶ。"""

    def __init__(self, repository: DictionaryRepository) -> None:
        """変換用辞書を受け取る。"""
        self._repository = repository

    def select(self, lemma_id: int, override: str | None = None) -> str | None:
        """使う語義の概念IDを選ぶ。

        Args:
            lemma_id: 見出し語の番号。
            override: 語義の上書き指定(F7)の概念ID。

        Returns:
            上書きがその見出し語の語義なら上書きを、そうでなければ auto_selectable な語義のうち
            順位が最小のものを返す。使える語義が無ければNone(no_usable_sense)。
        """
        senses = self._repository.senses_of(lemma_id)
        if override is not None and any(sense.synset_id == override for sense in senses):
            return override
        return next((sense.synset_id for sense in senses if sense.auto_selectable), None)
