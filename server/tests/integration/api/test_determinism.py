# 流用元: oulipo-s-7@b2c3771 server/tests/integration/api/test_determinism.py
"""同じ入力を2回送って同じ結果になる(PRDの信頼性要件)。"""

import pytest
from fastapi.testclient import TestClient


@pytest.mark.parametrize("depth", [1, 2, 3, 4, 5])
def test_same_request_returns_same_response(client: TestClient, depth: int) -> None:
    body = {"text": "猫が走った。立派な動物が静かに消えた。鳥と犬。" * 5, "depth": depth}

    first = client.post("/api/v1/transform", json=body)
    second = client.post("/api/v1/transform", json=body)

    assert first.status_code == 200
    assert first.content == second.content
