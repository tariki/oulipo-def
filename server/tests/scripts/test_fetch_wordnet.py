"""scripts/fetch-wordnet.sh を、一時的なディレクトリと file:// のダウンロード元で動かして確かめる。

docs/repository-structure.md「scripts/」の fetch-wordnet.sh。
"""

import gzip
import hashlib
import os
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "fetch-wordnet.sh"
CONTENT = b"SQLite format 3\x00 sample"

pytestmark = pytest.mark.skipif(
    shutil.which("curl") is None or shutil.which("gunzip") is None, reason="curl・gunzip が無い"
)


@pytest.fixture
def root(tmp_path: Path) -> Path:
    """スクリプトと data/wnjpn.db.sha256 を置いた、リポジトリ直下の代わりのディレクトリ。"""
    repo = tmp_path / "repo"
    (repo / "scripts").mkdir(parents=True)
    (repo / "data").mkdir()
    # スクリプトは自分の1つ上をリポジトリ直下とみなすため、同じ位置に置く
    shutil.copy(SCRIPT, repo / "scripts" / "fetch-wordnet.sh")
    digest = hashlib.sha256(CONTENT).hexdigest()
    (repo / "data" / "wnjpn.db.sha256").write_text(f"{digest}  wnjpn.db\n", encoding="utf-8")
    return repo


def _serve(tmp_path: Path, content: bytes) -> str:
    archive = tmp_path / "served" / "wnjpn.db.gz"
    archive.parent.mkdir(exist_ok=True)
    archive.write_bytes(gzip.compress(content))
    return archive.as_uri()


def _run(root: Path, url: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603
        ["bash", str(root / "scripts" / "fetch-wordnet.sh")],  # noqa: S607
        env={**os.environ, "WORDNET_URL": url},
        capture_output=True,
        text=True,
        check=False,
    )


def _leftovers(root: Path) -> list[str]:
    return sorted(p.name for p in (root / "data" / "source").iterdir() if p.name != "wnjpn.db")


def test_downloads_and_places_verified_file(root: Path, tmp_path: Path) -> None:
    result = _run(root, _serve(tmp_path, CONTENT))

    assert result.returncode == 0, result.stderr
    assert (root / "data" / "source" / "wnjpn.db").read_bytes() == CONTENT
    assert _leftovers(root) == []


def test_fails_without_placing_file_when_digest_differs(root: Path, tmp_path: Path) -> None:
    result = _run(root, _serve(tmp_path, b"tampered"))

    assert result.returncode == 1
    assert "SHA-256が一致しません" in result.stderr
    assert not (root / "data" / "source" / "wnjpn.db").exists()
    assert _leftovers(root) == []


def test_does_nothing_when_verified_file_exists(root: Path, tmp_path: Path) -> None:
    dest = root / "data" / "source" / "wnjpn.db"
    dest.parent.mkdir()
    dest.write_bytes(CONTENT)

    # ダウンロード元が無くても、取得済みなら成功する
    result = _run(root, (tmp_path / "missing.gz").as_uri())

    assert result.returncode == 0, result.stderr
    assert "取得済み" in result.stdout


def test_replaces_existing_file_with_wrong_digest(root: Path, tmp_path: Path) -> None:
    dest = root / "data" / "source" / "wnjpn.db"
    dest.parent.mkdir()
    dest.write_bytes(b"old broken")

    result = _run(root, _serve(tmp_path, CONTENT))

    assert result.returncode == 0, result.stderr
    assert dest.read_bytes() == CONTENT


def test_fails_when_download_fails(root: Path, tmp_path: Path) -> None:
    result = _run(root, (tmp_path / "missing.gz").as_uri())

    assert result.returncode != 0
    assert not (root / "data" / "source" / "wnjpn.db").exists()
