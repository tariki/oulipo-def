"""POST /api/v1/senses(機能設計書「SenseRouter」「POST /api/v1/senses」)。小さな辞書を使う。"""

import pytest
from fastapi.testclient import TestClient

from fixtures import lexicon as lx


def test_lists_senses(client: TestClient) -> None:
    response = client.post("/api/v1/senses", json={"lemma": "走る", "pos": "v"})

    assert response.status_code == 200
    data = response.json()
    assert (data["lemma"], data["pos"]) == ("走る", "v")
    ids = [s["synsetId"] for s in data["senses"]]
    assert set(ids) == {lx.RUN, lx.FLEE}
    assert [s["rank"] for s in data["senses"]] == sorted(s["rank"] for s in data["senses"])
    flee = next(s for s in data["senses"] if s["synsetId"] == lx.FLEE)
    assert flee["autoSelectable"] is False
    assert set(flee) == {"synsetId", "rank", "definition", "lemmas", "autoSelectable"}
    assert "走る" in flee["lemmas"]


def test_unknown_lemma_is_404(client: TestClient) -> None:
    response = client.post("/api/v1/senses", json={"lemma": "存在しない語", "pos": "n"})

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "LEMMA_NOT_FOUND"


@pytest.mark.parametrize(
    "body",
    [
        {"pos": "n"},
        {"lemma": "", "pos": "n"},
        {"lemma": "猫" * 101, "pos": "n"},
        {"lemma": "猫", "pos": "r"},
        {"lemma": 1, "pos": "n"},
        {"lemma": "猫"},
        [],
    ],
)
def test_invalid_body_is_400(client: TestClient, body: object) -> None:
    response = client.post("/api/v1/senses", json=body)

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_REQUEST"


def test_lemma_is_not_in_url(client: TestClient) -> None:
    # 見出し語を URL に残さない(本文で送る)。GET のクエリでは一覧を返さない。画面のビルド結果を
    # 配信しているかどうかで、405(API)か404(静的配信)になる
    response = client.get("/api/v1/senses", params={"lemma": "猫"})

    assert response.status_code in {404, 405}
    assert "senses" not in response.json()


def test_senses_use_their_own_rate_limit(client: TestClient) -> None:
    # 語義の一覧の枠(60回/分)は、変換の枠(30回/分)と別
    for _ in range(60):
        assert client.post("/api/v1/senses", json={"lemma": "猫", "pos": "n"}).status_code == 200

    limited = client.post("/api/v1/senses", json={"lemma": "猫", "pos": "n"})

    assert limited.status_code == 429
    assert client.post("/api/v1/transform", json={"text": "猫", "depth": 1}).status_code == 200
