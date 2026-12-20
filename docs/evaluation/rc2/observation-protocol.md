# Frozen second-look question

Revision 1 · 18 December 2026 · Development only. Use the thirteen existing
selected pictures from [the protected trial](trial-lock.json). The four
abstentions remain abstentions. Do not run the model on the original Jollof
trial, Mugu regression or the reserved independent recording. The same model
will inspect the same image twice, so agreement is correlated.

The original closed vocabulary demands specificity even when only a stream,
utensil or visible surface is clear. The first question is whether dropping
unsupported vessel, color-change and ingredient detail produces fewer false
assertions. The second is whether an image-only check can block unsupported
contact without losing supported descriptions. Relevance to speech, timing,
and correctness of visual wording are distinct.

1. Preserve the original frame, text and response. Project each allowed
   label onto at most one visual property it entails. Drop any label whose
   remaining property would be too generic to help a learner, such as
   unspecified pieces, a generic container or a named dish. Never infer a new
   color, action, quantity or ingredient. This control requires no model calls.
2. Also test requiring an explicit matching property from one fresh,
   tool-free Strands turn on only the exact selected JPEG. Provide no quote,
   candidate order or first answer. Omit the check for suppressed captions
   and for selections that have already consumed two vision attempts. A
   failure, invalid answer or unclear property withholds the claim. Never
   promote a different property and never treat a missing observation as a
   frame abstention. Cache with exact input, model, SDK, schema, settings and
   prompt identities. One observation check at most, no retry.
3. Before inspecting those responses, grade the projected phrases directly
   on the selected pixels. A stream must actually be present. For contact,
   the utensil must visibly meet food. A cropped handle alone, a utensil
   hovering over the cookware or a person holding a pan is insufficient.
   Score all thirteen images. Withheld labels earn no credit. Report
   supported / selected, unsupported / spoken descriptions, abstentions,
   lost previously correct details, SDK time, tokens and every failure.
4. Fewer unsupported descriptions with no loss of supported facts warrants
   retaining a development variant. A second call must also improve on the
   zero-call control. Agreement never proves a fact or amounts to independent
   review. Changes to wording would require versioning and player support
   before any promotion.
