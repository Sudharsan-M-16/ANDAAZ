"""Private offline acoustic bookmarks. The archive never reads these files."""

import argparse
import base64
import html
import json
import sys
import wave
from collections.abc import Callable
from hashlib import sha256
from io import BytesIO
from pathlib import Path

from scripts import editions, ingest
from scripts.product.acoustic_assets import ASSETS, MODEL, ROOT
from scripts.product.language_assets import verify

from andaaz.cache import fingerprint
from andaaz.listening import SOUNDS, Audio, Bookmarks, Note, State, Trial, change, current, decode
from andaaz.local import LocalLesson, Permit
from andaaz.media import AUDIO
from andaaz.privacy import JOBS, owner_command
from andaaz.session import checked_bytes, checked_file, lock_job, save_new
from andaaz.sound import RATE, SCALE, Profile, analyze, open_model

HOME = JOBS / "listening"
WEIGHTS = Path(__file__).resolve().parents[1] / ROOT / MODEL
MODES = ("run", "retry", "replay", "note", "status")
ANSWERS: tuple[State, ...] = ("heard", "not_heard", "uncertain", "withdrawn")


def source(permit: Permit, manual: bool) -> Audio:
    if ingest.request()[1] != permit:
        raise ValueError("replaced permission")
    if manual:
        media = editions.recorded(permit)
        if media.audio is None or not media.audible or media.gaps:
            raise ValueError("need continuous audible PCM")
        folder = editions.MANUAL / permit.sha256
        proxy, digest, end = media.video, media.audio, media.end_ms
    else:
        folder = ingest.verified_job(permit)
        inventory = json.loads(checked_file(folder / "integrity.json"))
        if "audio-gaps.json" in inventory or AUDIO not in inventory:
            raise ValueError("need continuous PCM")
        lesson = LocalLesson.model_validate_json(checked_file(folder / "result.json"))
        proxy, digest, end = lesson.video_sha256, inventory[AUDIO], lesson.source.end_ms
    return decode(permit, proxy, digest, end, checked_bytes(folder / AUDIO, 6_000_000))


def open_book(manual: bool) -> tuple[Permit, Bookmarks]:
    permit = ingest.request()[1]
    audio = source(permit, manual)

    def recheck() -> None:
        if audio.subject != source(permit, manual).subject:
            raise ValueError("changed normalized source")

    return permit, Bookmarks(HOME / permit.sha256, audio, recheck)


def load_model() -> Callable[[bytes], Profile]:
    verify(WEIGHTS, *ASSETS[MODEL])
    model = open_model(checked_bytes(WEIGHTS, ASSETS[MODEL][0]))
    return lambda pcm: analyze(model, pcm)


def encoded(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def wav(pcm: bytes) -> str:
    data = BytesIO()
    with wave.open(data, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(RATE)
        out.writeframes(pcm)
    return "data:audio/wav;base64," + encoded(data.getvalue())


CSS = """
body{background:#fffaf0;color:#263c32;font:1rem/1.5 system-ui;margin:1rem auto;padding:0 1rem;max-width:56rem;overflow-wrap:anywhere}
h1,h2{font:normal 1.6rem Georgia,serif;margin:.5rem 0}
h1{font-size:2.2rem}
header{border-bottom:1px solid #b5a78f}
strong{color:#85381b}
main{display:grid;gap:1rem;grid-template-columns:repeat(auto-fit,minmax(min(100%,16rem),1fr))}
article{padding:1rem;background:#f6eddb;border-radius:.55rem}
button{font:inherit;color:white;background:#8b391c;border:0;border-radius:.3rem;cursor:pointer;min-height:44px;padding:.6rem .8rem;margin-top:.6rem}
:focus-visible{outline:3px solid #145b55;outline-offset:3px}
audio{display:block;width:100%;margin:.5rem 0}
"""
JS = """
const whole=document.getElementById('whole'), statusLine=document.getElementById('status');
const tracks=Array.from(document.querySelectorAll('audio'));
function pauseOthers(track){for(const t of tracks)if(track!==t)t.pause()}
for(const track of tracks){
 track.addEventListener('play',()=>pauseOthers(track));
 track.addEventListener('error',()=>{statusLine.textContent='Audio unavailable. Verify or replay this private export.'});
}
for(const button of document.querySelectorAll('button')){
 button.addEventListener('click',()=>{
  pauseOthers(whole);
  whole.pause();
  whole.currentTime=Number(button.dataset.sample)/16000;
  statusLine.textContent=button.dataset.name+' window starts at '+whole.currentTime.toFixed(3)+' s. Play to hear the rest.';
  whole.focus();
 });
}
"""


def page(permit: Permit, audio: Audio, row: Trial) -> bytes:
    audio.check()
    if (
        row.subject != audio.subject
        or row.subject.source != permit.sha256
        or row.subject.permission != fingerprint(permit.model_dump())
    ):
        raise ValueError("different source")
    distinct = len({row.profile.peak(i)[1:] for i in range(len(SOUNDS))})
    summary = f"{len(SOUNDS)} searches · {distinct} distinct window" + (
        "s" if distinct != 1 else ""
    )
    fragments: list[str] = []
    for i, name in enumerate(SOUNDS):
        score, start, end = row.profile.peak(i)
        label = "Weak match" if score < SCALE // 2 else "Unverified match"
        fragments.append(f"""
        <article aria-labelledby="s{i}" data-start="{start}" data-end="{end}">
         <small>Search {i + 1} · {start / RATE:.3f} to {end / RATE:.3f} s</small>
         <h2 id="s{i}">{name}?</h2>
         <strong>{label}</strong> · {score / SCALE:.6f}
         <audio controls preload="auto" aria-label="Play {name} window" src="{wav(audio.pcm[2 * start : 2 * end])}"></audio>
         <button data-sample="{start}" data-name="{name}" aria-label="Find {name} window in recording">Find in recording</button>
        </article>""")
    script_hash = encoded(sha256(JS.encode()).digest())
    style_hash = encoded(sha256(CSS.encode()).digest())
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'sha256-{script_hash}'; style-src 'sha256-{style_hash}'; media-src data:; base-uri 'none'; form-action 'none'">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Private listening · ANDAAZ</title><style>{CSS}</style></head>
<body><header><strong>ANDAAZ · Private listening</strong>
<h1>{html.escape(permit.dish)}</h1>
<p>{html.escape(permit.credit)}</p></header>
<h2>Recording audio</h2>
<audio id="whole" controls preload="auto" aria-label="Recording audio" src="{wav(audio.pcm)}"></audio>
<p><strong>{summary}.</strong> Searches that point to the same time share the same audio.</p>
<p id="status" role="status">Play a short window below or find its start in the recording.</p>
<main>{"".join(fragments)}</main>
<p><strong>Experimental search only.</strong> Even when a sound is absent, YAMNet still returns its highest scoring window. These scores are uncalibrated. Listen before making a private note.</p>
<p>This file contains the full normalized audio. Keep it private. Owner notes are stored separately. No sound claims enter lessons or answers.</p>
<small>YAMNet · AudioSet classes · 16 kHz · PCM {row.subject.pcm[:16]}</small>
<script>{JS}</script></body></html>""".encode()


def export(permit: Permit, book: Bookmarks, row: Trial) -> Path:
    body = page(permit, book.audio, row)
    path = book.folder / f"listen-{row.checksum}-v2.html"
    with lock_job(book.folder):
        saved = Trial.model_validate_json(
            checked_file(book.folder / f"response-{row.slot}.json", 150_000)
        )
        if saved != row:
            raise ValueError("changed profile")
        book.recheck()
        if not path.exists():
            save_new(book.folder, path.name, body)
        if checked_bytes(path, 9_000_000) != body:
            raise ValueError("changed private listening file")
    return path


def show(row: Trial, notes: tuple[Note, ...]) -> None:
    print(
        f"Recorded CPU analysis {row.elapsed_us} µs · {len(row.profile.windows)} windows · owner revision {len(notes)}"
    )
    for i, name in enumerate(SOUNDS):
        score, a, b = row.profile.peak(i)
        state = current(notes, i) or "unreviewed"
        print(
            f"{i + 1}  {name}?  samples [{a}, {b})  uncalibrated {score / SCALE:.6f}  owner: {state}"
        )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=MODES)
    parser.add_argument("--manual", action="store_true")
    args = parser.parse_args()
    try:
        permit, book = open_book(args.manual)
        if args.mode in ("run", "retry"):
            _, fresh = book.run(load_model, retry=args.mode == "retry")
            print("New CPU analysis" if fresh else "Using saved analysis")
        row, notes = book.review()
        show(row, notes)
        if args.mode == "note":
            which = input("Search number (1, 2 or 3): ").strip()
            choice = input("1 heard, 2 not heard, 3 uncertain, 4 withdraw: ").strip()
            if which not in ("1", "2", "3") or choice not in ("1", "2", "3", "4"):
                raise ValueError("invalid choice")
            edit = change(notes, row, int(which) - 1, ANSWERS[int(choice) - 1])
            show(*book.review(edit))
        elif args.mode != "status":
            print("Private audio only ·", export(permit, book, row))
        return 0
    except (ValueError, OSError, EOFError, RuntimeError) as exc:
        print(
            f"Listening unavailable ({type(exc).__name__}). Check permission, continuous audio, pinned assets and saved files. Only retry after an interrupted pass.",
            file=sys.stderr,
        )
        return 2


if __name__ == "__main__":
    raise SystemExit(owner_command(main))
