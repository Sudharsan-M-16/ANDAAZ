# Private intake outside the catalog

**Outcome** · End-to-end use is real. One stream-length boundary still requires preparation outside RC1. Neither the private derivative nor its pictures or permission record belong in a submission.

[Source](protocol.md) · Bd7941a, *How to make pasta sauce*, CC BY-SA 4.0. The local test used a separate working directory under `artifacts/rc2`, a licensed-only record and `public_use=false`. The owner's inbox, the original source and release assets stayed intact. No content went to a cloud provider.

| Check | Actual result |
| --- | --- |
| Missing permission | Refused before job creation. A reviewed source and its actual digest were required. |
| Untouched Ogg | [Initial run failed](../../../evidence/64ae5158c71581d4890691033e26a743e3e598598935c83b3cf8895f47dd4f3e.txt) before model use. The 59.179 s container passed the original probe. Video ends at 59.125792 s and audio at 59.178685 s. The normalizer requested 59.166 s. Its output picture track ended at 59.125 s. Decoded-frame validation refused the extra expected frame. |
| Narrow recovery | [Private preparation](../../../scripts/rc2/intake.py) measures both zero-start streams using exact fractions, takes the shorter complete 24 fps prefix, and writes a separate 59.125 s MP4. Rechecked 1,419 decoded frames and bound the new SHA-256 to a new private record. No filler frames or lower acceptance thresholds. This is limited to the reviewed source. |
| Working lesson | [Run](../../../evidence/ceed6c80e305070514c4521a6356b506ebaf32a42f58d509e7f147fa4114b1bb.txt) produced six timed lines, three cues, nine pictures, two selections and one abstention. Three local Strands turns, 15,877 ms in SDK. Media took 39.455 s, ASR 7.827 s, alignment plus assembly 17.301 s. Initial copying and transcoding are excluded. |
| Retry and integrity | A second process request verified the sealed job with zero new inference. Altered video in memory triggered the viewer's refusal. A job interrupted after transcription still requires local review before retry. |
| New lesson in Chromium | [Keyboard checks](../../../evidence/8b0e35d8ff94cfc9348aa98a06ef93dc33fe4b6d2b296967013dd691568594b6.txt) at 360 and 1366 px exercised all three markers and cards and each candidate strip. Per viewport, nine seeks reported the expected browser media clock, all nine displayed JPEGs matched, captions and creator credit were present, and no HTTP requests occurred. The clock check measures the media API, not panel refresh latency. |
| Remaining limits | Both selections were the first picture. No earlier/selected pair was available. The abstention showed no selection link. All three cues showed unknown quantities, even though one speech line includes a count of cloves. This motivated the separate quantity experiment. |

Run `make research-intake` with the checked original, local weights and loopback provider. This exercises the **existing** private CLI, which takes raw segments. The [research comparison](timing.md) uses the catalog joiner on a different, 59.000 s proxy. Do not combine their numbers. The probe reproduced a real issue with audio tails. The workaround avoids changing the frozen validator. Cancellation after a completed provider call, independent usability and general support for damaged or misaligned material are outside this result.

The screenshots are local only, at `artifacts/rc2/intake-1366.png` and `artifacts/rc2/intake-360.png`. The viewer correctly labels the lesson as private. Its narrow header visually crowds the brand and label. No unrelated layout work was done.
