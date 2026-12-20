# 流用元: oulipo-s-7@b2c3771 server/src/s7/domain/limits.py
"""入力の上限と利用制限の値。

API仕様の一部(GET /api/v1/meta で公開する)のため、環境変数ではなくコードで持つ
(docs/architecture.md「環境変数」)。APIのスキーマ、MetaService、RateLimiter が共有する。
値は機能設計書の「API設計」(MetaResponse.limits)と「RateLimiter」の表のとおり。
"""

from typing import Final

# 入力の文字数(コードポイント数)の上限
MAX_CHARS: Final = 2_000
DEPTH_MIN: Final = 1
DEPTH_MAX: Final = 5
# 既定の深さ(PRDの設計判断 #5)
DEFAULT_DEPTH: Final = 3
# 1段の文字数の上限。超えたらその段を捨てて打ち切る(機能設計書「6. 段の展開」)
MAX_STAGE_CHARS: Final = 100_000
# 除外・語義の指定の個数(PRDのF6・F7)
MAX_EXCLUDED_LEMMAS: Final = 200
MAX_SENSE_OVERRIDES: Final = 200
# 指定と語義の一覧(F7)で受け付ける見出し語の長さ
MAX_LEMMA_CHARS: Final = 100
# 本文の最大サイズ。上限内の入力をどう書いても(最悪で約550KB)受け付ける(PRDの設計判断 #14)
MAX_BODY_BYTES: Final = 1_048_576

# 利用制限(接続元ごと、直近60秒間)
TRANSFORM_REQUESTS_PER_MINUTE: Final = 30
SENSE_REQUESTS_PER_MINUTE: Final = 60
AUXILIARY_REQUESTS_PER_MINUTE: Final = 120
GENERATED_CHARS_PER_MINUTE: Final = 1_000_000

# 変換の同時実行(1プロセスあたり)と、空きを待つ上限。待っても空かなければ429で断り、
# 再試行までの秒数を返す(機能設計書「エラーの分類」の「変換の待ちが長い」)
TRANSFORM_MAX_CONCURRENCY: Final = 2
TRANSFORM_WAIT_SECONDS: Final = 10.0
TRANSFORM_RETRY_AFTER_SECONDS: Final = 5
