import subprocess
from pathlib import Path

import pytest

from agent.security_review import format_report, main, run_review

ROOT = Path(__file__).resolve().parent.parent


def _checks(findings):
    return {f["check"] for f in findings}


def test_flags_insecure_directory(tmp_path):
    (tmp_path / ".env").write_text("SECRET=1")
    # Assembled so this test file never contains a literal secret-shaped string.
    fake_aws_key = "AKIA" + "IOSFODNN7EXAMPLE"
    (tmp_path / "config.py").write_text(f'key = "{fake_aws_key}"')
    workflows = tmp_path / ".github" / "workflows"
    workflows.mkdir(parents=True)
    (workflows / "ci.yml").write_text(
        "on: pull_request_target\njobs:\n  b:\n    steps:\n      - uses: someorg/some-action@v1\n"
    )

    checks = _checks(run_review(str(tmp_path)))

    assert {
        "not-a-git-repo",
        "sensitive-file",
        "possible-secret",
        "gitignore-gap",
        "workflow-permissions",
        "dangerous-trigger",
        "unpinned-action",
        "no-ci-secret-scan",
        "no-dependabot",
    } <= checks


def test_clean_directory_reports_nothing_actionable(tmp_path):
    (tmp_path / ".gitignore").write_text(".env\n__pycache__/\n")
    (tmp_path / "main.py").write_text("print('hello')\n")
    findings = [f for f in run_review(str(tmp_path)) if f["severity"] != "info"]
    assert findings == []


def test_own_repo_has_no_critical_or_high_findings():
    findings = [f for f in run_review(str(ROOT)) if f["severity"] in ("critical", "high")]
    assert findings == [], format_report(findings)


def test_format_report_orders_by_severity_and_handles_empty():
    assert format_report([]) == "No security findings."
    report = format_report(
        [
            {"severity": "low", "check": "a", "detail": "d", "location": ""},
            {"severity": "critical", "check": "b", "detail": "d", "location": "f.py"},
        ]
    )
    assert report.splitlines()[0] == "[critical] b: d (f.py)"


def test_scans_tracked_files_with_non_ascii_names(tmp_path):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    (tmp_path / ".gitignore").write_text(".env\n__pycache__/\n")
    fake_aws_key = "AKIA" + "IOSFODNN7EXAMPLE"
    (tmp_path / "café config.py").write_text(f'key = "{fake_aws_key}"')
    subprocess.run(["git", "add", "-A"], cwd=tmp_path, check=True)

    findings = run_review(str(tmp_path))

    assert "not-a-git-repo" not in _checks(findings)
    assert any(f["check"] == "possible-secret" and f["location"] == "café config.py:1" for f in findings)


def test_missing_path_is_an_error_not_a_clean_review(tmp_path, monkeypatch):
    missing = tmp_path / "does-not-exist"
    with pytest.raises(NotADirectoryError):
        run_review(str(missing))

    monkeypatch.setattr("sys.argv", ["personal-agent-security-review", str(missing)])
    with pytest.raises(SystemExit) as exc:
        main()
    assert "not a directory" in str(exc.value.code)


def test_secret_location_includes_line_number(tmp_path):
    fake_aws_key = "AKIA" + "IOSFODNN7EXAMPLE"
    (tmp_path / "config.py").write_text(f'import os\n\nkey = "{fake_aws_key}"\n')

    secrets = [f for f in run_review(str(tmp_path)) if f["check"] == "possible-secret"]

    assert [f["location"] for f in secrets] == ["config.py:3"]


def test_oversized_file_is_reported_not_silently_skipped(tmp_path, monkeypatch):
    monkeypatch.setattr("agent.security_review.MAX_SCAN_BYTES", 10)
    (tmp_path / "big.txt").write_text("x" * 11)

    findings = run_review(str(tmp_path))

    assert any(f["check"] == "unscanned-file" and f["location"] == "big.txt" for f in findings)


def test_odd_workflow_entries_do_not_abort_review(tmp_path):
    workflows = tmp_path / ".github" / "workflows"
    (workflows / "archive.yml").mkdir(parents=True)
    (workflows / "ci.yml").write_bytes(b"on: pull_request_target\n# caf\xe9\n")

    checks = _checks(run_review(str(tmp_path)))

    assert "dangerous-trigger" in checks


def test_env_templates_and_public_keys_are_not_sensitive(tmp_path):
    (tmp_path / ".env.example").write_text("API_KEY=\n")
    (tmp_path / "id_rsa.pub").write_text("ssh-ed25519 AAAA placeholder\n")
    (tmp_path / ".env.local").write_text("API_KEY=1\n")
    (tmp_path / "id_rsa").write_text("placeholder\n")

    flagged = {f["location"] for f in run_review(str(tmp_path)) if f["check"] == "sensitive-file"}

    assert flagged == {".env.local", "id_rsa"}


def test_gitignore_gap_ignores_comments_negations_and_partial_names(tmp_path):
    (tmp_path / ".gitignore").write_text("# never commit .env\n!.env.example\n__pycache__.bak\n")
    gaps = {f["detail"] for f in run_review(str(tmp_path)) if f["check"] == "gitignore-gap"}
    assert gaps == {".env is not covered by .gitignore", "__pycache__ is not covered by .gitignore"}


def test_gitignore_rules_with_globs_and_slashes_count_as_covered(tmp_path):
    (tmp_path / ".gitignore").write_text("/.env*\n**/__pycache__/\n")
    assert "gitignore-gap" not in _checks(run_review(str(tmp_path)))


def test_quoted_action_refs_are_checked_for_pinning(tmp_path):
    workflows = tmp_path / ".github" / "workflows"
    workflows.mkdir(parents=True)
    pinned = "a" * 40
    (workflows / "ci.yml").write_text(
        "permissions: {}\njobs:\n  b:\n    steps:\n"
        '      - uses: "someorg/double@v1"\n'
        "      - uses: 'someorg/single@v2'\n"
        f'      - uses: "someorg/pinned@{pinned}"\n'
    )

    unpinned = {f["detail"] for f in run_review(str(tmp_path)) if f["check"] == "unpinned-action"}

    assert unpinned == {
        "someorg/double@v1 is not pinned to a commit SHA",
        "someorg/single@v2 is not pinned to a commit SHA",
    }
