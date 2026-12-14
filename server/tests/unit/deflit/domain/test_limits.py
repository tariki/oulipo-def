from deflit.domain import limits

# 機能設計書「本文の大きさ」の最悪のケース(text と、除外・語義の指定を上限の個数まで)
_WORST_CASE_BODY_BYTES = 2_000 * 12 + (200 + 200) * 1_300


def test_default_depth_is_within_range() -> None:
    assert limits.DEPTH_MIN <= limits.DEFAULT_DEPTH <= limits.DEPTH_MAX


def test_public_values_match_functional_design() -> None:
    # API仕様の一部(GET /api/v1/meta)のため、意図せず変えたら気付けるように値を固定する
    assert limits.MAX_CHARS == 2_000
    assert (limits.DEPTH_MIN, limits.DEPTH_MAX, limits.DEFAULT_DEPTH) == (1, 5, 3)
    assert limits.MAX_STAGE_CHARS == 100_000
    assert (limits.MAX_EXCLUDED_LEMMAS, limits.MAX_SENSE_OVERRIDES) == (200, 200)
    assert limits.MAX_LEMMA_CHARS == 100
    assert limits.MAX_BODY_BYTES == 1_048_576
    assert (
        limits.TRANSFORM_REQUESTS_PER_MINUTE,
        limits.SENSE_REQUESTS_PER_MINUTE,
        limits.AUXILIARY_REQUESTS_PER_MINUTE,
    ) == (30, 60, 120)
    assert limits.GENERATED_CHARS_PER_MINUTE == 1_000_000


def test_max_body_bytes_accepts_worst_case_within_limits() -> None:
    # Given: 上限内の入力を最も長く書いた場合のバイト数
    # When / Then: 本文の上限より小さい(上限内の入力は413にならない。PRDのF8)
    assert _WORST_CASE_BODY_BYTES < limits.MAX_BODY_BYTES


def test_generated_chars_limit_exceeds_single_transform_maximum() -> None:
    # 1回の変換の最大(深さ1〜4が各上限、深さ5を作りかけ)は、生成した文字数の枠より小さい
    single_maximum = limits.MAX_STAGE_CHARS * limits.DEPTH_MAX
    assert single_maximum < limits.GENERATED_CHARS_PER_MINUTE
