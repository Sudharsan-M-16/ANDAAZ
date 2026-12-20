# Sources, attribution and licenses

## Media used in the cookbook and competition film

**Easy Maldivian Dessert Recipe - Maldives Traditional Food** by Shaai Sattar.
[Original video](https://www.youtube.com/watch?v=XDcVASDh8WI) · [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Easy_Maldivian_Dessert_Recipe_-_Maldives_Traditional_Food.webm) · [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) · [license review](https://commons.wikimedia.org/w/index.php?title=File:Easy_Maldivian_Dessert_Recipe_-_Maldives_Traditional_Food.webm&oldid=1221657161).
The first 64 seconds supply the lesson. The original creator's spelling
appears on the title card. Adaptations include excerpting, resizing,
transcoding, selecting stills, transcribing, adding captions and AI
annotations. The film and thumbnail use extracts from this source, including
edited source audio in the film.

**AfricaRice Recipes -- Jollof rice** by africaricecenter.
[Original video](https://www.youtube.com/watch?v=hqjQBRiLnhU) · [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:AfricaRice_Recipes_--_Jollof_rice.webm) · [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) · [license review](https://commons.wikimedia.org/w/index.php?title=File:AfricaRice_Recipes_--_Jollof_rice.webm&oldid=1039472945).
The interval from 119 to 239 seconds supplies the evaluation lesson.
Adaptations include excerpting, resizing, transcoding, stills, captions,
AI annotations and screen capture in the film.

Both sources were published independently. No endorsement or personal
connection to the creators is implied. Keep credits with any shared
derivatives. The media licenses apply to those works. They do not assign
a license to the project's other code. Full source manifests are in
`data/sources/` and the player includes credits with both lessons.

## Inference and application libraries

| Component | Purpose | License |
| --- | --- | --- |
| [Strands Agents SDK 1.70.0](https://github.com/strands-agents/sdk-python) | AWS open-source multimodal orchestration | Apache-2.0, copyright Amazon.com, Inc. or its affiliates |
| [Ollama](https://github.com/ollama/ollama) and [Python client 0.6.5](https://github.com/ollama/ollama-python) | Loopback model serving and transport | MIT |
| [Qwen3-VL-4B-Instruct](https://huggingface.co/Qwen/Qwen3-VL-4B-Instruct) via [Ollama](https://ollama.com/library/qwen3-vl:4b-instruct) | Visual selection, separate evaluation-only text control | Apache-2.0 |
| [faster-whisper 1.2.1](https://github.com/SYSTRAN/faster-whisper) and [small.en](https://huggingface.co/Systran/faster-whisper-small.en) | Speech recognition | MIT |
| [CTranslate2 4.9.3](https://github.com/OpenNMT/CTranslate2) | CPU inference | MIT |
| [NumPy 2.5.5](https://numpy.org/) | Audio samples | BSD-3-Clause and included third-party notices |
| [Pydantic 2.14.4](https://docs.pydantic.dev/) | Data contracts and validation | MIT |
| [HTTPX 0.29.0](https://www.python-httpx.org/) | SDK transport error handling | BSD-3-Clause |
| [React 19.2.0, React DOM 19.2.0 and Scheduler 0.27.0](https://github.com/facebook/react) | Bundled browser runtime | MIT, reproduced below |

The user supplies Python, Node, curl, FFmpeg/FFprobe, Ollama and any
local models. No binaries or model weights are distributed here. FFmpeg
6.1.1 is invoked as a separate program. Its [licensing](https://ffmpeg.org/legal.html)
depends on the local build. The browser displays system fonts. Captures
and caption artwork use installed Ubuntu Sans, DejaVu Serif and DejaVu
Sans Mono. No font files are embedded or distributed.

Python packages and development tooling are pinned by `uv.lock` and
`frontend/package-lock.json`. The latter includes licensing information.
Tools include uv (MIT/Apache-2.0), pytest (MIT), Hypothesis (MPL-2.0),
Ruff (MIT), Pyright (MIT), pip-audit (Apache-2.0), pre-commit (MIT),
TypeScript (Apache-2.0), ESLint and typescript-eslint (MIT), Vite and Vitest
(MIT), Playwright (Apache-2.0), axe-core and its Playwright adapter (MPL-2.0).
Executable tooling is installed separately.

The organizer's [Winter Hacks idea list](https://www.wemakedevs.org/aws/winter)
includes *Andaaz Se*. ANDAAZ builds on this prompt. Its own contributions
include inspectable time-linked choices, separate quantity support, a
private review journal and a measured comparison with simpler alternatives.

## React, React DOM and Scheduler

MIT License

Copyright (c) Meta Platforms, Inc. and affiliates.

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
