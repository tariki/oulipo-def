# 流用元: oulipo-s-7@b2c3771 server/tests/performance/test_transform_50000.py
"""性能テスト(マーカー performance。本物の変換用辞書が必要)。

入力2,000文字・深さ5の変換の処理(TransformService。語の抽出と段の展開)の時間を測り、
95パーセンタイルが上限以内であることを確かめる(docs/architecture.md「パフォーマンス要件」:
1秒以内)。
HTTP・応答のJSONの生成・圧縮は含めない(Web APIの作業で別に測る)。
上限は環境変数 DEFLIT_PERF_LIMIT_SECONDS で変えられる(CIは速度がばらつくため2秒。性能の大きな劣化を
見つけるための値)。測った値は標準出力に出す(`pytest -s` で見える)。
"""

import gc
import math
import os
import statistics
import time
from typing import Final

import pytest

from deflit.domain.limits import DEPTH_MAX, MAX_CHARS
from deflit.services.transform_service import TransformService
from deflitbuilder.__main__ import REPO_ROOT
from deflitbuilder.quality_report import list_standard_texts

pytestmark = pytest.mark.performance

# 測る回数(PRDの測定条件: 各20回以上の95パーセンタイル)
RUNS: Final = 20
# 数えない空回しの回数(最初の数回は、定義文の復元やキャッシュが温まっていないため遅い)
WARMUP_RUNS: Final = 3
# 2,000文字の標準の文章に含まれる語の数の下限(文章を読めなかったのに速く見えて通るのを防ぐ)
MIN_WORDS: Final = 200


def _limit_seconds() -> float:
    return float(os.environ.get("DEFLIT_PERF_LIMIT_SECONDS", "1.0"))


def _text() -> str:
    """標準の文章3本の冒頭から同じ文字数ずつ取ってつなげ、入力の上限(2,000文字)にする。"""
    texts = [text for _, text in list_standard_texts(REPO_ROOT / "data" / "standard-texts")]
    each = math.ceil(MAX_CHARS / len(texts))
    return "\n".join(text[:each] for text in texts)[:MAX_CHARS]


def _percentile_95(durations: list[float]) -> float:
    ordered = sorted(durations)
    return ordered[math.ceil(len(ordered) * 0.95) - 1]


def test_transform_2000_chars_depth_5_within_limit(real_service: TransformService) -> None:
    # Given
    text = _text()
    assert len(text) == MAX_CHARS
    for _ in range(WARMUP_RUNS):
        real_service.transform(text, DEPTH_MAX)
    gc.collect()

    # When
    durations: list[float] = []
    for _ in range(RUNS):
        started = time.perf_counter()
        result = real_service.transform(text, DEPTH_MAX)
        durations.append(time.perf_counter() - started)

    # Then
    word_count = len(result.outcomes[0])
    assert word_count >= MIN_WORDS
    p95 = _percentile_95(durations)
    median = statistics.median(durations)
    truncated = result.truncation.depth if result.truncation is not None else None
    print(  # noqa: T201  測った値を残す(性能に効く変更のプルリクエストに書くため)
        f"\n2,000文字・深さ5: 語{word_count}個 作れた深さ{len(result.stages) - 1}"
        f"(打ち切った深さ {truncated}) 中央値 {median:.3f}秒 95パーセンタイル {p95:.3f}秒"
        f"(中央値の{p95 / median:.1f}倍) 上限 {_limit_seconds():.1f}秒、{RUNS}回"
    )
    assert p95 <= _limit_seconds()
