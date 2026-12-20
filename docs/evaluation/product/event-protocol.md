# Independent speech discovery and event retrieval · development protocol

Starting revision 240e384. Exploratory on **known** English development clips only. The locked [word data](anchor-inputs.json), [operation groups](anchor-grades.json), [clock](navigation-clocks.json) and [original references](../rc2/development.json) establish the inputs. Retain all three recordings in the same order. Keep the reserved inputs and the original study sealed. No model calls in this stage.

## 1 · Remove the page limit

Hypothesis. A limit on display and vision requests loses discoverable operations even with identical speech recognition. Compare the first nine clause anchors, all anchors, and nine-at-a-time pages over the same complete first-per-clause index. Require page concatenation equal to the unbounded index, exact unmodified source spans, matching word clocks, no added model calls and no previously correct pointer lost. A previous 17/41 score used a different utterance matcher. Score this comparison by earliest unique graded word ID **and** strict speech overlap. No second chances for duplicates. Report TP, FP, FN, precision, recall and F1 per recording, including negative, conditional, repeated, hidden and unmatched cases. A navigable mention alone cannot certify a full instruction, amount or action.

## 2 · Find candidate moments before invoking vision

Hypothesis. Local extraction can sample the whole action index cheaply, even when only one page is displayed. Protect the existing three local bin centers per marker, from word onset to the next operation in that line, four seconds or line end. Test three additions up to six **navigation** positions per operation. These are decoded source times. No extension of the visual inference budget.

* Control with up to six positions restricted to the original window.
* Fixed extension from three seconds before onset to five seconds after the word, clipped to media.
* Action-aware extension. Use nearby speech boundaries, include action lead and lag, look farther ahead for transfers, changes and slow states. Cap total search extent at twelve seconds. Prefer positions distributed over uncovered time. Preserve the parent line, provenance, scope and explicit out-of-line flags.
* A separate control uses up to three positions per unrestricted marker. Record the budget change when comparing with a nine-marker page. Count repeated times across markers and distinct decoded frames. Never claim equal cost where the number of slots differs.

Match candidates only to their own unique matched action. Keep all 31 visible and ten hidden cases. Report exact intersection with half-open target intervals and distance within 2,000 ms separately. Also count cases with any possible tick in the window, wrong references, per-record elapsed time and process high-water memory. Require zero invalid ticks, no lost exact or tolerance success versus the three-position control, and more exact hits to qualify an extension. Prefer the cheaper scheme if outcomes tie. If a scheme exchanges losses with a competing scheme, retain both evaluations and report those losses.

Timing credit is insufficient for a visual correctness claim. Lock selections before separate provisional, image-based review of every distinct proposed exact candidate using the operation and the actual pixels. Include unresolved and unobtainable views as failures. Do not relabel old decisions. Only report exact-and-relevant availability for reviewed arms. Never substitute AI review for independent evidence.

## 3 · Improve discovery

Inspect false positive, missed and ambiguous classes only after measuring step 2. Freeze the next comparison before scoring it. Require an improvement in precision or recall without losing a previous matched operation, reducing either metric, introducing a claim or changing a clock. Retain the original index as a retrieval fallback. Any semantic or model pilot requires a separate protocol, frozen candidate set and measured headroom. Timings are workstation measurements and descriptive totals on three correlated recordings carry no generalization guarantee.
