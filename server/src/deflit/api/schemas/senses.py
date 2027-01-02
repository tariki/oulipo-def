# 流用元: oulipo-s-7@b2c3771 server/src/s7/api/schemas/senses.py
"""POST /api/v1/senses のリクエストとレスポンス([P1: F7])。

S+7との違い: 見出し語をクエリではなく本文で受け取り(URLに見出し語を残さないため)、品詞と
autoSelectable を加える。
"""

from pydantic import ConfigDict, Field

from deflit.api.schemas.base import CamelModel
from deflit.domain import limits
from deflit.domain.token import WordPos


class SenseListRequest(CamelModel):
    """語義の一覧のリクエスト。型の自動変換はしない。"""

    model_config = ConfigDict(strict=True, extra="ignore")

    lemma: str = Field(
        min_length=1,
        max_length=limits.MAX_LEMMA_CHARS,
        description=(
            f"見出し語の表記(1〜{limits.MAX_LEMMA_CHARS}文字)。区切りの lemma をそのまま渡す"
            "(表記の完全一致で引く)"
        ),
    )
    pos: WordPos = Field(description="品詞(n: 名詞、v: 動詞、a: 形容詞)。区切りの pos")


class SenseItemSchema(CamelModel):
    """語義の1件。"""

    synset_id: str
    rank: int = Field(description="語義の順位(0が最もよく使われる語義)")
    definition: str = Field(description="定義文(変換で差し込むのと同じ、先頭の文)")
    lemmas: list[str] = Field(description="その概念の日本語の見出し語")
    auto_selectable: bool = Field(
        description=(
            "自動で選ばれる語義か。置換先から除外する語を定義文に含むなら false(指定すれば使える)"
        )
    )


class SenseListResponse(CamelModel):
    """見出し語の語義の一覧(rank の順)。"""

    lemma: str
    pos: WordPos
    senses: list[SenseItemSchema]
