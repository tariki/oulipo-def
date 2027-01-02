# 流用元: oulipo-s-7@b2c3771 server/tests/integration/api/test_security_headers.py
"""セキュリティヘッダーとgzip(architecture.md「HTTPヘッダー」)。"""

import pytest
from fastapi.testclient import TestClient

COMMON = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Strict-Transport-Security": "max-age=31536000",
}


@pytest.mark.parametrize(
    ("method", "path", "body", "status"),
    [
        ("GET", "/api/v1/meta", None, 200),
        # 語義の一覧は本文で見出し語を送る(S+7は GET のクエリ)。エラーの応答にも付ける
        ("POST", "/api/v1/senses", {"lemma": "存在しない", "pos": "n"}, 404),
        ("GET", "/healthz", None, 200),
        ("GET", "/readyz", None, 200),
    ],
)
def test_api_responses_have_security_headers_and_no_store(
    client: TestClient, method: str, path: str, body: object, status: int
) -> None:
    response = client.request(method, path, json=body)

    assert response.status_code == status
    for name, value in COMMON.items():
        assert response.headers[name] == value
    assert response.headers["Cache-Control"] == "no-store"
    assert "Content-Security-Policy" not in response.headers  # 画面だけに付ける


def test_api_docs_have_no_csp_or_no_store(client: TestClient) -> None:
    """API仕様書は外部のスクリプトを読み込むため、CSP を付けない。"""
    response = client.get("/api/docs")

    assert response.status_code == 200
    assert "Content-Security-Policy" not in response.headers
    assert "Cache-Control" not in response.headers


def test_large_response_is_gzipped(client: TestClient) -> None:
    response = client.post(
        "/api/v1/transform",
        json={"text": "猫と犬。" * 500, "depth": 1},
        headers={"Accept-Encoding": "gzip"},
    )

    assert response.status_code == 200
    assert response.headers["Content-Encoding"] == "gzip"
