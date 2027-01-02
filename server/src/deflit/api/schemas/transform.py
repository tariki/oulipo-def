# 流用元: oulipo-s-7@b2c3771 server/src/s7/api/schemas/transform.py
"""POST /api/v1/transform のリクエストとレスポンス(機能設計書「変換リクエストとレスポンス」)。

S+7との違い: mode・n の代わりに depth。レスポンスは段(stages)と区切り(segments)。
P1の置き換えない指定(excludedLemmas。F6)と語義の指定(senseOverrides。F7)を受け付ける。
"""

from typing import Annotated, Literal

from pydantic import ConfigDict, Field, field_validator
from pydantic_core import PydanticCustomError

from deflit.api.schemas.base import CamelModel
from deflit.domain import limits
from deflit.domain.token import WordPos
from deflit.domain.transform import TruncationReason, WordStatus

# 単独のサロゲート(U+D800〜U+DFFF)。JSONの \ud800 のような書き方で送れてしまう
_SURROGATE_MIN = 0xD800
_SURROGATE_MAX = 0xDFFF


class LemmaKey(CamelModel):
    """見出し語の指定([P1: F6])。"""

    lemma: str = Field(
        min_length=1,
        max_length=limits.MAX_LEMMA_CHARS,
        description=(
            f"見出し語の表記(1〜{limits.MAX_LEMMA_CHARS}文字)。区切りの lemma をそのまま渡す"
        ),
    )
    pos: WordPos = Field(description="品詞(n: 名詞、v: 動詞、a: 形容詞)。区切りの pos")


class SenseOverride(LemmaKey):
    """語義の指定([P1: F7])。"""

    synset_id: str = Field(
        pattern=r"^[0-9]{8}-[nva]$",
        description="使う概念ID(語義の一覧の synsetId)",
    )


class TransformRequest(CamelModel):
    """変換のリクエスト。型の自動変換はしない(機能設計書「入力の型の厳しさ」)。"""

    # 型を変換しない。知らない項目は無視する(APIの互換性)
    model_config = ConfigDict(strict=True, extra="ignore")

    text: str = Field(
        max_length=limits.MAX_CHARS,
        description=f"1〜{limits.MAX_CHARS:,}文字(Unicodeのコードポイント数)",
    )
    depth: int = Field(
        default=limits.DEFAULT_DEPTH,
        ge=limits.DEPTH_MIN,
        le=limits.DEPTH_MAX,
        description=f"{limits.DEPTH_MIN}〜{limits.DEPTH_MAX}のJSONの整数。省略時は{limits.DEFAULT_DEPTH}",
    )
    excluded_lemmas: list[LemmaKey] = Field(
        default_factory=list,
        max_length=limits.MAX_EXCLUDED_LEMMAS,
        description=(
            f"[P1: F6] 置き換えない見出し語(最大{limits.MAX_EXCLUDED_LEMMAS}個)。"
            "どの段に現れても置き換えず、状態を excluded にする。"
            "辞書に無い見出し語は使わず、meta.ignoredExcludedLemmas で知らせる"
        ),
    )
    sense_overrides: list[SenseOverride] = Field(
        default_factory=list,
        max_length=limits.MAX_SENSE_OVERRIDES,
        description=(
            f"[P1: F7] 見出し語ごとに使う語義(最大{limits.MAX_SENSE_OVERRIDES}個)。どの段に現れても"
            "その語義の定義文で置き換える。同じ見出し語への指定は後のものを使う。辞書に無い見出し語や、"
            "その見出し語の語義でない概念は使わず、meta.ignoredSenseOverrides で知らせる。"
            "excludedLemmas の見出し語への指定は使わない(除外が優先)"
        ),
    )

    @field_validator("text")
    @classmethod
    def _check_text(cls, text: str) -> str:
        # メッセージに本文を入れない(docs/development-guidelines.md「入力文を残さない」)
        if any(_SURROGATE_MIN <= ord(c) <= _SURROGATE_MAX for c in text):
            raise PydanticCustomError("lone_surrogate", "text has a lone surrogate")
        if text == "" or text.isspace():
            raise PydanticCustomError("text_empty", "text is empty")
        return text


# 応答は response_model_exclude_unset=True で返す(区切りの lemma・origin などを、値があるときだけ
# 入れるため。機能設計書「ErrorHandler」の注記)


class TextSegment(CamelModel):
    """語以外の文字列の区切り。"""

    type: Literal["text"] = "text"
    text: str
    origin: int | None = Field(
        default=None, description="前の段のどの語(wordIndex)の定義文から来たか"
    )


class WordSegment(CamelModel):
    """語の区切り。"""

    type: Literal["word"] = "word"
    word_index: int = Field(description="この段の中の語の通し番号(0始まり)")
    text: str = Field(description="この段での表記(活用した形)")
    pos: WordPos
    lemma: str | None = Field(default=None, description="引き当てた見出し語。辞書に無ければ無い")
    status: WordStatus = Field(description="この語が、次の段でどうなったか")
    synset_id: str | None = Field(default=None, description="次の段で使った語義(replaced のとき)")
    representative_lemma: str | None = Field(
        default=None, description="synsetId の概念の代表語(系譜の表示用。replaced のとき)"
    )
    origin: int | None = Field(default=None, description="前の段のどの語の定義文から来たか")
    carried_from: int | None = Field(
        default=None, description="前の段で置き換わらずに引き継がれた語なら、前の段での wordIndex"
    )


Segment = Annotated[TextSegment | WordSegment, Field(discriminator="type")]


class Stage(CamelModel):
    """1つの段。"""

    depth: int = Field(description="0が原文")
    text: str = Field(description="この段の文章(segments の text を順につなげたもの)")
    char_count: int = Field(description="text のコードポイント数")
    segments: list[Segment]


class Truncation(CamelModel):
    """打ち切りの情報。"""

    depth: int = Field(description="作らなかった最初の段の深さ(reachedDepth + 1)")
    reason: TruncationReason
    max_stage_chars: int


class StageCounts(CamelModel):
    """深さ0→1の置き換えの集計。"""

    word_count: int
    excluded_count: int
    replaced_count: int
    cannot_inflect_count: int
    inflectable_count: int = Field(description="動詞・形容詞で、活用の判定まで進んだ語の数")


class TransformMeta(CamelModel):
    """変換のメタ情報。"""

    depth: int = Field(description="指定された深さ")
    reached_depth: int = Field(description="作れた最も深い段の深さ")
    truncation: Truncation | None
    first_stage: StageCounts
    ignored_excluded_lemmas: list[LemmaKey] = Field(description="[P1: F6] 使わなかった指定")
    ignored_sense_overrides: list[SenseOverride] = Field(description="[P1: F7] 使わなかった指定")
    dictionary_version: str
    attribution: str = Field(description="辞書データの出典とライセンス表示")


class TransformResponse(CamelModel):
    """変換のレスポンス。"""

    stages: list[Stage] = Field(
        description="深さ0(原文)から、作れた最も深い段まで。長さは reachedDepth + 1"
    )
    meta: TransformMeta
