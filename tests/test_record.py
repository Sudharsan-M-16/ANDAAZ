"""Exercise the real local receipt command in an isolated checkout."""

import hashlib
import json
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest


@pytest.fixture
def root(tmp_path: Path) -> Path:
    for directory in ("scripts", "docs", "evidence"):
        (tmp_path / directory).mkdir()
    for script in ("record.py", "harness.py"):
        shutil.copyfile(Path("scripts") / script, tmp_path / "scripts" / script)
    return tmp_path


def execute(root: Path, code: str) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        [sys.executable, "scripts/record.py", "python3", "-c", code],
        cwd=root,
        capture_output=True,
        timeout=10,
        check=False,
    )


def test_refuse_private_command_before_execution(root: Path) -> None:
    code = (
        "from pathlib import Path; Path('ran').touch(); print("
        + repr("/ho" + "me/person/output")
        + ")"
    )
    result = execute(root, code)
    assert result.returncode and not (root / "ran").exists()
    assert (
        not list((root / "evidence").iterdir())
        and not (root / "docs/execution-ledger.jsonl").exists()
    )
    assert b"person" not in result.stderr + result.stdout


@pytest.mark.parametrize(
    "sample",
    (
        "/ho" + "me/person/file",
        "C:\\Us" + "ers\\person\\something",
        "/tmp/pytest-" + "of-example/pytest-41/test_output0",
        "D:\\Temp\\pytest-" + "of-example\\pytest-92\\test_retry0",
        "data/" + "jobs/owner/recording",
        "AKIA" + "B" * 16,
        "Authorization" + ": Bearer private",
        "X-Amz-" + "Signature=example",
    ),
    ids=("linux", "windows", "pytest-linux", "pytest-windows", "owner", "key", "bearer", "signed"),
)
def test_unsafe_output_stays_out_of_ledger(root: Path, sample: str) -> None:
    (root / "test.txt").write_text(sample)
    result = execute(root, "print(open('test.txt').read())")
    assert result.returncode != 0
    assert b"withheld" in result.stderr and sample.encode() not in result.stdout + result.stderr
    assert (
        not list((root / "evidence").iterdir())
        and not (root / "docs/execution-ledger.jsonl").exists()
    )


@pytest.mark.parametrize("field", ["command", "output"])
def test_direct_receipts_check_private_data_before_creating_files(root: Path, field: str) -> None:
    command = ["read", "data/" + "jobs/id"] if field == "command" else ["read"]
    data = b"private /ho" + b"me/person/output" if field == "output" else b"ok"
    code = f"import record; record.append({command!r}, {data!r}, 1)"
    result = subprocess.run(
        [sys.executable, "-c", code],
        cwd=root / "scripts",
        capture_output=True,
        timeout=10,
        check=False,
    )
    assert result.returncode != 0 and b"private receipt" in result.stderr
    assert not list((root / "evidence").iterdir())
    assert not (root / "docs/execution-ledger.jsonl").exists()


def test_parallel_commands_retain_raw_stdout_and_exit(root: Path) -> None:
    def task(_: int) -> subprocess.CompletedProcess[bytes]:
        return execute(root, "print('verified'); raise SystemExit(3)")

    with ThreadPoolExecutor(max_workers=4) as batch:
        results = list(batch.map(task, range(6)))
    assert all(r.returncode == 3 and r.stdout == b"verified\n" for r in results)
    previous = b""
    rows = (root / "docs/execution-ledger.jsonl").read_bytes().splitlines()
    assert len(rows) == 6
    for raw in rows:
        row = json.loads(raw)
        assert row["previous_sha256"] == hashlib.sha256(previous).hexdigest()
        assert row["exit_code"] == 3
        assert (root / row["evidence"]).read_bytes() == b"verified\n"
        previous = raw


def test_cannot_replace_unrelated_file(root: Path) -> None:
    target = root / "unrelated"
    target.write_bytes(b"unchanged")
    key = hashlib.sha256(b"verified\n").hexdigest()
    (root / f"evidence/{key}.txt").symlink_to(target)
    result = execute(root, "print('verified')")
    assert result.returncode != 0 and target.read_bytes() == b"unchanged"
    ledger = root / "docs/execution-ledger.jsonl"
    assert not ledger.exists() or not ledger.read_bytes()


def test_rejects_incomplete_or_linked_history(root: Path) -> None:
    ledger = root / "docs/execution-ledger.jsonl"
    ledger.write_bytes(b'{"at":')
    assert execute(root, "print(1)").returncode != 0
    assert ledger.read_bytes() == b'{"at":'
    target = ledger.rename(root / "partial")
    ledger.symlink_to(target)
    assert execute(root, "print(2)").returncode != 0
    assert not list((root / "evidence").iterdir())
    assert target.read_bytes() == b'{"at":'


def test_rejects_binary_output(root: Path) -> None:
    assert execute(root, "import sys; sys.stdout.buffer.write(bytes([255]))").returncode != 0
    assert not list((root / "evidence").iterdir())


@pytest.mark.parametrize(
    "sample",
    (
        "account " + "1234" * 3,
        "arn:aws:sts::" + "1234" * 3 + ":assumed-role/example",
        "account_id=" + "-".join(["1234"] * 3),
        "https://example.invalid/?X-Amz-Signature%3Ddemo",
        "https://example.invalid/?Expires=1&Signature=demo",
        '{"text":"இது ஒரு சோதனை"}',
        "{'original_quote': 'example speech'}",
        "Quoted speech: read this phrase",
        "Transcript = sample quotation",
        "Quote_text: नमक डालें",
        '{"segments":[{"start":1}]}',
        '{"content":"data:image/jpeg;base64,ZmFrZQ=="}',
        "data:audio/wav;base64,ZmFrZQ==",
        "data/" + "raw/ingredient.wav",
    ),
    ids=(
        "account",
        "role",
        "grouped",
        "encoded",
        "signed-link",
        "json",
        "python",
        "speech",
        "transcript",
        "quote",
        "segments",
        "image",
        "audio",
        "raw",
    ),
)
def test_private_markers_refuse_raw_stdout_and_stderr(root: Path, sample: str) -> None:
    (root / "input").write_text(sample)
    result = execute(
        root, "import sys; print('other'); print(open('input').read(), file=sys.stderr)"
    )
    assert result.returncode != 0 and result.stdout == b"" and b"withheld" in result.stderr
    assert sample.encode() not in result.stderr
    assert not (root / "docs/execution-ledger.jsonl").exists() and not list(
        (root / "evidence").iterdir()
    )


@pytest.mark.parametrize(
    "command",
    (
        ["make", "manual-status"],
        ["make", "-s", "edition-apply"],
        ["make", "other", "review-edit-private"],
        ["make", "read-cards-indic-ta"],
        ["make", "local-library-collection"],
        ["make", "retirement-preview"],
        ["make", "inspect-large-v3-auto"],
        ["make", "dictate-small-en"],
        ["make", "vault-restore"],
        ["make", "statements-edition"],
        ["make", "frames-manual"],
        ["make", "review"],
        ["python3", "-m", "scripts.editions", "status"],
        ["python3", "scripts/owner.py", "--lesson", "private"],
        ["bash", "-c", "make edition-status"],
        ["make", "local-step"],
        ["make", "demo-key"],
        ["make", "demo-rehearse"],
        ["make", "demo-export"],
        ["make", "demo-withdraw"],
        ["python3", "-m", "scripts.product.demo_scope", "export"],
    ),
    ids=lambda cmd: "-".join(cmd),
)
def test_owner_entry_points_are_refused_before_execution(root: Path, command: list[str]) -> None:
    code = "from pathlib import Path; Path('ran').touch(); print('unlabelled synthetic speech')"
    result = subprocess.run(
        [sys.executable, "scripts/record.py", "python3", "-c", code, *command],
        cwd=root,
        capture_output=True,
        timeout=10,
    )
    assert result.returncode and b"before execution" in result.stderr
    assert not result.stdout and not (root / "ran").exists()
    assert not list((root / "evidence").iterdir())


def test_keep_hashes_aggregate_counts_and_public_command_names(root: Path) -> None:
    data = (
        "a" + "1234" * 3 + "b" * 51 + "\n7 transcript lines · 1 abstention\n"
        '{"text":10,"audio":false,"transcript_sha256":"digest"}\n'
    )
    (root / "input").write_text(data)
    result = execute(root, "print(open('input').read(),end='')")
    assert result.returncode == 0 and result.stdout == data.encode()
    assert (
        root / "evidence" / (hashlib.sha256(data.encode()).hexdigest() + ".txt")
    ).read_bytes() == result.stdout
