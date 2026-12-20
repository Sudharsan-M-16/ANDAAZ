"""Render the byte-reviewed, local-file player from the public projection only."""

from base64 import b64encode
from hashlib import sha256
from html import escape

from andaaz.v1_public import Card, PublicRecipe

_STYLE = """
*{box-sizing:border-box}
:root{color:#1e332e;background:#fbf8f0;font:100%/1.5 system-ui,sans-serif;
 --line:#d5d5c6;--leaf:#185343;--spice:#9b3c1d;--paper:#fbf8f0}
body{margin:0 auto;max-width:86rem;padding:0 clamp(1rem,4vw,4rem) 3rem}
header,.brand,.topline,.framebar,.legend{display:flex;align-items:center}
header,.topline{justify-content:space-between;gap:1rem;flex-wrap:wrap}
header{padding:1.15rem 0;border-bottom:1px solid var(--line)}
.brand{gap:.7rem;color:var(--leaf);font:700 1.3rem/1 Georgia,serif;letter-spacing:.12em}
svg{width:2rem;height:2rem;color:var(--spice)}
a{color:var(--leaf);font-weight:650;text-underline-offset:.2rem}
main{display:grid;grid-template-columns:minmax(0,1.22fr) minmax(0,1fr);
 gap:clamp(2rem,5vw,5rem);align-items:start;margin-top:2rem}
.player{position:sticky;top:1.5rem}
h1,h2,p,ol{margin:0}
h1,h2{font-family:Georgia,serif;font-weight:500;line-height:1.08}
h1{font-size:clamp(2.7rem,5.1vw,5rem);letter-spacing:-.045em;margin:.5rem 0 1.25rem}
h2{font-size:2rem;letter-spacing:-.02em}
video{display:block;width:100%;aspect-ratio:16/9;background:#172823;object-fit:contain;border-radius:.7rem}
.topline,.label{color:var(--spice);font-size:.77rem;font-weight:750;letter-spacing:.12em;text-transform:uppercase}
.topline time,.counter{font-variant-numeric:tabular-nums}
.legend{margin-top:1rem;gap:.6rem;font-weight:650;color:var(--leaf);font-size:.95rem}
.legend:before{content:"";width:.55rem;height:.55rem;flex-shrink:0;background:currentColor;border-radius:50%}
#return:not([hidden]){display:inline-block;padding:.5rem 0;font-size:.93rem}
.note{font-size:.94rem;color:#465750;margin-top:.6rem;max-width:61ch}
ol{list-style:none;padding:0;margin-top:1.4rem}
li{border-top:1px solid var(--line);padding:1.3rem 0 1.5rem}
button{cursor:pointer;border:none;display:block;padding:0;background:none;color:inherit;text-align:left}
button:focus-visible,a:focus-visible,video:focus-visible{outline:3px solid var(--spice);outline-offset:4px}
.speech{width:100%;font:1.23rem/1.43 Georgia,serif}
.line{display:flex;align-items:center;gap:.8rem;margin-bottom:.55rem;font:650 .85rem/1.5 system-ui,sans-serif}
.counter{background:var(--leaf);color:white;padding:.22rem .7rem;border-radius:2rem;letter-spacing:.025em}
.speech:is(:hover,[aria-current]) .counter{background:var(--spice)}
.framebar{gap:.6rem;margin-top:1rem}
.frame{flex:1;min-width:0;border-radius:.35rem;position:relative}
.frame:is(:hover,[aria-current]){outline:3px solid var(--spice);outline-offset:2px}
img{display:block;width:100%;aspect-ratio:16/9;object-fit:contain;background:#172823;border-radius:inherit}
.frame time{position:absolute;bottom:.2rem;right:.2rem;color:white;background:#172823;
 border-radius:.2rem;padding:.06rem .3rem;font:650 .76rem/1.45 system-ui,sans-serif;font-variant-numeric:tabular-nums}
@media(max-width:54rem){
 main{display:block;margin-top:1rem}
 .player{position:static}
 h1{font-size:clamp(2.3rem,8vw,3.4rem);margin-bottom:.8rem}
 .moments{margin-top:1.6rem}
 header{padding:.75rem 0}
 .brand{font-size:1.05rem}
 .framebar{gap:.5rem}
}
@media(min-width:54rem) and (max-height:39rem){.player{position:static}}
"""
_SCRIPT = """
const video = document.querySelector("video");
const statusLine = document.querySelector(".legend");
const controls = [...document.querySelectorAll("[data-ms]")];
const back = document.getElementById("return");
video.addEventListener("error", () => {
  statusLine.textContent = "Video unavailable. Extract all folders together and reopen this page.";
});
for (const control of controls) {
  control.addEventListener("click", () => {
    video.pause();
    video.currentTime = Number(control.dataset.ms) / 1000;
    for (const previous of controls) previous.removeAttribute("aria-current");
    control.setAttribute("aria-current", "true");
    back.href = "#" + control.id;
    back.hidden = false;
    back.textContent = "Return to " + control.dataset.label.toLowerCase();
    statusLine.textContent = control.dataset.label + " · Paused";
    const box = video.getBoundingClientRect();
    if (box.top < 0 || box.bottom > innerHeight) {
      video.scrollIntoView({block:"center"});
      video.focus({preventScroll:true});
    }
  });
}
video.addEventListener("play", () => {
  statusLine.textContent = "Playing the original recording";
  for (const control of controls) control.removeAttribute("aria-current");
});
video.addEventListener("pause", () => {
  if (!document.querySelector("[aria-current]")) statusLine.textContent = "Recording paused";
});
"""


def _clock(ms: int) -> str:
    minute, seconds = divmod(ms // 1000, 60)
    return f"{minute}:{seconds:02d}"


def _card(c: Card) -> str:
    clock = f"{_clock(c.start_ms)}.{c.start_ms % 1000:03}"
    label = f"Quote {c.order} at {clock}"
    pictures: list[str] = []
    for index, view in enumerate(c.frames, 1):
        time = f"{_clock(view.timestamp_ms)}.{view.timestamp_ms % 1000:03}"
        title = f"View {index} for quote {c.order} at {time}"
        pictures.append(
            f'<button id="{view.frame_id}" type="button" class="frame" data-ms="{view.timestamp_ms}" '
            f'aria-label="{title}" data-label="{title}">'
            f'<img alt="" src="../{escape(view.asset)}"><time>{time}</time></button>'
        )
    return f"""<li>
<button id="{c.cue_id}" class="speech" type="button" data-ms="{c.start_ms}" data-label="{label}">
<span class="line"><span class="counter">↗ {clock}</span>
<span class="label">Quote {c.order:02}</span></span>
<span class="words">{escape(c.original_quote)}</span></button>
<div class="framebar">{"".join(pictures)}</div></li>"""


def _hash(source: str) -> str:
    return b64encode(sha256(source.encode()).digest()).decode()


def page(recipe: PublicRecipe, track: bytes) -> bytes:
    title = escape(recipe.title)
    length = _clock(recipe.duration_ms)
    return f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; base-uri 'none';
 img-src 'self' file:; media-src 'self' file: data:; form-action 'none';
 style-src 'sha256-{_hash(_STYLE)}'; script-src 'sha256-{_hash(_SCRIPT)}'">
<title>{title} · Andaaz</title>
<style>{_STYLE}</style></head>
<body>
<header><span class="brand">
<svg viewBox="0 0 36 36" fill="none" stroke="currentColor" stroke-width="2.3" stroke-linecap="round" aria-hidden="true">
<path d="M3 17h30C31 34 5 34 3 17ZM11 33h14M13 13c4-4-4-5 0-9m9 9c4-4-4-7 0-11"/></svg>ANDAAZ</span>
<a href="../media/CREDITS.txt">Source &amp; credits</a></header>
<main>
<section class="player" aria-labelledby="dish">
<div class="topline"><span>Recorded excerpt</span><span>{length} · English</span></div>
<h1 id="dish">{title}</h1>
<video controls playsinline preload="metadata" aria-label="{title} recording"
 poster="../{escape(recipe.cards[0].frames[0].asset)}" src="../{escape(recipe.video_asset)}">
<track kind="captions" label="English (automatic)" srclang="en" default
 src="data:text/vtt;base64,{b64encode(track).decode()}"></video>
<p class="legend" role="status">Choose a quote or picture to jump to that moment</p>
<a id="return" hidden></a>
<p class="note">The captions and quotes come from automatic transcription. Check the
recording for exact wording and amounts.</p>
</section>
<section class="moments" aria-labelledby="moments">
<h2 id="moments">In the cook&rsquo;s words</h2>
<p class="note">Each quote has three nearby views to explore. The pictures alone
cannot confirm an ingredient or measurement.</p>
<ol>{"".join(_card(c) for c in recipe.cards)}</ol>
</section></main>
<script>{_SCRIPT}</script></body></html>""".encode()
