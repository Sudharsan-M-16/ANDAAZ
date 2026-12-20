"""Local owner reading copy. Never modify the submission kit or load private jobs."""

import base64
import hashlib
import json
import os
import re
from html import escape
from pathlib import Path
from tempfile import NamedTemporaryFile

from scripts.check_film import COMMAND, STAGES, TRACE, check_command, verify_captions

from andaaz.alignment import parse_answer
from andaaz.contracts import Visual
from andaaz.inputs import digest
from andaaz.proof import Proof

from .losses import ARMS, CONTROLS, REPORT, recount
from .ordering import read
from .score import Row
from .vision import PUBLIC

ROOT = Path.cwd()
DEST = Path("artifacts/product")
RC1 = Path("artifacts/submission")
PAGE = DEST / "ANDAAZ-review.html"
KIT = RC1 / "ANDAAZ-Winter-Hacks-2534408bcac7"
SIGNED_OUT = "937ac2006b0555e8f63cc225b7280fec7b1c74621909e4a9077ec9724745c34a"
COPY = {
    "writeup.md": "d50592d179c45bdfddbabaf2965fa5384e9425d0e770707cc700b7754b6834fe",
    "youtube.txt": "2479048e2eb52ee6b481ceec3884d2c06eecfb36fabc139ea8666210a57288d1",
}
LABELS = (
    "First photo",
    "Nearest",
    "Original 4B",
    "Original 8B",
    "Properties 4B",
    "Properties 8B",
    "Checked 4B",
    "Checked 8B",
)
SOURCES = {
    "all": "All three recordings",
    "pasta": "Pasta",
    "eggplant": "Eggplant",
    "noodles": "Noodles",
}


def safe_file(path: Path) -> None:
    if path.resolve() != ROOT / path or not path.is_file():
        raise ValueError("expected direct workspace file")


def link(path: str) -> str:
    if not re.fullmatch(r"[.a-zA-Z0-9/_-]+\.(md|json|txt)", path):
        raise ValueError("invalid evidence name")
    resolved = Path(os.path.normpath(PUBLIC / path))
    if ".." in resolved.parts or not resolved.is_relative_to("docs"):
        raise ValueError("evidence outside documentation")
    safe_file(resolved)
    return "../../" + resolved.as_posix()


def decisions(text: str) -> str:
    parts: list[str] = []
    seen: set[str] = set()
    for line in text.splitlines():
        if line.startswith("## "):
            if parts:
                parts.append("</div>")
            parts.append(f'<div class="group"><h3>{escape(line[3:])}</h3>')
        if not line.startswith("| ") or line.startswith(("| Dimension |", "| ---")):
            continue
        name, prior, gate, result, status = (c.strip() for c in line[1:-1].split("|"))
        match = re.fullmatch(r"\[([^\]]+)\]\(([^)]+)\)([^\[]*)", result)
        if (
            not match
            or name in seen
            or not parts
            or status not in {"Keep", "Preview", "Reject", "Blocked"}
        ):
            raise ValueError("invalid quality row")
        label, path, note = match.groups()
        seen.add(name)
        parts.append(
            f'<details data-status="{status}"><summary><span class="name">{escape(name)}</span>'
            f'<span class="tag {status}">{status}</span></summary><div>'
            f"<p><strong>Starting point</strong> · {escape(prior)}</p>"
            f"<p><strong>Acceptance check</strong> · {escape(gate)}</p>"
            f'<p><strong>Result</strong> · <a href="{link(path)}">{escape(label)}</a>'
            f"{escape(note)}</p></div></details>"
        )
    if len(seen) != 33:
        raise ValueError("incomplete quality matrix")
    return "\n".join(parts) + "</div>"


def table(source: str, group: Row) -> str:
    n = group["visible"]
    hidden = group["instructions"] - n
    maximum = group["jointly_possible"]
    bars: list[str] = []
    for key, label in (
        ("visible", "Visible actions"),
        ("detected_visible", "Matched speech"),
        ("any_exact", "Photo inside target"),
        ("jointly_possible", "On time and relevant"),
    ):
        count = group[key]
        bars.append(
            f'<div class="bar"><div class="row"><span>{label}</span><b>{count}/{n}</b></div>'
            f'<div class="line" aria-hidden="true"><div style="width:{100 * count / n:.3f}%"></div></div></div>'
        )
    rows: list[str] = []
    for arm, label in zip(ARMS, LABELS, strict=True):
        outcome = group["outcomes"][arm]
        good = outcome.get("useful_exact", 0)
        chosen = good + sum(
            outcome.get(k, 0) for k in ("usable_photo", "caption_withheld", "unsupported_caption")
        )
        if chosen > maximum:
            raise ValueError("inconsistent selection count")
        words = "N/A" if arm in CONTROLS else f"{good}/{n}"
        rows.append(f'<tr><th scope="row">{label}</th><td>{chosen}/{n}</td><td>{words}</td></tr>')
    note = f"{group['instructions']} actions · {n} visible · {hidden} without a visual target"
    show = "" if source == "all" else " hidden"
    return f"""
    <div class="analysis" data-source="{source}" data-note="{note}"{show}>
    <div><h3>Before selection</h3>{"".join(bars)}
    <p class="note">The same photo must satisfy both conditions for a hit. Hidden actions are counted separately.
    The models abstained on {group["outcomes"]["classic-4b"].get("hidden_abstained", 0)} of {hidden} hidden actions. A missed action earns no abstention credit.</p></div>
    <div><table><caption>On all {n} visible actions</caption><thead><tr>
    <th scope="col">Method</th><th scope="col">Usable photo</th><th scope="col">With support</th>
    </tr></thead><tbody>{"".join(rows)}</tbody></table>
    <p class="note">A usable photo is both on time and relevant. Support also requires every word of its description to be supported by that photo. The first two methods give no description.</p></div></div>"""


def capture_link(record: Row, stage: str) -> str:
    label = {"first": "first answer", "exit": "both answers"}[stage]
    name = f"probe/{stage}.png"
    path = Path("artifacts/film") / name
    if not path.exists():
        return '<p class="note">Full-size capture unavailable on this device.</p>'
    safe_file(path)
    if digest(path) != record["recordings"][name]:
        raise ValueError("changed Strands capture")
    return (
        f'<a class="capture" href="../film/{name}" target="_blank" rel="noopener noreferrer">'
        f"Full-size capture of {label} (new tab)</a>"
    )


def run_details(record: Row, raw: bytes) -> str:
    """Make the filmed decisions readable even when player controls obscure the terminal."""
    if record["command_sha256"] != COMMAND or record["checkpoints_seconds"] != STAGES:
        raise ValueError("film evidence no longer matches the verified checkpoints")
    proof = Proof.model_validate_json(raw)
    check_command(proof, Path(f"evidence/{COMMAND}.txt"))
    takes: list[str] = []
    for label, arm, stage in (
        ("Original order", proof.forward, "first"),
        ("Reversed order", proof.reversed, "exit"),
    ):
        selected = parse_answer(arm.response)
        if not isinstance(selected, Visual):
            raise ValueError("expected a recorded selection")
        turn = arm.turn
        at = STAGES[stage]
        clock = f"{int(at) // 60}:{at % 60:04.1f}"
        takes.append(
            f'<div class="take"><h3>{label}</h3>'
            f"<p>Frame {selected.frame_id} · {arm.selected_ms / 1000:.3f} s in the lesson</p>"
            f"<p>Model observation · “{escape(selected.observation)}”</p>"
            f'<p class="note">{turn.elapsed_ms:,} ms · {turn.input_tokens:,} input tokens · '
            f"{turn.output_tokens:,} output tokens · {escape(turn.stop)}</p>"
            f'<button type="button" data-response="{at}" data-note="{label} · '
            f'frame {selected.frame_id}.">Pause film at {clock}</button>'
            f"{capture_link(record, stage)}</div>"
        )
    return "".join(takes)


def filmed() -> dict[str, str]:
    rc1 = read(Path("docs/release/film.json"))
    preview = read(PUBLIC / "film.json")
    if rc1["media"]["ANDAAZ.mp4"] != preview["master_sha256"]:
        raise ValueError("mismatched master")
    for folder, media in (
        (RC1, rc1["media"]),
        (DEST, {**preview["media"], "ANDAAZ-private-preview.zip": preview["preview_sha256"]}),
    ):
        for name, expected in media.items():
            if Path(name).name != name:
                raise ValueError("invalid media name")
            path = folder / name
            safe_file(path)
            if digest(path) != expected:
                raise ValueError("mixed review files")
    safe_file(KIT / "index.html")
    subtitles = (RC1 / "ANDAAZ.en.srt").read_text()
    verify_captions(subtitles)
    vtt = "WEBVTT\n\n" + re.sub(r"(\d\d:\d\d:\d\d),(\d{3})", r"\1.\2", subtitles)
    chapters: list[str] = []
    rows: list[Row] = json.loads(Path("docs/submission/judging.json").read_bytes())
    for i, scene, name in (
        (0, "opening", "Story"),
        (2, "moments", "Player"),
        (1, "call", "AWS"),
        (3, "study", "Findings"),
        (4, "credits", "Credits"),
    ):
        entry = rows[i]
        at = entry["scenes"][scene]
        chapters.append(
            f'<button data-second="{float(at)}" aria-pressed="false" '
            f'data-note="{escape(entry["criterion"])} · {escape(entry["demonstration"])}">'
            f"{int(at) // 60}:{int(at) % 60:02d} {name}</button>"
        )
    return dict(
        TRACE=run_details(rc1, TRACE.read_bytes()),
        COMMAND=COMMAND,
        CHAPTERS="".join(chapters),
        VTT=base64.b64encode(vtt.encode()).decode(),
    )


def handoff() -> dict[str, str]:
    """Read the unmodified competition kit only. No web requests or form submissions."""
    receipt_path = Path(f"evidence/{SIGNED_OUT}.txt")
    safe_file(receipt_path)
    receipt = receipt_path.read_bytes()
    if hashlib.sha256(receipt).hexdigest() != SIGNED_OUT:
        raise ValueError("changed public observation")
    copy: dict[str, str] = {}
    for name, expected in COPY.items():
        path = KIT / name
        original = Path("docs/submission") / name
        safe_file(path)
        safe_file(original)
        # Select from the exact bytes that passed verification, even if a file is replaced.
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != expected or original.read_bytes() != data:
            raise ValueError("handoff copy differs from the approved kit")
        copy[name] = data.decode().strip()
    title, description = copy["youtube.txt"].split("\n\n", 1)
    (repository,) = [
        line for line in description.splitlines() if line.startswith("https://github.com/")
    ]
    if f"Anonymous 200 {repository}" not in receipt.decode().splitlines():
        raise ValueError("repository address lacks public evidence")
    return dict(
        PUBLIC=SIGNED_OUT,
        REPOSITORY=escape(repository),
        TITLE=escape(title),
        DESCRIPTION=escape(description),
        WRITEUP=escape(copy["writeup.md"]),
    )


def render() -> str:
    report = recount()
    if report != read(REPORT):
        raise ValueError("stale case report")
    groups = {"all": report["totals"], **report["recordings"]}
    script = Path(__file__).with_name("desk.js").read_text()
    values = dict(
        **filmed(),
        **handoff(),
        HASH=base64.b64encode(hashlib.sha256(script.encode()).digest()).decode(),
        SCRIPT=script,
        DECISIONS=decisions((PUBLIC / "quality.md").read_text()),
        OPTIONS="".join(f'<option value="{k}">{v}</option>' for k, v in SOURCES.items()),
        TABLES="".join(table(k, groups[k]) for k in SOURCES),
    )
    template = Path(__file__).with_name("desk.html").read_text()
    html = re.sub("@@([A-Z]+)@@", lambda m: values.pop(m[1]), template)
    if values or "@@" in html:
        raise ValueError("incomplete page")
    return html


if __name__ == "__main__":
    os.umask(0o077)
    content = render()
    if PAGE.is_symlink() or PAGE.resolve() != ROOT / PAGE:
        raise ValueError("invalid local target")
    with NamedTemporaryFile("w", dir=DEST, delete=False) as temp:
        temp.write(content)
    Path(temp.name).replace(PAGE)
    print("RC1 and preview inputs verified. 33 decisions, 41 development rows.")
    print(PAGE, digest(PAGE))
