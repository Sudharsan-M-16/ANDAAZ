# Keyboard replay across the complete index

On the existing three [development recordings](../rc2/sources.json), changing an action page by keyboard [failed to focus the newly displayed list](../../../evidence/b8e8b281cf46c92146ccb6e5a860bc216aa52a95ccb3ff533cb900cb23de7288.txt). Both paging buttons now transfer focus to the first new entry. Following the video still reveals the active row without taking keyboard focus. Word buttons include their own timestamp in the accessible name.

[Exhaustive replay](../../../evidence/4349694ad6111ba3117cd14751dbc6bfddbe63dca4b3d2b5b4b47a6ede897620.txt) · run `make clocks-check` for a fresh private development shelf. Each offline Chromium viewport used the same three validated transcript digests. Every action button in the paged list was checked against its full index, timeline position, original quote and two-second lead-in. Every transcript line and timed word was selected with Enter. The check required a settled player clock within 2 ms of each requested offset. This tests seeking. Accuracy of the recognizer’s original word times is a separate measure. Controls remained paused on word seeks. The [test](../../../scripts/clocks-check.mjs) checks both directions of navigation, page limits, reconstructed source text, line and word membership, document width, automatic axe checks on last pages and absence of HTTP requests and script errors.

| Recording | Lines | Timed words | Indexed actions | Actions after page one |
|---|---:|---:|---:|---:|
| Pasta | 5 | 149 | 11 | 2 |
| Eggplant | 18 | 170 | 15 | 6 |
| Noodles | 22 | 323 | 17 | 8 |
| Each of 360 and 1280 px | 45 | 642 | 43 | 16 |

The [original word inventory](retrieval.md) includes 645 tokens. Two empty time ranges and a word starting outside its parent line have no individual shortcut. They remain readable inside the complete line with a working start control. The index covers speech mentions, including qualified mentions. No new visual or measurement claims follow.

[Wider reader regression](../../../evidence/9ff54ba17932506ca0ac8a9d9d9590d9d7e4a42ba4008842a17259983479807e.txt) passed on the same inputs, including captions, focus, exports, print, automated accessibility checks and damaged-library refusal. The screens simulate narrow and wide viewports on desktop Chromium. No device lab, assistive technology user review or full WCAG certification is implied.
