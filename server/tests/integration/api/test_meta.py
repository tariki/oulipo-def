# 流用元: oulipo-s-7@b2c3771 server/tests/integration/api/test_senses_and_meta.py
"""GET /api/v1/meta と API仕様書(OpenAPI)。語義の一覧(F7)のテストは、その作業で足す。"""

from fastapi.testclient import TestClient

from deflit.services.meta_service import ATTRIBUTION


def test_meta_returns_limits_and_attribution(client: TestClient) -> None:
    response = client.get("/api/v1/meta")

    assert response.status_code == 200
    body = response.json()
    # 機能設計書「GET /api/v1/meta」の例と同じ
    assert body == {
        "dictionaryVersion": "2026.12.0",
        "limits": {
            "maxChars": 2000,
            "depthMin": 1,
            "depthMax": 5,
            "depthDefault": 3,
            "maxStageChars": 100000,
            "maxExcludedLemmas": 200,
            "maxSenseOverrides": 200,
            "transformRequestsPerMinute": 30,
            "senseRequestsPerMinute": 60,
            "auxiliaryRequestsPerMinute": 120,
            "generatedCharsPerMinute": 1000000,
        },
        "attribution": ATTRIBUTION,
    }


def test_openapi_has_description_and_paths(client: TestClient) -> None:
    spec = client.get("/api/openapi.json").json()

    description = spec["info"]["description"]
    for heading in (
        "## 段と、段どうしの対応",
        "## 1段の上限と打ち切り",
        "## エラーコード",
        "## 利用制限",
    ):
        assert heading in description
    assert {"/api/v1/transform", "/api/v1/meta", "/api/v1/events"} <= set(spec["paths"])
    assert "/healthz" not in spec["paths"]
