# Rotated variable-rate media and playback

The [clock decision](../../decisions/0024-common-clock.md) documents the optional manual path. [Codec and browser check](../../../evidence/2a544425952deaca5725e8830d94d58cea1dc3714ddbb209d076c42cf36b0343.txt) · [Complete regression check](../../../evidence/07320d147faaae49bd6d80532f467b9d0b8c26b789a10ccdd504bbb8da014897.txt).

The test generated two 31-second MOVs with 90° display matrices, variable frame cadence, red and blue orientation bands, six changes of brightness and three isolated tones. The synthetic owner note marks a time. It contains no speech evidence. The original bytes stayed unchanged. FFmpeg checked every decoded H.264 frame. The private Chromium viewer used the synchronized WebM because the installed Chromium reported no H.264/AAC support.

| Original audio start relative to video | 30 fps frames checked | Largest transition error, MP4 | Largest transition error, WebM | Pulse onset errors, PCM |
| ---: | ---: | ---: | ---: | --- |
| +350 ms | 930 | 0 ms | 8 ms | 0, 0, 0 ms |
| −250 ms | 930 | 17 ms | 8 ms | 0, 0, 0 ms |

Both files preserved orientation in the decoded center and edge bands. For the first file, at each of 360 and 1280 CSS pixels, the offline viewer used keyboard navigation to reach the 5.5 s owner checkpoint, 2 s original cue, 3.5 s lead-in and checkpoint again. All eight frame callbacks reported the requested time, and canvas pixels matched the expected colors. The test also withdrew the synthetic owner's derivatives and verified that a blocked source could not be prepared again. The second file rejected an altered MP4 on reopen. The final error message in the receipt belongs to the deliberate subprocess timeout test, which left no published result.

The [first manual workflow run](../../../evidence/6ba64ef1d36b6870b28f89bdb5deb5acb1b2b0306d0b07871acd851f066687f7.txt) exposed a print regression. A normalized amount hid the original phrase and the paired ingredient on the Tamil and English test line. Print and guide retain both now. The original test passed unchanged. The combined run passed 51 unit and integration checks, three existing owner workflows and three new proxy cases.

These generated controls check timing, presentation and local lifecycle behavior. They cannot establish real-world speech recognition, action visibility, device support, or direct MP4 playback in this browser.
