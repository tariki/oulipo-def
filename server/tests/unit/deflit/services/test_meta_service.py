# 流用元: oulipo-s-7@b2c3771 server/tests/unit/s7/services/test_meta_service.py
from deflit.domain import limits
from deflit.services.meta_service import ATTRIBUTION, MetaService


def test_meta_returns_version_limits_and_attribution() -> None:
    meta = MetaService("2026.12.0").meta()

    assert meta.dictionary_version == "2026.12.0"
    assert meta.limits.max_chars == limits.MAX_CHARS == 2_000
    assert (meta.limits.depth_min, meta.limits.depth_max, meta.limits.depth_default) == (1, 5, 3)
    assert meta.limits.max_stage_chars == 100_000
    assert (
        meta.limits.transform_requests_per_minute,
        meta.limits.sense_requests_per_minute,
        meta.limits.auxiliary_requests_per_minute,
    ) == (30, 60, 120)
    assert meta.limits.generated_chars_per_minute == 1_000_000
    assert meta.attribution == ATTRIBUTION
    # docs/architecture.md「ライセンスとクレジット」の文言
    assert ATTRIBUTION == (
        "日本語WordNet 1.1(© 2009-2011 NICT、© 2012-2020 Francis Bond ほか)、"
        "SudachiDict(© Works Applications Co., Ltd.、Apache License 2.0)を使用しています。"
        "結果を公開する場合は、この出典も記載してください。ライセンス全文: /about#credits"
    )
