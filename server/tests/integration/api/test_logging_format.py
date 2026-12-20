# 流用元: oulipo-s-7@b2c3771 server/tests/integration/api/test_logging_format.py
"""ログの形式(機能設計書「ログの形式」)。標準出力の各行が構造化ログで、本文と見出し語を含まない。"""

import json
from typing import Any

import pytest
from fastapi.testclient import TestClient

PRIVATE_TEXT = "猫が走った。秘密の手紙"
_REQUIRED: dict[str, type] = {"time": str, "severity": str, "kind": str, "message": str}
_REQUEST_FIELDS: dict[str, type | tuple[type, ...]] = {
    "method": str,
    "path": str,
    "status": int,
    "durationMs": int,
    "client": (str, type(None)),
    "errorCode": (str, type(None)),
}


def _entries(capsys: pytest.CaptureFixture[str]) -> list[dict[str, Any]]:
    return [json.loads(line) for line in capsys.readouterr().out.splitlines()]


def test_every_line_is_structured_and_has_no_text(
    capsys: pytest.CaptureFixture[str], client: TestClient
) -> None:
    # When: 成功・入力の不備・meta を呼ぶ
    client.post(
        "/api/v1/transform",
        json={"text": PRIVATE_TEXT, "depth": 2},
        headers={"X-Deflit-Client": "web"},
    )
    client.post("/api/v1/transform", json={"text": PRIVATE_TEXT, "depth": 0})
    client.get("/api/v1/meta")

    # Then
    entries = _entries(capsys)
    for entry in entries:
        for key, kind in _REQUIRED.items():
            assert isinstance(entry[key], kind)
    output = json.dumps(entries, ensure_ascii=False)
    # 本文も、見出し語も、差し込んだ定義文も出さない
    for secret in ("秘密", "猫", "走", "ネコ科", "進ん"):
        assert secret not in output

    requests = [e for e in entries if e["kind"] == "request"]
    assert [(r["path"], r["status"], r["errorCode"]) for r in requests] == [
        ("/api/v1/transform", 200, None),
        ("/api/v1/transform", 400, "INVALID_DEPTH"),
        ("/api/v1/meta", 200, None),
    ]
    for request in requests:
        for key, kinds in _REQUEST_FIELDS.items():
            assert isinstance(request[key], kinds)
    transform = requests[0]
    assert (
        transform["client"],
        transform["depth"],
        transform["reachedDepth"],
        transform["chars"],
    ) == ("web", 2, 2, len(PRIVATE_TEXT))
    assert transform["generatedChars"] > 0
    assert "depth" not in requests[1]  # 検証で断ったため、変換の項目は無い
    assert "depth" not in requests[2]


def test_non_api_paths_are_not_logged_as_request(
    capsys: pytest.CaptureFixture[str], client: TestClient
) -> None:
    client.get("/healthz")
    client.get("/readyz")

    assert [e for e in _entries(capsys) if e["kind"] == "request"] == []


@pytest.mark.parametrize(
    ("header", "logged"),
    [("web", "web"), ("my-cli_1.0", "my-cli_1.0"), ("吾輩は猫である", None), ("x" * 33, None)],
)
def test_client_header_is_logged_only_when_well_formed(
    capsys: pytest.CaptureFixture[str], client: TestClient, header: str, logged: str | None
) -> None:
    """X-Deflit-Client は利用者が自由に書けるため、短い英数字の値だけをログに出す。"""
    client.get("/api/v1/meta", headers={b"X-Deflit-Client": header.encode()})

    [request] = [e for e in _entries(capsys) if e["kind"] == "request"]
    assert request["client"] == logged


def test_unknown_api_path_is_logged_as_wildcard(
    capsys: pytest.CaptureFixture[str], client: TestClient
) -> None:
    """存在しないAPIのパスは利用者が自由に書けるため、丸めて出す。"""
    response = client.get("/api/v1/猫の手紙")

    assert response.status_code == 404
    [request] = [e for e in _entries(capsys) if e["kind"] == "request"]
    assert (request["path"], request["status"]) == ("/api/v1/*", 404)
