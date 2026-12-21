# 流用元: oulipo-s-7@b2c3771 server/src/s7/api/openapi_description.py
"""API仕様書(/api/docs)の全体の説明(OpenAPI の description。Markdown)。

自動生成だけでは載らない文章(docs/functional-design.md「API仕様書(/api/docs)」の表)を書く。
値は domain/limits.py から埋め込み、画面の説明とずれないようにする。S+7との違い: 段と origin・
carriedFrom の読み方、打ち切り、生成した文字数の枠、出典の表示のお願いを足す。
"""

from typing import Any, Final

from deflit.domain import limits

DESCRIPTION: Final = f"""
文章中の名詞・動詞・形容詞を、日本語WordNetの定義文に置き換え、それを繰り返すAPIです
(OuLiPoの定義文学)。

- 利用規約: [/about#api-terms](/about#api-terms)
- 辞書データの出典とライセンス: [/about#credits](/about#credits)
  (応答の `meta.attribution` にも入れます)
- 辞書バージョンの更新履歴: [/about#dictionary-history](/about#dictionary-history)

出力の大部分は日本語WordNetの定義文です。変換の結果を公開する場合は、`meta.attribution` の
表示を添えてください。

## 段と、段どうしの対応

1回の変換で、深さ0(原文)から指定の深さまでのすべての段(`stages`)を返します。深さkの段は、
深さk−1の段の語をすべて定義文に置き換えて作ります。各段の `segments` を順につなげると、その段の
`text` になります。

- 語の区切り(`type = "word"`)には、段の中の通し番号 `wordIndex` があります
- 深さk(k≥1)の区切りの `origin` は、その文字列が深さk−1のどの語(`wordIndex`)の定義文から
  来たかを表します。同じ `origin` を持つ連続した区切りが、1つの定義文のまとまりです
- 置き換わらずに引き継がれた語は、`origin` の代わりに `carriedFrom`(深さk−1での `wordIndex`)を
  持ちます。深さ1以上の語の区切りは、どちらか一方を必ず持ちます
- 前の段から引き継いだテキストの区切りは、どちらも持ちません
- 語の `status` は、その語が次の段でどうなったかです(最も深い段の語は `unexpanded`)。
  値は `replaced`・`not_in_dictionary`・`cannot_inflect`・`no_usable_sense`・`excluded`・
  `unexpanded` の6つです
- `origin`・`carriedFrom` を深さ0までたどると、定義文の系譜を組み立てられます。
  `representativeLemma` は、次の段で使った語義の代表的な見出し語です

区切りの `lemma`・`synsetId`・`representativeLemma`・`origin`・`carriedFrom` は、値があるときだけ
入れます。

## 1段の上限と打ち切り

1つの段の文字数が{limits.MAX_STAGE_CHARS:,}文字を超える場合は、その段とそれより深い段を
作りません。作れた最も深い段までを200で返し、`meta.truncation` に打ち切った深さと理由
(`stage_too_long`)を入れます(エラーにはしません)。`meta.reachedDepth` が、作れた最も深い段の
深さです。

## 入力の型の厳しさ

型の自動変換はしません。

| 項目 | 受け付ける値 |
|------|--------------|
| `text` | 1〜{limits.MAX_CHARS:,}文字の文字列(Unicodeのコードポイント数)。 \
空白だけの文字列、単独のサロゲートを含む文字列は400 |
| `depth` | JSONの整数 {limits.DEPTH_MIN}〜{limits.DEPTH_MAX}。省略時は{limits.DEFAULT_DEPTH}。 \
`"3"`・`3.0`・`true`・`null` は400 |
| `excludedLemmas` | 省略できる。`{{"lemma", "pos"}}` の配列で{limits.MAX_EXCLUDED_LEMMAS}個まで。\
`lemma` は1〜{limits.MAX_LEMMA_CHARS}文字、`pos` は `n`・`v`・`a`。形式が違えば400 |
| `senseOverrides` | 省略できる。`{{"lemma", "pos", "synsetId"}}` の配列で\
{limits.MAX_SENSE_OVERRIDES}個まで。`synsetId` は `^[0-9]{{8}}-[nva]$`。形式が違えば400 |

- 決まった項目以外の項目は無視します
- `excludedLemmas` の見出し語は、どの段に現れても置き換えません(`status` は `excluded`)。
  区切りの `lemma` と `pos` をそのまま渡してください。辞書に無い見出し語は使わず、
  `meta.ignoredExcludedLemmas` で知らせます(400にはしません)
- `senseOverrides` の見出し語は、どの段に現れても指定の語義の定義文で置き換えます。使える語義は
  `POST /api/v1/senses`(本文 `{{"lemma", "pos"}}`)で取れます。自動では選ばれない語義
  (`autoSelectable` が false)も指定できます。辞書に無い見出し語や、その見出し語の語義でない
  概念は使わず、`meta.ignoredSenseOverrides` で知らせます。`excludedLemmas` の見出し語への指定は
  使いません(除外が優先)
- `Content-Type` は `application/json` にしてください。本文は1MBまでです
- 誤りが複数ある場合は、最初に見つかった1つだけを返します(本文の大きさ → JSONの形式と
  `text` の型 → `depth` → `text` の中身の順)

## エラーコード

エラーの応答は `{{"error": {{"code", "message", "details"}}}}` の形です。

| コード | HTTP | 条件 |
|--------|------|------|
| `TEXT_EMPTY` | 400 | `text` が空、または空白だけ |
| `TEXT_TOO_LONG` | 400 | `text` が{limits.MAX_CHARS:,}文字を超える |
| `INVALID_DEPTH` | 400 | `depth` が{limits.DEPTH_MIN}〜{limits.DEPTH_MAX}のJSONの整数でない |
| `INVALID_REQUEST` | 400 | JSONの形式や型が違う、単独のサロゲートを含む、イベントの形式が違う |
| `PAYLOAD_TOO_LARGE` | 413 | 本文が1MBを超える |
| `RATE_LIMITED` | 429 | 利用制限を超えた、または変換が混み合っている |
| `LEMMA_NOT_FOUND` | 404 | 語義の一覧で、見出し語が辞書に無い |
| `SERVICE_STARTING` | 503 | 起動中(辞書の読み込み中) |
| `INTERNAL_ERROR` | 500 | 想定外のエラー |

## 利用制限

接続元ごとに、直近60秒間で数えます。

| 枠 | 対象 | 上限 |
|----|------|------|
| 変換 | `/api/v1/transform` | {limits.TRANSFORM_REQUESTS_PER_MINUTE}回/分 |
| 語義の一覧 | `/api/v1/senses` | {limits.SENSE_REQUESTS_PER_MINUTE}回/分 |
| 画面の補助 | `/api/v1/meta`、`/api/v1/events` | {limits.AUXILIARY_REQUESTS_PER_MINUTE}回/分 |
| 生成した文字数 | `/api/v1/transform` で作った段(深さ1以上)の文字数の合計 | \
{limits.GENERATED_CHARS_PER_MINUTE:,}文字/分 |

- 生成した文字数は、変換の後に記録し、次の変換の受付で、それまでの合計が上限以上なら429にします
  (1回の変換で上限を超えることはあります)
- 変換の同時実行が混み合っているときも、429(`RATE_LIMITED`)を返します
- 429を受けたら、`Retry-After` ヘッダーの秒数だけ待ってから再試行してください

## 起動中の503

サーバーの起動直後は辞書を読み込むため、503(`SERVICE_STARTING`)を返すことがあります。
`Retry-After` ヘッダーの秒数だけ待ってから再試行してください。

## 互換性の方針

`/api/v1` のまま、次の変更を行うことがあります。利用者のプログラムは、知らない項目を
無視してください。

- レスポンスへの項目の追加
- リクエストへの省略できる項目の追加
- エンドポイントの追加

項目の削除・名前や意味の変更、既存のリクエストへの応答で新しい値(`status`・`pos`・エラーコード・
`truncation.reason` など)を返すことは、`/api/v2` で行います。サーバーは、リクエストの知らない
項目を無視します。`meta.ignoredExcludedLemmas`・`meta.ignoredSenseOverrides` は、今は常に空の
配列です。

互換性のない変更は、事前にこのAPI仕様書でお知らせします。旧バージョンを提供し続ける期間は
約束しません。
"""


def tidy_openapi(schema: dict[str, Any]) -> dict[str, Any]:
    """FastAPI が作る OpenAPI を、実際の応答に合わせて直す(その場で書き換え、同じ dict を返す)。

    - 422(HTTPValidationError): 入力検証の誤りは400(ErrorResponse)にそろえるため、返らない
    - 必須でない項目の `null`: 値があるときだけ入れ、null は返さない(response_model_exclude_unset)。
      画面の型(openapi-typescript)で不要な null の分岐を作らないよう、型から外す。必須の項目
      (`truncation` など、null を返す項目)はそのまま
    """
    for operations in schema.get("paths", {}).values():
        for operation in operations.values():
            operation.get("responses", {}).pop("422", None)
    components = schema.get("components", {}).get("schemas", {})
    for name in ("HTTPValidationError", "ValidationError"):
        components.pop(name, None)
    for component in components.values():
        required = set(component.get("required", []))
        for name, prop in component.get("properties", {}).items():
            if name not in required:
                _drop_null(prop)
    return schema


def _drop_null(prop: dict[str, Any]) -> None:
    variants = prop.get("anyOf")
    if not isinstance(variants, list):
        return
    kept = [v for v in variants if v != {"type": "null"}]
    if len(kept) == len(variants):
        return
    if len(kept) == 1:
        del prop["anyOf"]
        prop.update(kept[0])
    else:
        prop["anyOf"] = kept
    if prop.get("default", "") is None:
        del prop["default"]
