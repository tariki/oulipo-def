# 流用元: oulipo-s-7@b2c3771 server/tests/integration/builder/test_main.py
"""辞書ビルダーのコマンド(python -m deflitbuilder build)のテスト。

定義文の解析には本物のSudachiを使う(既定の tokenizer_factory)。
"""

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from deflitbuilder.__main__ import REPO_ROOT, main
from deflitbuilder.wordnet_reader import read_wordnet
from fixtures.sample_wordnet import SmallDictionary, write_sample_inputs

SERVER_DIR = Path(__file__).resolve().parents[3]


def _args(root: Path, **overrides: Path) -> list[str]:
    paths = {
        "wordnet": root / "wnjpn.db",
        "excluded": root / "excluded-lemmas.txt",
        "license": root / "wordnet-ja.txt",
        "output": root / "build" / "deflit-dict.sqlite",
        "report": root / "reports" / "build-report.json",
    } | overrides
    return ["build", *(arg for name, path in paths.items() for arg in (f"--{name}", str(path)))]


@pytest.fixture
def prepared(tmp_path: Path) -> Path:
    write_sample_inputs(tmp_path)
    (tmp_path / "wordnet-ja.txt").write_text("license", encoding="utf-8")
    return tmp_path


def test_build_writes_dictionary_and_report(prepared: Path) -> None:
    code = main(_args(prepared))

    assert code == 0
    assert (prepared / "build" / "deflit-dict.sqlite").is_file()
    text = (prepared / "reports" / "build-report.json").read_text(encoding="utf-8")
    report = json.loads(text)
    assert report["meta"]["lemma_count"] == 21
    assert report["meta"]["sudachidict_version"] == "core-20261015"
    assert report["empty_definition_count"] == 1
    assert report["sudachipy_version"] == "0.7.0"
    assert len(report["wordnet_sha256"]) == 64
    assert text.endswith("}\n")


def test_logs_and_errors_contain_no_lemma_or_definition(
    prepared: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # Given: 小さな辞書の見出し語と定義文
    wordnet = read_wordnet(prepared / "wnjpn.db")
    secrets = {surface for _pos, surface in wordnet.lemma_synsets} | set(
        wordnet.definitions.values()
    )

    # When: 成功と失敗の両方のログを出す
    assert main(_args(prepared)) == 0
    (prepared / "excluded-lemmas.txt").write_text("の\n", encoding="utf-8")
    assert main(_args(prepared)) == 1

    # Then
    captured = capsys.readouterr()
    output = captured.out + captured.err
    assert "辞書のビルドが終わりました" in captured.out
    assert "上限の1%を超えています" in captured.err
    assert [secret for secret in secrets if secret in output] == []


def test_build_is_deterministic_across_processes(prepared: Path, tmp_path: Path) -> None:
    """別のプロセス(ハッシュの種を変える)で2回ビルドしても、同じバイト列になる。"""
    digests = []
    for seed in ("1", "2"):
        out = tmp_path / f"run-{seed}"
        args = _args(prepared, output=out / "d.sqlite", report=out / "r.json")
        subprocess.run(  # noqa: S603
            [sys.executable, "-m", "deflitbuilder", *args],
            cwd=SERVER_DIR,
            env={**os.environ, "PYTHONHASHSEED": seed},
            check=True,
            capture_output=True,
        )
        digests.append(
            tuple(
                hashlib.sha256(p.read_bytes()).hexdigest()
                for p in (out / "d.sqlite", out / "r.json")
            )
        )
    assert digests[0] == digests[1]


@pytest.mark.parametrize(
    ("remove", "message"),
    [
        ("excluded-lemmas.txt", "置換先から除外する語のリストがありません"),
        ("wordnet-ja.txt", "日本語WordNetのライセンス文がありません"),
        ("wnjpn.db", "日本語WordNetのファイルがありません"),
    ],
)
def test_missing_input_exits_with_1(
    prepared: Path, capsys: pytest.CaptureFixture[str], remove: str, message: str
) -> None:
    (prepared / remove).unlink()

    code = main(_args(prepared))

    assert code == 1
    assert f"辞書のビルドに失敗しました: {message}" in capsys.readouterr().err
    assert not (prepared / "build" / "deflit-dict.sqlite").exists()
    assert not (prepared / "reports" / "build-report.json").exists()


def test_unwritable_report_exits_with_1(prepared: Path, capsys: pytest.CaptureFixture[str]) -> None:
    # Given: 報告の出力先がディレクトリ
    report = prepared / "reports" / "build-report.json"
    report.mkdir(parents=True)

    code = main(_args(prepared))

    # Then: 辞書を書く前に失敗する(新しい辞書と古い報告の組を残さない)
    assert code == 1
    assert "ビルドの報告の出力先がディレクトリです" in capsys.readouterr().err
    assert not (prepared / "build" / "deflit-dict.sqlite").exists()


def test_resolves_default_paths_from_repo_root(
    prepared: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """パスを省くとリポジトリ直下を基準にする(どのディレクトリから実行しても同じ)。"""
    monkeypatch.chdir(prepared)
    captured: dict[str, Path] = {}

    def fake_build(self: object, wordnet: Path, excluded: Path, output: Path) -> None:
        captured.update(wordnet=wordnet, excluded=excluded, output=output)
        raise SystemExit(0)

    monkeypatch.setattr("deflitbuilder.dictionary_builder.DictionaryBuilder.build", fake_build)

    with pytest.raises(SystemExit):
        main(["build"])

    assert captured == {
        "wordnet": REPO_ROOT / "data" / "source" / "wnjpn.db",
        "excluded": REPO_ROOT / "data" / "excluded-lemmas.txt",
        "output": REPO_ROOT / "data" / "build" / "deflit-dict.sqlite",
    }


def test_report_directory_not_writable_exits_with_1(
    prepared: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("deflitbuilder.__main__.os.access", lambda _path, _mode: False)

    code = main(_args(prepared))

    assert code == 1
    assert "ビルドの報告の出力先に書けません" in capsys.readouterr().err
    assert not (prepared / "build" / "deflit-dict.sqlite").exists()


# --- quality ---


def _quality_args(root: Path, dictionary: Path, **overrides: Path) -> list[str]:
    paths = {
        "dictionary": dictionary,
        "texts": root / "texts",
        "output": root / "reports" / "quality-report.json",
        "baseline": root / "reports" / "quality-baseline.json",
    } | overrides
    return ["quality", *(arg for name, path in paths.items() for arg in (f"--{name}", str(path)))]


@pytest.fixture
def texts(tmp_path: Path) -> Path:
    directory = tmp_path / "texts"
    directory.mkdir()
    (directory / "a.txt").write_text("# 出典\n\n猫が走った。", encoding="utf-8")
    return directory


def test_quality_writes_report_without_baseline(
    tmp_path: Path,
    texts: Path,
    small_dictionary: SmallDictionary,
    capsys: pytest.CaptureFixture[str],
) -> None:
    code = main(_quality_args(tmp_path, small_dictionary.path))

    assert code == 0
    report = json.loads((tmp_path / "reports" / "quality-report.json").read_text(encoding="utf-8"))
    assert report["texts"][0]["first_stage"]["replaced_rate"] == 100.0
    out = capsys.readouterr().out
    assert "基準値が無いため、比べません" in out
    assert "猫が走った" not in out  # 本文はログに出さない


def test_quality_warns_about_drops_but_succeeds(
    tmp_path: Path,
    texts: Path,
    small_dictionary: SmallDictionary,
    capsys: pytest.CaptureFixture[str],
) -> None:
    baseline = tmp_path / "reports" / "quality-baseline.json"
    baseline.parent.mkdir()
    baseline.write_text(
        '{"texts": {"a": {"replaced_rate": 100.0, "cannot_inflect_rate": -10.0}}}', encoding="utf-8"
    )

    code = main(_quality_args(tmp_path, small_dictionary.path))

    assert code == 0
    out = capsys.readouterr().out
    assert "WARNING" in out
    assert "合わせ損ない率" in out


@pytest.mark.usefixtures("texts")
@pytest.mark.parametrize(
    "case",
    [
        ("dictionary", "変換用辞書がありません"),
        ("texts", "標準の文章がありません"),
        ("baseline", "品質の基準値の形が違います"),
        ("baseline-json", "品質の報告を作れませんでした"),
    ],
)
def test_quality_failures_exit_with_1(
    tmp_path: Path,
    small_dictionary: SmallDictionary,
    capsys: pytest.CaptureFixture[str],
    case: tuple[str, str],
) -> None:
    change, message = case
    dictionary = small_dictionary.path
    overrides: dict[str, Path] = {}
    if change == "dictionary":
        dictionary = tmp_path / "missing.sqlite"
    elif change == "texts":
        overrides["texts"] = tmp_path / "empty"
        (tmp_path / "empty").mkdir()
    else:
        baseline = tmp_path / "baseline.json"
        baseline.write_text("[]" if change == "baseline" else "{", encoding="utf-8")
        overrides["baseline"] = baseline

    code = main(_quality_args(tmp_path, dictionary, **overrides))

    assert code == 1
    assert message in capsys.readouterr().err


@pytest.mark.usefixtures("texts")
def test_quality_warns_when_baseline_compares_nothing(
    tmp_path: Path, small_dictionary: SmallDictionary, capsys: pytest.CaptureFixture[str]
) -> None:
    # Given: キー名の綴りを間違えた基準値
    baseline = tmp_path / "reports" / "quality-baseline.json"
    baseline.parent.mkdir()
    baseline.write_text('{"texts": {"a": {"replace_rate": 99.0}}}', encoding="utf-8")

    code = main(_quality_args(tmp_path, small_dictionary.path))

    assert code == 0
    assert "比べられた文章がありません" in capsys.readouterr().out
