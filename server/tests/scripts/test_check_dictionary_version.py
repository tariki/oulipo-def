"""scripts/check-dictionary-version.sh を、一時的な Git リポジトリで動かして確かめる。

docs/development-guidelines.md「辞書のバージョンの上げ忘れの検出」「品質の基準値の更新」。
"""

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "check-dictionary-version.sh"
VERSION_FILE = "server/src/deflitbuilder/version.py"
CONDITION_FILE = "server/src/deflit/services/inflector.py"
BASELINE_FILE = "data/reports/quality-baseline.json"
UV_LOCK = """\
[[package]]
name = "sudachipy"
version = "0.7.0"

[[package]]
name = "uvicorn"
version = "0.56.0"
"""

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git が無い")


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)  # noqa: S603, S607


def _write(repo: Path, relative: str, text: str) -> None:
    path = repo / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _commit(repo: Path, message: str) -> None:
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", message)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """main(origin/main)に基準のコミットを置き、feature/x ブランチに切り替えたリポジトリ。"""
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-q", "-b", "main")
    _git(root, "config", "user.email", "test@example.com")
    _git(root, "config", "user.name", "test")
    # スクリプトは自分の1つ上をリポジトリ直下とみなすため、同じ位置に置く
    (root / "scripts").mkdir()
    shutil.copy(SCRIPT, root / "scripts" / "check.sh")
    _write(root, VERSION_FILE, 'DICTIONARY_VERSION = "2026.12.0"\n')
    _write(root, CONDITION_FILE, "# v1\n")
    _write(root, "server/uv.lock", UV_LOCK)
    _write(root, "README", "x\n")
    _commit(root, "base")
    _git(root, "update-ref", "refs/remotes/origin/main", "HEAD")
    _git(root, "switch", "-q", "-c", "feature/x")
    return root


def _run(repo: Path, **env: str) -> subprocess.CompletedProcess[str]:
    base_env = {
        k: v
        for k, v in os.environ.items()
        if k not in {"GITHUB_ACTIONS", "GITHUB_EVENT_PATH", "GITHUB_HEAD_REF", "SKIP_DICT_VERSION"}
    }
    return subprocess.run(  # noqa: S603
        ["bash", str(repo / "scripts" / "check.sh")],  # noqa: S607
        cwd=repo,
        env={**base_env, **env},
        capture_output=True,
        text=True,
        check=False,
    )


def test_unrelated_change_passes(repo: Path) -> None:
    _write(repo, "README", "y\n")
    _commit(repo, "readme")
    assert _run(repo).returncode == 0


def test_condition_file_without_version_fails(repo: Path) -> None:
    _write(repo, CONDITION_FILE, "# v2\n")
    _commit(repo, "change")
    result = _run(repo)
    assert result.returncode == 1
    assert CONDITION_FILE in result.stdout


def test_condition_file_with_version_passes(repo: Path) -> None:
    _write(repo, CONDITION_FILE, "# v2\n")
    _write(repo, VERSION_FILE, 'DICTIONARY_VERSION = "2026.12.1"\n')
    _commit(repo, "change")
    assert _run(repo).returncode == 0


def test_uncommitted_condition_change_fails_locally(repo: Path) -> None:
    # Given: コミットしていない変更(手元の check.sh で見つけたい)
    _write(repo, CONDITION_FILE, "# v2\n")
    # When / Then: 手元では失敗し、CI(コミット済みの差分だけを見る)では通る
    assert _run(repo).returncode == 1
    assert _run(repo, GITHUB_ACTIONS="true").returncode == 0


@pytest.mark.parametrize(
    ("marker", "expected"),
    [("[skip-dict-version: 整理だけ]", 0), ("[skip-dict-version: ]", 1), ("", 1)],
)
def test_skip_marker_in_env(repo: Path, marker: str, expected: int) -> None:
    _write(repo, CONDITION_FILE, "# v2\n")
    _commit(repo, "change")
    assert _run(repo, SKIP_DICT_VERSION=marker).returncode == expected


def test_skip_marker_in_pull_request_body(repo: Path, tmp_path: Path) -> None:
    _write(repo, CONDITION_FILE, "# v2\n")
    _commit(repo, "change")
    event = tmp_path / "event.json"
    body = "整理です。\n[skip-dict-version: コメントだけ]"
    event.write_text(json.dumps({"pull_request": {"body": body}}), encoding="utf-8")
    result = _run(repo, GITHUB_ACTIONS="true", GITHUB_EVENT_PATH=str(event))
    assert result.returncode == 0


@pytest.mark.parametrize(
    ("old", "new", "expected"),
    [
        ('version = "0.7.0"', 'version = "0.7.1"', 1),
        ('version = "0.56.0"', 'version = "0.57.0"', 0),
    ],
)
def test_uv_lock_fails_only_for_sudachi_versions(
    repo: Path, old: str, new: str, expected: int
) -> None:
    _write(repo, "server/uv.lock", UV_LOCK.replace(old, new))
    _commit(repo, "lock")
    assert _run(repo).returncode == expected


@pytest.mark.parametrize(("branch", "expected"), [("feature/y", 1), ("dict/baseline-initial", 0)])
def test_baseline_changes_only_on_baseline_branch(repo: Path, branch: str, expected: int) -> None:
    _git(repo, "switch", "-q", "-c", branch)
    _write(repo, BASELINE_FILE, "{}\n")
    _commit(repo, "baseline")
    assert _run(repo).returncode == expected
    assert _run(repo, GITHUB_ACTIONS="true", GITHUB_HEAD_REF=branch).returncode == expected


def test_missing_base_ref_is_skipped(repo: Path) -> None:
    result = _run(repo, BASE_REF="origin/none")
    assert result.returncode == 0
    assert "飛ばします" in result.stderr
