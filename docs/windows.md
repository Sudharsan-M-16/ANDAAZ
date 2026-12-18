# Edge and WSL playback

From the WSL workspace, run `make view-windows`. Keep that terminal running.
Open **http://127.0.0.1:5174/** in Windows Edge. Press Ctrl+C to stop.
If needed, prepare the recording with `make source && make replay` first.
This builds the static viewer and uses Windows Node.js on the same machine.
No account, proxy changes, administrator privileges or firewall changes.

For active frontend development in Linux, use `make view` on
http://127.0.0.1:5173/. A port conflict now fails instead of silently
moving the server. For a local static build on Linux use `node play.mjs`.
Only files matching the built viewer and lesson are readable. The static
server rejects writes, unexpected Host headers, unknown paths and symlinks.
A release zip can use the same launcher without the build toolchain.

## Diagnosis on 18 December 2026

On Ubuntu 24.04 WSL2 mirrored networking, no listener initially existed,
and a bounded request timed out. With Vite active, `ss -ltn` showed
127.0.0.1:5173. Both Linux curl and Windows curl.exe returned HTTP 200 on
IPv4 and localhost. Windows also read the complete result (11,715 bytes at
the Phase 1 baseline). Isolated headless Edge 159 timed out for both hostnames
without reaching Vite. The specific host networking cause is unconfirmed.
Local diagnostic logs are in `artifacts/review/edge-{timed,localhost}.log`.

`make edge-check` uses a fresh Playwright Edge profile and the Windows-native
listener. It checks the file boundary, range response, video decoding,
30.750 s selection, and continued playback, then closes its own processes.
An interrupted local blob media request can appear when seeking. The test
requires decoded video and advancing playback afterwards. The screenshot
is private at `artifacts/review/windows-edge.png`.
