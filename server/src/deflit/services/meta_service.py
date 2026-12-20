# 流用元: oulipo-s-7@b2c3771 server/src/s7/services/meta_service.py
"""辞書のメタ情報、入力の上限、利用制限、出典をまとめる(MetaService)。

機能設計書「GET /api/v1/meta」。S+7との違い: N の代わりに深さと1段の上限、回数の枠を3つ、
文字数の枠を生成した文字数にする。
"""

from dataclasses import dataclass
from typing import Final

from deflit.domain import limits

# 出典の短い表記とライセンス全文の場所(docs/architecture.md「ライセンスとクレジット」)。
# APIの応答(meta.attribution)と GET /api/v1/meta で返す。出力の大部分が日本語WordNetの定義文のため、
# 結果を公開する場合はこの表示を添えてもらう(PRDの「ライセンスとクレジット」)
# 文言は docs/architecture.md「ライセンスとクレジット」のとおり
ATTRIBUTION: Final = (
    "日本語WordNet 1.1(© 2009-2011 NICT、© 2012-2020 Francis Bond ほか)、"
    "SudachiDict(© Works Applications Co., Ltd.、Apache License 2.0)を使用しています。"
    "結果を公開する場合は、この出典も記載してください。ライセンス全文: /about#credits"
)


@dataclass(frozen=True, slots=True)
class Limits:
    """入力の上限と利用制限の値(MetaResponse.limits)。"""

    max_chars: int
    depth_min: int
    depth_max: int
    depth_default: int
    max_stage_chars: int
    max_excluded_lemmas: int
    max_sense_overrides: int
    transform_requests_per_minute: int
    sense_requests_per_minute: int
    auxiliary_requests_per_minute: int
    generated_chars_per_minute: int


@dataclass(frozen=True, slots=True)
class MetaInfo:
    """辞書のバージョン、上限、出典。"""

    dictionary_version: str
    limits: Limits
    attribution: str


LIMITS: Final = Limits(
    max_chars=limits.MAX_CHARS,
    depth_min=limits.DEPTH_MIN,
    depth_max=limits.DEPTH_MAX,
    depth_default=limits.DEFAULT_DEPTH,
    max_stage_chars=limits.MAX_STAGE_CHARS,
    max_excluded_lemmas=limits.MAX_EXCLUDED_LEMMAS,
    max_sense_overrides=limits.MAX_SENSE_OVERRIDES,
    transform_requests_per_minute=limits.TRANSFORM_REQUESTS_PER_MINUTE,
    sense_requests_per_minute=limits.SENSE_REQUESTS_PER_MINUTE,
    auxiliary_requests_per_minute=limits.AUXILIARY_REQUESTS_PER_MINUTE,
    generated_chars_per_minute=limits.GENERATED_CHARS_PER_MINUTE,
)


class MetaService:
    """メタ情報。"""

    def __init__(self, dictionary_version: str) -> None:
        """変換用辞書のバージョンを受け取る。"""
        self._dictionary_version = dictionary_version

    def meta(self) -> MetaInfo:
        """辞書のバージョン、上限、出典を返す。"""
        return MetaInfo(
            dictionary_version=self._dictionary_version, limits=LIMITS, attribution=ATTRIBUTION
        )
