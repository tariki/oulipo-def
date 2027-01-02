# 流用元: oulipo-s-7@b2c3771 server/tests/integration/api/test_transform.py
"""POST /api/v1/transform(機能設計書「POST /api/v1/transform」)。小さな辞書を使う。"""

from collections.abc import Callable
from typing import Any

from fastapi import FastAPI
from fastapi.testclient import TestClient

from deflit.adapters.sudachi_tokenizer import SudachiTokenizer
from deflit.api.dependencies import Services
from deflit.api.middleware.rate_limiter import RateLimiter
from deflit.repositories.dictionary_repository import DictionaryRepository
from deflit.services.inflector import Inflector
from deflit.services.meta_service import MetaService
from deflit.services.request_resolver import RequestResolver
from deflit.services.sense_selector import SenseSelector
from deflit.services.sense_service import SenseService
from deflit.services.stage_expander import StageExpander
from deflit.services.transform_service import TransformService
from deflit.services.word_extractor import WordExtractor
from fixtures import lexicon as lx
from fixtures.sample_wordnet import SmallDictionary


def _transform(client: TestClient, body: dict[str, Any]) -> dict[str, Any]:
    response = client.post("/api/v1/transform", json=body)
    assert response.status_code == 200, response.text
    data: dict[str, Any] = response.json()
    return data


def test_returns_every_stage_with_segments(client: TestClient) -> None:
    data = _transform(client, {"text": "猫が走った。", "depth": 2})

    stages = data["stages"]
    assert [s["depth"] for s in stages] == [0, 1, 2]
    assert stages[0]["text"] == "猫が走った。"
    assert stages[1]["text"] == "ネコ科の動物が速く進んだ。"
    for stage in stages:
        assert "".join(s["text"] for s in stage["segments"]) == stage["text"]
        assert stage["charCount"] == len(stage["text"])
    assert stages[0]["segments"] == [
        {
            "type": "word",
            "wordIndex": 0,
            "text": "猫",
            "pos": "n",
            "lemma": "猫",
            "status": "replaced",
            "synsetId": lx.CAT,
            "representativeLemma": "ネコ",
        },
        {"type": "text", "text": "が"},
        {
            "type": "word",
            "wordIndex": 1,
            "text": "走っ",
            "pos": "v",
            "lemma": "走る",
            "status": "replaced",
            "synsetId": lx.RUN,
            "representativeLemma": "走る",
        },
        {"type": "text", "text": "た。"},
    ]


def test_definition_segments_have_origin_and_carried_words_have_carried_from(
    client: TestClient,
) -> None:
    data = _transform(client, {"text": "鳥と猫", "depth": 1})

    segments = data["stages"][1]["segments"]
    assert segments[0] == {
        "type": "word",
        "wordIndex": 0,
        "text": "鳥",
        "pos": "n",
        "status": "unexpanded",
        "carriedFrom": 0,
    }
    assert segments[1] == {"type": "text", "text": "と"}
    assert all(s.get("origin") == 1 for s in segments[2:])  # 猫の定義文のまとまり


def test_meta(client: TestClient) -> None:
    data = _transform(client, {"text": "猫が走った。", "depth": 1})

    meta = data["meta"]
    assert meta["depth"] == 1
    assert meta["reachedDepth"] == 1
    assert meta["truncation"] is None
    assert meta["firstStage"] == {
        "wordCount": 2,
        "excludedCount": 0,
        "replacedCount": 2,
        "cannotInflectCount": 0,
        "inflectableCount": 1,
    }
    assert meta["ignoredExcludedLemmas"] == []
    assert meta["ignoredSenseOverrides"] == []
    assert meta["dictionaryVersion"] == "2026.12.0"
    assert "日本語WordNet" in meta["attribution"]


def test_depth_defaults_to_three(client: TestClient) -> None:
    data = _transform(client, {"text": "猫"})

    assert data["meta"]["depth"] == 3
    assert [s["depth"] for s in data["stages"]] == [0, 1, 2, 3]
    # 最も深い段の語は、次の段を作っていない
    words = [s for s in data["stages"][-1]["segments"] if s["type"] == "word"]
    assert {w["status"] for w in words} == {"unexpanded"}


def test_statuses(client: TestClient) -> None:
    data = _transform(client, {"text": "鳥が話が完了した。", "depth": 1})

    statuses = [s["status"] for s in data["stages"][0]["segments"] if s["type"] == "word"]
    assert statuses == ["not_in_dictionary", "not_in_dictionary", "cannot_inflect"]


def test_response_is_gzipped_when_large(client: TestClient) -> None:
    response = client.post(
        "/api/v1/transform",
        json={"text": "猫が走った。" * 50, "depth": 3},
        headers={"Accept-Encoding": "gzip"},
    )

    assert response.status_code == 200
    assert response.headers["Content-Encoding"] == "gzip"


def test_truncation_returns_reached_stages_with_200(
    make_app: Callable[..., FastAPI], small_dictionary: SmallDictionary
) -> None:
    # Given: 1段の上限を20文字にした変換処理(深さ1は13文字、深さ2で20文字を超える)
    repo = DictionaryRepository.load(small_dictionary.path)
    expander = StageExpander(repo, SenseSelector(repo), Inflector(), max_stage_chars=20)
    service = TransformService(WordExtractor(SudachiTokenizer(), repo), expander, repo)
    services = Services(
        transform=service,
        meta=MetaService(service.dictionary_version),
        resolver=RequestResolver(repo),
        senses=SenseService(repo),
    )
    limiter = RateLimiter()
    app = make_app(load_services=lambda _: services, rate_limiter=limiter)
    with TestClient(app) as client:
        assert app.state.ready.wait(timeout=5)

        # When
        response = client.post("/api/v1/transform", json={"text": "猫が走った。", "depth": 5})

    # Then: エラーにせず、作れた最も深い段までを返す
    assert response.status_code == 200
    data = response.json()
    assert [s["depth"] for s in data["stages"]] == [0, 1]
    assert data["meta"]["depth"] == 5
    assert data["meta"]["reachedDepth"] == 1
    assert data["meta"]["truncation"] == {
        "depth": 2,
        "reason": "stage_too_long",
        "maxStageChars": 100_000,
    }
    words = [s for s in data["stages"][1]["segments"] if s["type"] == "word"]
    assert {w["status"] for w in words} == {"unexpanded"}


def test_openapi_matches_actual_responses(client: TestClient) -> None:
    spec = client.get("/api/openapi.json").json()

    # 入力検証の誤りは400にそろえるため、422 は載せない
    for operations in spec["paths"].values():
        for operation in operations.values():
            assert "422" not in operation["responses"]
    schemas = spec["components"]["schemas"]
    assert "HTTPValidationError" not in schemas
    # 値があるときだけ入れる項目は、null を返さない
    lemma = schemas["WordSegment"]["properties"]["lemma"]
    assert lemma == {"type": "string", "title": "Lemma", "description": lemma["description"]}
    # 必須で null を返す項目(打ち切りが無いとき)は null を残す
    assert {"type": "null"} in schemas["TransformMeta"]["properties"]["truncation"]["anyOf"]


def test_excluded_lemmas_are_not_replaced_in_any_stage(client: TestClient) -> None:
    # Given: 猫を置き換えない指定。辞書に無い見出し語の指定も混ぜる
    body = {
        "text": "猫が走った。",
        "depth": 2,
        "excludedLemmas": [
            {"lemma": "猫", "pos": "n"},
            {"lemma": "存在しない語", "pos": "n"},
            {"lemma": "猫", "pos": "n"},
        ],
    }

    data = _transform(client, body)

    # Then: どの段でも猫は excluded のまま引き継ぐ。走るは置き換える
    first = data["stages"][0]["segments"][0]
    assert (first["text"], first["status"]) == ("猫", "excluded")
    assert data["stages"][1]["text"].startswith("猫が")
    second = data["stages"][1]["segments"][0]
    assert (second["status"], second["carriedFrom"]) == ("excluded", 0)
    assert data["meta"]["firstStage"]["excludedCount"] == 1
    assert data["meta"]["firstStage"]["replacedCount"] == 1
    assert data["meta"]["ignoredExcludedLemmas"] == [{"lemma": "存在しない語", "pos": "n"}]


def test_excluded_lemmas_without_option_is_same_as_before(client: TestClient) -> None:
    with_empty = _transform(client, {"text": "猫が走った。", "depth": 1, "excludedLemmas": []})
    without = _transform(client, {"text": "猫が走った。", "depth": 1})

    assert with_empty == without


def test_sense_overrides_change_the_definition_from_the_next_stage(client: TestClient) -> None:
    default = _transform(client, {"text": "猫が走った。", "depth": 1})

    # Given: 猫の語義を CAT_BEAST にする。辞書に無い見出し語への指定と、除外した見出し語への
    # 指定も混ぜる
    body = {
        "text": "猫が走った。",
        "depth": 1,
        "excludedLemmas": [{"lemma": "走る", "pos": "v"}],
        "senseOverrides": [
            {"lemma": "猫", "pos": "n", "synsetId": lx.CAT_BEAST},
            {"lemma": "存在しない語", "pos": "n", "synsetId": lx.CAT},
            {"lemma": "走る", "pos": "v", "synsetId": lx.FLEE},
        ],
    }
    data = _transform(client, body)

    # Then: 深さ0は同じ。深さ1の猫の定義文が変わる
    assert data["stages"][0]["text"] == default["stages"][0]["text"]
    cat = data["stages"][0]["segments"][0]
    assert (cat["status"], cat["synsetId"]) == ("replaced", lx.CAT_BEAST)
    assert data["stages"][1]["text"] != default["stages"][1]["text"]
    assert data["meta"]["ignoredSenseOverrides"] == [
        {"lemma": "存在しない語", "pos": "n", "synsetId": lx.CAT}
    ]


def test_non_auto_selectable_sense_can_be_chosen(client: TestClient) -> None:
    body = {
        "text": "走る",
        "depth": 1,
        "senseOverrides": [{"lemma": "走る", "pos": "v", "synsetId": lx.FLEE}],
    }

    data = _transform(client, body)

    word = data["stages"][0]["segments"][0]
    assert (word["status"], word["synsetId"]) == ("replaced", lx.FLEE)
