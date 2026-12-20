.RECIPEPREFIX := >
.DEFAULT_GOAL := check
.PHONY: reader-process-test
reader-process-test:
> $(BIN)/pytest -q tests/test_reader_process.py tests/test_subprocesses.py tests/test_library.py tests/test_related.py tests/test_inspection.py tests/test_ingest_product.py tests/test_vault.py
.PHONY: demo-scope-test demo-scope-check demo-plan demo-key demo-rehearse demo-export demo-withdraw
demo-scope-test:
> $(BIN)/pytest -q tests/test_clearance.py tests/test_demo_scope.py tests/test_v1_public.py tests/test_candidate.py tests/test_run_documents.py tests/test_proof.py
demo-scope-check: demo-scope-test
> $(DUAL_ENV) HOME=/nonexistent timeout 45s $(BIN)/pytest -q -s tests/demo_flow.py
.PHONY: demo-browser-check
demo-browser-check: frontend-ready
> timeout 95s $(BIN)/pytest -q -s tests/demo_browser.py
demo-plan demo-key demo-rehearse demo-export demo-withdraw:
> @$(DUAL_ENV) HOME=/nonexistent timeout 90s $(PY) -B -m scripts.product.demo_scope $(patsubst demo-%,%,$@)
.PHONY: private-process-test proposals-test proposals-freeze proposals-score proposals-replay traceability-test traceability-check
private-process-test:
> $(BIN)/pytest -q tests/test_private_media.py tests/test_subprocesses.py tests/test_ingest_product.py tests/test_audio_timeline.py tests/test_local.py tests/test_editions.py tests/test_proxy_clock.py tests/test_retire.py
proposals-test:
> $(BIN)/pytest -q tests/test_proposal_trial.py tests/test_v1_arrays.py
proposals-freeze proposals-score proposals-replay:
> $(DUAL_ENV) HOME=/nonexistent timeout 2m $(PY) -B -u -m scripts.product.proposal_trial $(patsubst proposals-%,%,$@)
traceability-test:
> $(BIN)/pytest -q tests/test_traceability.py tests/test_requirements.py
traceability-check: requirements receipt-check submission-check
> $(PY) -m scripts.product.traceability --strict
verify: traceability-check
.PHONY: receipt-test receipt-check
receipt-test:
> $(BIN)/pytest -q tests/test_record.py tests/test_receipt_check.py tests/test_harness.py
receipt-check:
> $(PY) scripts/receipt_check.py
verify: receipt-check
.PHONY: fusion-test fusion-freeze fusion-score fusion-replay
fusion-test:
> $(BIN)/pytest -q tests/test_fusion.py tests/test_visibility.py tests/test_brackets.py tests/test_sequence.py tests/test_activity.py tests/test_dual.py
fusion-freeze fusion-score fusion-replay:
> $(DUAL_ENV) HOME=/nonexistent timeout 3m $(PY) -B -u -m scripts.product.fusion_trial $(patsubst fusion-%,%,$@)
.PHONY: local-budget local-reconcile allowance-test
local-budget:
> $(PY) -m scripts.local_budget
local-reconcile:
> $(PY) -m scripts.local_budget --reconcile
allowance-test:
> $(BIN)/pytest -q tests/test_allowance.py tests/test_interrupt.py tests/test_ingest_product.py tests/test_alignment.py tests/test_retire.py
.PHONY: expansion-test expansion-check expansion-freeze expansion-run expansion-replay
expansion-test:
> $(BIN)/pytest -q tests/test_expansion.py tests/test_pointers.py tests/test_passages.py tests/test_related.py
expansion-check expansion-freeze expansion-replay: frontend-ready
> $(POINTER_ENV) timeout 3m $(PY) -B -u -m scripts.product.expansion_trial $(patsubst expansion-%,%,$@)
expansion-run: frontend-ready
> $(POINTER_ENV) bash scripts/product/profile.sh expansion
.PHONY: presence-test presence-freeze presence-score presence-replay
presence-test:
> $(BIN)/pytest -q tests/test_presence.py tests/test_continuity.py tests/test_kitchen.py
presence-freeze presence-score presence-replay:
> $(DUAL_ENV) timeout 8m prlimit --as=4294967296 --cpu=470 --core=0 -- $(PY) -B -u -m scripts.product.presence_trial $(patsubst presence-%,%,$@)
.PHONY: guard-test
guard-test:
> $(BIN)/pytest -q tests/test_allowance.py tests/test_retire.py tests/test_managed_files.py tests/test_media_guards.py tests/test_local.py tests/test_proxy_clock.py tests/test_audio_timeline.py
.PHONY: continuity-test continuity-freeze continuity-replay
continuity-test:
> $(BIN)/pytest -q tests/test_continuity.py tests/test_kitchen.py tests/test_sound_linear.py
continuity-freeze continuity-replay:
> $(DUAL_ENV) timeout 8m prlimit --as=4294967296 --cpu=470 --core=0 -- $(PY) -B -u -m scripts.product.continuity_trial $(patsubst continuity-%,%,$@)
.PHONY: activity-test activity-context-freeze activity-context-run activity-context-replay activity-replay activity-probe
activity-probe:
> $(DUAL_ENV) HOME=/nonexistent timeout 3m $(PY) -B -u -m scripts.product.activity_probe
activity-test:
> $(BIN)/pytest -q tests/test_activity.py tests/test_local_choice.py tests/test_claims.py tests/test_selection.py tests/test_brackets.py tests/test_grid.py
activity-replay:
> $(DUAL_ENV) HOME=/nonexistent timeout 4m $(PY) -B -u -m scripts.product.activity_trial archived
activity-context-freeze activity-context-replay:
> $(DUAL_ENV) HOME=/nonexistent timeout 4m $(PY) -B -u -m scripts.product.activity_trial $(patsubst activity-context-%,%,$@)
activity-context-run:
> env -i PATH=/usr/bin:/bin:/usr/lib/wsl/lib LANG=C.UTF-8 HOME=/nonexistent $(RESEARCH_ENV) bash scripts/product/profile.sh activity
.PHONY: brackets-test brackets-freeze brackets-run brackets-replay
brackets-test:
> $(BIN)/pytest -q tests/test_brackets.py tests/test_sequence.py tests/test_visibility.py tests/test_grid.py
brackets-freeze brackets-replay:
> $(DUAL_ENV) HOME=/nonexistent timeout 4m $(PY) -B -u -m scripts.product.bracket_trial $(patsubst brackets-%,%,$@)
brackets-run:
> env -i PATH=/usr/bin:/bin:/usr/lib/wsl/lib LANG=C.UTF-8 HOME=/nonexistent $(RESEARCH_ENV) bash scripts/product/profile.sh brackets
.PHONY: kitchen-test kitchen-freeze kitchen-run kitchen-replay
kitchen-test:
> $(BIN)/pytest -q tests/test_kitchen.py tests/test_acoustic.py tests/test_sound_linear.py tests/test_listening.py
kitchen-freeze kitchen-run kitchen-replay:
> $(DUAL_ENV) timeout 15m prlimit --as=4294967296 --cpu=850 --core=0 -- $(PY) -B -u -m scripts.product.kitchen_trial $(patsubst kitchen-%,%,$@)
.PHONY: kitchen-acquire kitchen-verify
kitchen-acquire kitchen-verify:
> $(DUAL_ENV) timeout 30m $(PY) -B -u -m scripts.product.kitchen_set $(patsubst kitchen-%,%,$@)
.PHONY: kitchen-sources
kitchen-sources:
> $(DUAL_ENV) timeout 30m $(PY) -B -u -m scripts.product.soundbank metadata
.PHONY: agreement-test agreement-freeze agreement-score agreement-replay
agreement-test:
> $(BIN)/pytest -q tests/test_agreement.py tests/test_ctc.py
agreement-freeze agreement-score agreement-replay:
> $(DUAL_ENV) timeout 15m prlimit --as=6442450944 --cpu=900 --core=0 -- $(PY) -B -u -m scripts.product.agreement $(patsubst agreement-%,%,$@)
.PHONY: ctc-acquire ctc-verify
ctc-acquire ctc-verify:
> $(DUAL_ENV) timeout 15m $(PY) -B -u -m scripts.product.ctc_assets $(patsubst ctc-%,%,$@)
.PHONY: ctc-test ctc-freeze ctc-check ctc-run ctc-replay
ctc-test:
> $(BIN)/pytest -q tests/test_ctc.py
ctc-freeze ctc-check ctc-run ctc-replay:
> $(DUAL_ENV) timeout 15m prlimit --as=6442450944 --cpu=900 --core=0 -- $(PY) -B -u -m scripts.product.ctc_trial $(patsubst ctc-%,%,$@)
.PHONY: pointers-test pointers-check pointers-freeze pointers-run pointers-replay pointers-score
pointers-test:
> $(BIN)/pytest -q tests/test_pointers.py tests/test_visibility.py tests/test_related.py
POINTER_ENV = $(DUAL_ENV) PATH="$$(dirname "$$(command -v node)"):/usr/bin:/bin:/usr/lib/wsl/lib" HOME=/nonexistent NODE_OPTIONS=--max-old-space-size=384
pointers-check pointers-freeze pointers-replay pointers-score: frontend-ready
> $(POINTER_ENV) timeout 3m $(PY) -B -u -m scripts.product.pointer_trial $(patsubst pointers-%,%,$@)
pointers-run: frontend-ready
> $(POINTER_ENV) bash scripts/product/profile.sh pointers
.PHONY: background-test background-freeze background-score background-replay
background-test:
> $(BIN)/pytest -q tests/test_background.py tests/test_passages.py tests/test_vector_runtime.py
background-freeze background-score background-replay:
> $(DUAL_ENV) PATH="$$(dirname "$$(command -v node)"):/usr/bin:/bin" timeout 3m $(PY) -B -u -m scripts.product.background_trial $(patsubst background-%,%,$@)
.PHONY: passages-test passages-freeze passages-run passages-replay
passages-test:
> $(BIN)/pytest -q tests/test_passages.py tests/test_meaning.py tests/test_related.py
passages-freeze passages-run passages-replay:
> $(DUAL_ENV) PATH="$$(dirname "$$(command -v node)"):/usr/bin:/bin" timeout 6m prlimit --as=6442450944 --cpu=780 --core=0 -- $(PY) -B -u -m scripts.product.passages $(patsubst passages-%,%,$@)
.PHONY: statements-test
statements-test: frontend-ready
> $(BIN)/pytest -q tests/test_statements.py tests/test_v1.py tests/test_dictation.py tests/test_retire.py tests/test_editions.py tests/test_interrupt.py
> cd frontend && npm test -- src/books/recipe.test.tsx
.PHONY: contract-test contract-check
contract-test:
> $(BIN)/pytest -q tests/test_v1.py tests/test_run_documents.py tests/test_v1_arrays.py tests/test_v1_evaluation.py tests/test_v1_public.py
contract-check:
> @$(PY) -m scripts.contract_check
.PHONY: compare-freeze compare-seal compare-summary compare-cases compare-test
compare-freeze compare-seal compare-summary compare-cases:
> @$(PY) -m scripts.compare_v1 $(patsubst compare-%,%,$@)
compare-test:
> $(BIN)/pytest -q tests/test_comparison.py tests/test_v1_evaluation.py tests/test_scoring.py tests/test_inspection.py
.PHONY: clean-product-check branch-floor
clean-product-check:
> timeout 18m python3 -m scripts.product.rebuild check
branch-floor:
> $(BIN)/coverage json -o - | $(PY) -c 'import json, sys; from scripts.product.rebuild import branch_floor; t=json.load(sys.stdin)["totals"]; branch_floor(t["covered_branches"],t["num_branches"]); print("Python package branch target reached")'
.PHONY: clean-unit-check criteria-test lock-history
clean-unit-check:
> timeout 6m bash scripts/clean-check.sh unit
lock-history:
> @for file in uv.lock frontend/package-lock.json; do printf '%s ' "$$file"; git log --reverse --diff-filter=A --format='%H %aI' -- "$$file" | head -1; done
> sha256sum uv.lock frontend/package-lock.json
> $(PY) --version && node --version
criteria-test: frontend-ready
> $(BIN)/pytest -q tests/test_windows.py tests/test_scoring.py tests/test_alignment.py tests/test_review.py tests/test_retire.py tests/test_local.py tests/test_ingest_product.py tests/test_audio_timeline.py tests/test_record.py tests/test_study.py tests/test_voice.py tests/test_interrupt.py tests/test_media.py tests/test_requirements.py
> cd frontend && npm test -- src/books/
.PHONY: questions-trial questions-freeze questions-replay
questions-trial questions-freeze questions-replay: frontend-ready
> $(RESEARCH_ENV) timeout 3m $(PY) -B -u -c 'from scripts.library import create; import subprocess; subprocess.run(["node","scripts/product/questions.mjs",str(create("development")),"$(patsubst questions-%,%,$@)"],check=True,timeout=115)'
.PHONY: clocks-check
clocks-check: frontend-ready
> $(RESEARCH_ENV) timeout 8m $(PY) -B -u -c 'from scripts.library import create; import subprocess; subprocess.run(["node","scripts/clocks-check.mjs",str(create("development"))],check=True,timeout=410)'
.PHONY: network-check recipe-check questions-check
network-check recipe-check questions-check: frontend-ready
> $(RESEARCH_ENV) timeout 4m $(PY) -B -u -c 'from scripts.library import create; import subprocess; subprocess.run(["node","scripts/$@.mjs",str(create("development"))],check=True,timeout=140)'
SEARCH_MODES := current collection reviewed development
SEARCH_COMMANDS := $(addprefix related-,$(SEARCH_MODES)) $(addprefix passages-,$(SEARCH_MODES))
.PHONY: $(SEARCH_COMMANDS) related-test related-check
$(SEARCH_COMMANDS): frontend-ready
> $(DUAL_ENV) PATH="$$(dirname "$$(command -v node)"):/usr/bin:/bin" RAYON_NUM_THREADS=2 GOMAXPROCS=2 UV_THREADPOOL_SIZE=2 NODE_OPTIONS=--max-old-space-size=384 timeout 15m prlimit --as=6442450944 --cpu=720 --core=0 -- $(PY) -B -u -m scripts.related $(word 2,$(subst -, ,$@))$(if $(filter passages-%,$@), --passages)
related-test:
> $(PY) -m pytest -q tests/test_related.py
.PHONY: related-replay passages-check passages-ui-replay
related-check related-replay passages-check passages-ui-replay: frontend-ready
> $(RESEARCH_ENV) OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=4 TOKENIZERS_PARALLELISM=false timeout 5m $(PY) -B -u -m scripts.product.related_check$(if $(filter passages-%,$@), passages)$(if $(filter %-replay,$@), replay)
.PHONY: meaning-freeze meaning-test meaning-run meaning-replay
meaning-freeze:
> $(DUAL_ENV) timeout 2m $(PY) -B -u -m scripts.product.meaning_inputs
meaning-test:
> $(PY) -m pytest -q tests/test_meaning.py
meaning-run meaning-replay:
> $(DUAL_ENV) PATH="$$(dirname "$$(command -v node)"):/usr/bin:/bin" timeout 6m prlimit --as=6442450944 --cpu=780 --core=0 -- $(PY) -B -u -m scripts.product.meaning_trial $(patsubst meaning-%,%,$@)
.PHONY: meaning-assets meaning-verify
meaning-assets:
> timeout 8m $(PY) -B -u -m scripts.product.meaning_assets acquire
meaning-verify:
> $(DUAL_ENV) timeout 1m $(PY) -B -u -m scripts.product.meaning_assets verify
LISTEN = listen listen-retry listen-replay listen-status listen-note
.PHONY: $(LISTEN) $(addsuffix -manual,$(LISTEN)) listen-test listen-trial listen-check
$(LISTEN) $(addsuffix -manual,$(LISTEN)):
> $(DUAL_ENV) timeout 3m prlimit --as=4294967296 --cpu=440 --core=0 -- $(PY) -B -u -m scripts.listen $(if $(filter listen listen-manual,$@),run,$(word 2,$(subst -, ,$@))) $(if $(filter %-manual,$@),--manual)
listen-test:
> $(PY) -m pytest -q tests/test_listening.py
listen-trial:
> $(DUAL_ENV) timeout 2m prlimit --as=4294967296 --cpu=440 --core=0 -- $(PY) -B -u -m scripts.product.listen_check run
listen-check: frontend-ready
> $(RESEARCH_ENV) timeout 4m $(PY) -B -u -m scripts.product.listen_check replay
.PHONY: sound-linear sound-linear-test
sound-linear:
> $(DUAL_ENV) timeout 3m prlimit --as=4294967296 --cpu=440 --core=0 -- $(PY) -B -u -m scripts.product.sound_linear
sound-linear-test:
> $(PY) -m pytest -q tests/test_sound_linear.py
.PHONY: acoustic-lock acoustic-run acoustic-replay acoustic-test
acoustic-lock acoustic-run acoustic-replay:
> $(DUAL_ENV) timeout 5m prlimit --as=4294967296 --cpu=440 --core=0 -- $(PY) -B -u -m scripts.product.acoustic_trial $(patsubst acoustic-%,%,$@)
acoustic-test:
> $(PY) -m pytest -q tests/test_acoustic.py
.PHONY: acoustic-freeze acoustic-clips
acoustic-freeze:
> timeout 2m $(PY) -u -m scripts.product.acoustic_corpus freeze
acoustic-clips:
> timeout 12m $(PY) -u -m scripts.product.acoustic_corpus acquire
.PHONY: acoustic-assets acoustic-verify
acoustic-assets:
> timeout 5m $(PY) -u -m scripts.product.acoustic_assets acquire
acoustic-verify:
> $(RESEARCH_ENV) timeout 1m $(PY) -u -m scripts.product.acoustic_assets verify
.PHONY: link-reader-check
link-reader-check: frontend-ready
> $(RESEARCH_ENV) timeout 3m $(PY) -u -m scripts.product.link_reader
.PHONY: link-score link-test
link-score:
> $(RESEARCH_ENV) timeout 3m $(PY) -u -m scripts.product.link_score
link-test: frontend-ready
> $(PY) -m pytest -q tests/test_links.py tests/test_operations.py tests/test_discovery.py tests/test_anchor_transfer.py tests/test_library.py tests/test_motion.py
> cd frontend && npm run test -- src/books/retrieval.test.tsx
.PHONY: anchor-transfer anchor-transfer-test
anchor-transfer:
> $(RESEARCH_ENV) timeout 3m $(PY) -u -m scripts.product.anchor_transfer
anchor-transfer-test:
> $(PY) -m pytest -q tests/test_anchor_transfer.py tests/test_grid.py tests/test_event_score.py
.PHONY: add-clip add-clip-test add-clip-run add-clip-check
add-clip: frontend-ready
> $(RESEARCH_ENV) timeout 15m $(PY) -m scripts.add_clip
add-clip-test:
> $(PY) -m pytest -q tests/test_add_clip.py tests/test_dictation.py tests/test_editions.py tests/test_ingest_product.py
add-clip-run add-clip-check: frontend-ready
> $(RESEARCH_ENV) timeout 10m $(PY) -u -m scripts.product.import_smoke $(patsubst add-clip-%,%,$@)
.PHONY: interrupt-test interrupt-check
interrupt-test:
> $(PY) -m pytest -q tests/test_interrupt.py tests/test_ingest_product.py tests/test_local.py tests/test_retire.py --tb=no
interrupt-check:
> $(RESEARCH_ENV) timeout 2m $(PY) -u -m scripts.product.interrupt
.PHONY: grid-prepare grid-score grid-test
grid-test:
> $(PY) -m pytest -q tests/test_grid.py
grid-score:
> $(RESEARCH_ENV) timeout 90s $(PY) -m scripts.product.grid_score
grid-prepare:
> $(RESEARCH_ENV) timeout 4m $(PY) -m scripts.product.grid
DUAL_ENV = env -i PATH=/usr/bin:/bin LANG=C.UTF-8 $(RESEARCH_ENV) OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=4 TOKENIZERS_PARALLELISM=false
.PHONY: dual-freeze dual-run dual-replay dual-score dual-test
dual-freeze dual-run dual-replay:
> $(DUAL_ENV) timeout 5m prlimit --as=6442450944 --cpu=880 --core=0 -- $(PY) -B -u -m scripts.product.dual_trial $(patsubst dual-%,%,$@)
dual-score:
> $(RESEARCH_ENV) timeout 90s $(PY) -m scripts.product.dual_score
dual-test:
> $(PY) -m pytest -q tests/test_dual.py
.PHONY: dual-registry dual-acquire dual-verify
dual-registry dual-acquire dual-verify:
> timeout 8m $(PY) -u -m scripts.product.dual_assets $(patsubst dual-%,%,$@)
.PHONY: mixed-run mixed-check
mixed-run mixed-check: frontend-ready
> $(RESEARCH_ENV) timeout 6m $(PY) -u -m scripts.product.mixed $(patsubst mixed-%,%,$@)
.PHONY: retirement-preview retirement-apply retirement-test retirement-check
retirement-preview retirement-apply:
> $(RESEARCH_ENV) $(PY) -m scripts.retire $(patsubst retirement-%,%,$@)
retirement-test:
> $(BIN)/pytest -q tests/test_retire.py tests/test_vault.py tests/test_editions.py tests/test_dictation.py tests/test_ingest_product.py tests/test_review.py tests/test_local.py
retirement-check: frontend-ready
> $(RESEARCH_ENV) timeout 5m $(PY) -m scripts.product.retire_smoke
.PHONY: draft-test draft-development draft-check indic-test
.PHONY: audibility-test audibility-check
audibility-test:
> $(BIN)/pytest -q tests/test_audibility.py tests/test_ingest_product.py tests/test_local.py tests/test_interrupt.py tests/test_voice.py tests/test_indic.py tests/test_dictation.py tests/test_add_clip.py tests/test_editions.py tests/test_retire.py tests/test_audio_timeline.py
audibility-check:
> $(DUAL_ENV) timeout 3m $(PY) -B -m scripts.product.audibility_check
.PHONY: indic-development indic-check
indic-development indic-check: frontend-ready
> $(RESEARCH_ENV) OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=4 timeout 5m $(PY) -B -m scripts.product.indic_check $(if $(filter indic-check,$@),check,run)
indic-test:
> $(BIN)/pytest -q tests/test_indic.py tests/test_add_clip.py tests/test_ctc.py tests/test_dictation.py tests/test_editions.py tests/test_retire.py tests/test_statements.py
draft-test:
> $(BIN)/pytest -q tests/test_dictation.py tests/test_editions.py tests/test_library.py
draft-development:
> $(RESEARCH_ENV) timeout 10m $(PY) -m scripts.product.draft_smoke run
draft-check: frontend-ready
> $(RESEARCH_ENV) timeout 5m $(PY) -m scripts.product.draft_smoke check
DRAFT_CHOICES := indic-ta indic-hi $(foreach m,small large-v3,$(foreach l,auto en hi ta,$(m)-$(l)))
DRAFT_VARIANT = $(if $(findstring indic-,$@),indic,$(if $(findstring large-v3,$@),large-v3,small))
STATEMENT_TARGETS := $(addprefix statements-,$(DRAFT_CHOICES))
FRAME_TARGETS := $(addprefix frames-,$(DRAFT_CHOICES))
INSPECT_TARGETS := $(addprefix inspect-,$(DRAFT_CHOICES))
INSPECT_ARGS = $(if $(filter 1,$(START)),--start) $(if $(filter 1,$(RERUN)),--rerun) $(if $(filter 1,$(EXTEND)),--extend)
.PHONY: trace-test
trace-test: frontend-ready
> $(BIN)/pytest -q tests/test_inspection.py tests/test_selection.py tests/test_vector_runtime.py tests/test_dictation.py tests/test_listening.py tests/test_editions.py tests/test_library.py tests/test_links.py tests/test_observations.py
> cd frontend && npm test -- src/books/editHistory.test.tsx
.PHONY: $(INSPECT_TARGETS) inspect-manual inspect-edition selection-test selection-check
inspect-manual inspect-edition:
> $(RESEARCH_ENV) $(PY) -m scripts.inspect_frames $(patsubst inspect-%,%,$@) $(INSPECT_ARGS)
$(INSPECT_TARGETS):
> $(RESEARCH_ENV) $(PY) -m scripts.inspect_frames draft $(DRAFT_VARIANT) $(lastword $(subst -, ,$@)) $(INSPECT_ARGS)
selection-test:
> $(BIN)/pytest -q tests/test_selection.py tests/test_local_choice.py tests/test_inspection.py tests/test_claims.py tests/test_allowance.py tests/test_retire.py tests/test_run_documents.py
selection-check:
> $(BIN)/pytest -q -s tests/selection_flow.py
CARD_TARGETS := $(addprefix cards-,$(DRAFT_CHOICES))
REVIEW_TARGETS := $(addprefix read-cards-,$(DRAFT_CHOICES))
.PHONY: $(REVIEW_TARGETS) read-cards-manual read-cards-edition card-reader-test card-reader-check
read-cards-manual read-cards-edition: frontend-ready
> $(PY) -m scripts.frames --read-cards $(patsubst read-cards-%,%,$@) $(if $(filter 1,$(EXTEND)),--extend)
$(REVIEW_TARGETS): frontend-ready
> $(PY) -m scripts.frames --read-cards draft $(DRAFT_VARIANT) $(lastword $(subst -, ,$@)) $(if $(filter 1,$(EXTEND)),--extend)
card-reader-test: frontend-ready
> $(BIN)/pytest -q tests/test_card_review.py tests/test_claims.py tests/test_library.py tests/test_retire.py
> cd frontend && npm test -- src/books/proof.test.tsx src/books/retrieval.test.tsx
card-reader-check: frontend-ready
> $(RESEARCH_ENV) timeout 8m $(PY) -B -m scripts.product.card_read_check
.PHONY: $(CARD_TARGETS) cards-manual cards-edition cards-test cards-check
cards-manual cards-edition:
> $(PY) -m scripts.frames --cards $(patsubst cards-%,%,$@) $(if $(filter 1,$(EXTEND)),--extend)
$(CARD_TARGETS):
> $(PY) -m scripts.frames --cards draft $(DRAFT_VARIANT) $(lastword $(subst -, ,$@)) $(if $(filter 1,$(EXTEND)),--extend)
.PHONY: cards-validation
cards-validation:
> $(BIN)/pytest -q tests/test_claims.py tests/test_alignment.py tests/test_review.py --cov=andaaz.claims --cov=andaaz.v1_cards --cov=andaaz.card_file --cov-report=term-missing
cards-test:
> $(BIN)/pytest -q tests/test_claims.py tests/test_frames.py tests/test_frame_bundle.py tests/test_statements.py tests/test_v1.py tests/test_retire.py
cards-check: frames-check
.PHONY: $(FRAME_TARGETS) frames-manual frames-edition frames-test frames-check
frames-manual frames-edition:
> $(PY) -m scripts.frames $(patsubst frames-%,%,$@) $(if $(filter 1,$(EXTEND)),--extend)
$(FRAME_TARGETS):
> $(PY) -m scripts.frames draft $(DRAFT_VARIANT) $(lastword $(subst -, ,$@)) $(if $(filter 1,$(EXTEND)),--extend)
frames-test:
> $(BIN)/pytest -q tests/test_frames.py tests/test_frame_bundle.py tests/test_statements.py tests/test_v1.py tests/test_retire.py
frames-check: frontend-ready
> $(RESEARCH_ENV) timeout 180s $(PY) -B -m scripts.product.frames_check
> $(BIN)/pytest -q -s tests/statement_flow.py
.PHONY: $(STATEMENT_TARGETS) statements-manual statements-edition statements-check
statements-manual statements-edition:
> $(PY) -m scripts.statements $(patsubst statements-%,%,$@)
$(STATEMENT_TARGETS):
> $(PY) -m scripts.statements draft $(DRAFT_VARIANT) $(lastword $(subst -, ,$@))
statements-check: frontend-ready
> $(RESEARCH_ENV) timeout 120s $(PY) -B -m scripts.product.statements_check
> $(BIN)/pytest -q -s tests/statement_flow.py
DRAFT_TARGETS := $(addprefix dictate-,$(DRAFT_CHOICES)) $(addprefix draft-read-,$(DRAFT_CHOICES))
.PHONY: $(DRAFT_TARGETS)
$(DRAFT_TARGETS):
> $(if $(filter dictate-indic-%,$@),$(DUAL_ENV),$(RESEARCH_ENV)) timeout 12m $(PY) -m scripts.$(if $(filter draft-read-%,$@),editions read --draft,dictate) $(DRAFT_VARIANT) $(lastword $(subst -, ,$@))
.PHONY: vault-pack vault-verify vault-restore vault-test vault-check
vault-pack vault-verify vault-restore:
> $(RESEARCH_ENV) timeout 5m $(PY) -m scripts.vault $(patsubst vault-%,%,$@)
vault-test:
> $(BIN)/pytest -q tests/test_vault.py tests/test_library.py
vault-check: frontend-ready
> $(RESEARCH_ENV) timeout 5m $(PY) -m scripts.product.vault_smoke
.PHONY: manual-flow
manual-flow: frontend-ready
> timeout 5m $(BIN)/pytest -q tests/edition_flow.py
.PHONY: manual-proxy proxy-test proxy-check
manual-proxy:
> $(RESEARCH_ENV) timeout 10m $(PY) -m scripts.editions proxy --manual
proxy-test:
> $(BIN)/pytest -q tests/test_proxy_clock.py tests/test_audio_timeline.py tests/test_editions.py tests/test_retire.py
proxy-check: frontend-ready
> timeout 5m $(BIN)/pytest -q -s tests/proxy_flow.py
.PHONY: observe-check
observe-check: frontend-ready
> $(RESEARCH_ENV) timeout 4m $(PY) -u -m scripts.product.observe_check
.PHONY: observe-test
observe-test: frontend-ready
> $(BIN)/pytest -q tests/test_observations.py tests/test_editions.py tests/test_vault.py tests/test_library.py
> cd frontend && npm run test -- src/books/observations.test.tsx
.PHONY: edition-observe manual-observe
.PHONY: edition-test edition-status edition-apply edition-replay edition-withdraw edition-read manual-status manual-apply manual-replay manual-withdraw manual-read
edition-test:
> $(BIN)/pytest -q tests/test_editions.py tests/test_library.py tests/test_ingest_product.py tests/test_local.py
edition-observe edition-status edition-apply edition-replay edition-withdraw edition-read:
> $(PY) -m scripts.editions $(patsubst edition-%,%,$@)
manual-observe manual-status manual-apply manual-replay manual-withdraw manual-read:
> $(PY) -m scripts.editions $(patsubst manual-%,%,$@) --manual
.PHONY: indic-browser indic-probes
indic-browser: frontend-ready
> $(RESEARCH_ENV) timeout 100s $(PY) -c 'from scripts.library import create; import subprocess; subprocess.run(["node","tests/indic_browser.mjs",str(create("development"))],check=True,timeout=60)'
indic-probes:
> $(PY) tests/indic_probes.py
.PHONY: speech-clocks
speech-clocks:
> $(PY) -m scripts.product.word_clocks
.PHONY: transfer-compare transfer-replay
transfer-compare:
> $(BIN)/pytest -q tests/test_speech_pairs.py tests/test_transfer.py
> $(PY) -m scripts.product.transfer_compare
transfer-replay:
> $(RESEARCH_ENV) timeout 5m $(PY) -m scripts.product.transfer replay small.en
> $(RESEARCH_ENV) timeout 5m $(PY) -m scripts.product.transfer replay small
> $(RESEARCH_ENV) timeout 5m $(PY) -m scripts.product.transfer replay large-v3
.PHONY: transfer-fetch transfer-freeze transfer-small.en transfer-small transfer-large-v3
transfer-fetch transfer-freeze:
> timeout 10m $(PY) -m scripts.product.transfer $(patsubst transfer-%,%,$@)
transfer-small.en transfer-small transfer-large-v3:
> $(RESEARCH_ENV) timeout 50m $(PY) -m scripts.product.transfer run $(patsubst transfer-%,%,$@)
.PHONY: library-development library-development-check local-library local-library-reviewed local-library-collection local-library-check
library-development library-development-check: frontend-ready
> $(RESEARCH_ENV) timeout 200s $(PY) -m scripts.library development $(if $(filter %-check,$@),--check)
.PHONY: library-intake-check
library-intake-check: frontend-ready
> cd artifacts/product/intake && $(RESEARCH_ENV) timeout 200s ../../../$(PY) -m scripts.library current --check
local-library local-library-reviewed local-library-collection local-library-check: frontend-ready
> $(RESEARCH_ENV) timeout 12m $(PY) -m scripts.library $(if $(filter %-reviewed,$@),reviewed,$(if $(filter %-collection,$@),collection,current)) $(if $(filter %-check,$@),--check)
.PHONY: binding-probes
binding-probes:
> $(PY) -m scripts.product.bindings
.PHONY: library-score library-language-test
library-score:
> $(PY) -m scripts.product.lookup
library-language-test: frontend-ready
> cd frontend && npm test -- src/books/
.PHONY: library-test
library-test:
> $(BIN)/pytest -q tests/test_library.py tests/test_ingest_product.py tests/test_local.py tests/test_operations.py
.PHONY: requirements
verify: requirements
requirements:
> $(PY) scripts/requirements.py
.PHONY: activity-check
activity-check: frontend-ready
> $(RESEARCH_ENV) timeout 6m $(PY) -u -c 'from scripts.library import create; import subprocess; f=str(create("development")); [subprocess.run(["node","scripts/activity-"+name+".mjs",f],check=True,timeout=260) for name in ("faults","check")]'
.PHONY: motion-prepare motion-test motion-score
motion-prepare:
> $(RESEARCH_ENV) timeout 4m $(PY) -m scripts.product.motion_study
motion-score:
> $(RESEARCH_ENV) timeout 1m $(PY) -m scripts.product.motion_score
motion-test:
> $(BIN)/pytest -q tests/test_motion.py tests/test_subprocesses.py tests/test_windows.py tests/test_local.py
.PHONY: mounted-check
mounted-check: frontend-ready
> timeout 2m node scripts/product/mounted.mjs

.PHONY: visibility-test visibility-freeze visibility-check visibility-run visibility-replay visibility-score
visibility-test:
> $(BIN)/pytest -q tests/test_visibility.py tests/test_sequence.py
visibility-freeze visibility-check visibility-replay visibility-score:
> env -i PATH=/usr/bin:/bin LANG=C.UTF-8 HOME=/nonexistent $(RESEARCH_ENV) timeout 2m $(PY) -m scripts.product.visibility_trial $(patsubst visibility-%,%,$@)
visibility-run:
> env -i PATH=/usr/bin:/bin:/usr/lib/wsl/lib LANG=C.UTF-8 HOME=/nonexistent $(RESEARCH_ENV) bash scripts/product/profile.sh visibility

.PHONY: sequence-inputs
.PHONY: sequence-validate sequence-run sequence-replay sequence-score
sequence-validate sequence-replay sequence-score:
> $(RESEARCH_ENV) timeout 2m $(PY) -m scripts.product.sequence_trial $(patsubst sequence-%,%,$@)
sequence-run:
> $(RESEARCH_ENV) bash scripts/product/profile.sh sequence
sequence-inputs:
> timeout 4m $(PY) -m scripts.product.sequence_inputs

.PHONY: operations operation-test
operations:
> $(PY) -m scripts.product.operation_study
operation-test:
> $(BIN)/pytest -q tests/test_operations.py tests/test_action_terms.py tests/test_discovery.py tests/test_windows.py tests/test_sequence.py

.PHONY: events events-test event-sheets event-score
event-score:
> $(PY) -m scripts.product.event_score
event-sheets:
> $(PY) -m scripts.product.sheets
events:
> $(PY) -m scripts.product.events
events-test:
> $(BIN)/pytest -q tests/test_discovery.py tests/test_windows.py tests/test_event_score.py

.PHONY: product-public-rc1
product-public-rc1:
> timeout 90s env -i PATH=/usr/bin:/bin LANG=C.UTF-8 HOME=/nonexistent $(PY) -m scripts.product.public_rc1

.PHONY: product-transport
product-transport:
> git diff --quiet 2534408bcac706f5cac11abee1b6c70fe765fca6 -- src/andaaz/strands_local.py src/andaaz/alignment.py src/andaaz/contracts.py src/andaaz/proof.py scripts/check_film.py uv.lock
> timeout 45s env -i PATH=/usr/bin:/bin LANG=C.UTF-8 HOME=/nonexistent AWS_EC2_METADATA_DISABLED=true OTEL_SDK_DISABLED=true ANDAAZ_OFFLINE_WIRE_CHECK=1 $(PY) -m pytest -q -s --tb=short tests/product_transport.py

.PHONY: product-navigation-browser product-navigation-lines product-navigation-clocks product-navigation-score product-navigation-test
product-navigation-test:
> $(BIN)/pytest -q -s tests/test_navigation.py

product-navigation-lines:
> timeout 150s node scripts/product/navigation.mjs --lines

product-navigation-score:
> $(PY) -m scripts.product.navigation score

product-navigation-clocks:
> $(PY) -m scripts.product.navigation clocks

product-navigation-browser:
> timeout 150s node scripts/product/navigation.mjs

.PHONY: product-recount
product-recount:
> bash scripts/product/recount.sh

.PHONY: product-disclosure product-history
product-history:
> $(PY) -m scripts.product.history

product-disclosure:
> PYTHONPATH=scripts $(PY) -m scripts.product.disclosure

.PHONY: product-review product-review-check product-review-edge
product-review: product-protect
> $(PY) -m scripts.product.desk
product-review-check: product-review
> timeout 75s node scripts/product/desk-check.mjs
product-review-edge: product-review
> timeout 120s node.exe "$$(wslpath -w "$$PWD/scripts/product/desk-check.mjs")"

.PHONY: product-losses
product-losses:
> $(PY) -m scripts.product.losses

.PHONY: product-inventory-freeze product-inventory-4b product-inventory-8b product-inventory-verify product-inventory-score
product-inventory-freeze product-inventory-verify product-inventory-score:
> $(PY) -m scripts.product.inventory $(patsubst product-inventory-%,%,$@)
product-inventory-4b product-inventory-8b:
> $(RESEARCH_ENV) bash scripts/product/profile.sh $(patsubst product-%,%,$@)

.PHONY: product-build-check product-preview product-preview-check
product-build-check:
> $(PY) scripts/preview.py
product-preview:
> $(PY) scripts/preview.py --package
product-preview-check: product-preview
> timeout 60s node scripts/product/player.mjs --check-player

.PHONY: product-film-render product-film-check product-film-edge
product-film-render: product-build-check
> node scripts/product/film.mjs --plates
> timeout 8m node scripts/product/render.mjs
product-film-check: product-build-check
> $(PY) scripts/preview_film.py
product-film-edge:
> timeout 140s node.exe "$$(wslpath -w "$$PWD/scripts/product/playback.mjs")"

.PHONY: product-screen
product-screen:
> $(PY) -m scripts.product.screen
.PHONY: product-reserve product-reserve-status product-reserve-check
product-reserve:
> $(PY) -m scripts.product.reserve
product-reserve-status:
> $(PY) -m scripts.product.reserve --status
product-reserve-check: product-reserve
> timeout 30s node scripts/product/reserve.mjs

.PHONY: product-property-4b product-property-8b product-classic-8b product-replay
product-property-4b product-property-8b product-classic-8b:
> $(RESEARCH_ENV) bash scripts/product/profile.sh $(patsubst product-%,%,$@)
product-replay:
> $(PY) -m scripts.product.vision verify
.PHONY: product-score
product-score:
> $(PY) -m scripts.product.score
.PHONY: product-order-prepare product-order product-order-check product-order-count
product-order-prepare:
> $(PY) -m scripts.product.ordering prepare
product-order:
> $(RESEARCH_ENV) bash scripts/product/profile.sh ordering
product-order-check:
> $(PY) -m scripts.product.ordering verify
product-order-count:
> $(PY) -m scripts.product.ordering count
.PHONY: product-retrieval
product-retrieval:
> $(PY) -m scripts.product.speech
.PHONY: product-window-prepare product-window product-window-check
product-window-prepare:
> $(PY) -m scripts.product.wide prepare
product-window:
> $(RESEARCH_ENV) timeout 10m $(PY) -m scripts.product.wide run
product-window-check:
> $(PY) -m scripts.product.wide verify
.PHONY: product-language-assets product-language product-language-check
product-language-assets:
> timeout 12m $(PY) -m scripts.product.language_assets
product-language:
> $(RESEARCH_ENV) timeout 20m $(PY) -m scripts.product.language run
product-language-check:
> $(RESEARCH_ENV) timeout 2m $(PY) -m scripts.product.language verify
.PHONY: product-large-assets product-large product-large-check
.PHONY: product-language-score
product-language-score:
> $(PY) -m scripts.product.paired
product-large-assets:
> timeout 20m $(PY) -m scripts.product.language_assets large
product-large:
> $(RESEARCH_ENV) timeout 75m $(PY) -m scripts.product.language run large
product-large-check:
> $(RESEARCH_ENV) timeout 2m $(PY) -m scripts.product.language verify large
.PHONY: product-intake product-intake-check
.PHONY: product-anchors-prepare product-anchors product-anchors-check
product-anchors-prepare:
> $(PY) -m scripts.product.anchors prepare
product-anchors:
> $(RESEARCH_ENV) timeout 18m $(PY) -m scripts.product.anchors run
product-anchors-check:
> $(RESEARCH_ENV) timeout 2m $(PY) -m scripts.product.anchors verify
.PHONY: product-grouping
product-grouping:
> $(PY) -m scripts.product.grouping
.PHONY: product-phrases
product-phrases:
> $(PY) -m scripts.product.phrases
.PHONY: product-controls product-quiet product-quiet-check
product-controls:
> $(RESEARCH_ENV) timeout 6m $(PY) -m scripts.product.controls
product-quiet:
> $(RESEARCH_ENV) timeout 8m $(PY) -m scripts.product.quiet run
product-quiet-check:
> $(RESEARCH_ENV) timeout 2m $(PY) -m scripts.product.quiet verify
.PHONY: product-speech-controls product-speech-screen product-speech-check
product-speech-controls:
> $(RESEARCH_ENV) timeout 5m $(PY) -m scripts.product.screen_audio prepare
product-speech-screen:
> $(RESEARCH_ENV) timeout 3m $(PY) -m scripts.product.screen_audio run
product-speech-check:
> $(RESEARCH_ENV) timeout 2m $(PY) -m scripts.product.screen_audio verify
.PHONY: product-quiet-integration
product-quiet-integration:
> $(RESEARCH_ENV) timeout 2m $(PY) -m scripts.product.check_voice
.PHONY: product-intake-browser
product-intake-browser: frontend-ready
> cd artifacts/product/intake && ../../../$(PY) scripts/ingest.py smoke
.PHONY: product-owner-browser
product-owner-browser: frontend-ready
> $(RESEARCH_ENV) timeout 4m $(PY) tests/owner_viewer.py
product-intake:
> $(RESEARCH_ENV) timeout 20m $(PY) -m scripts.product.intake run
product-intake-check:
> $(RESEARCH_ENV) timeout 3m $(PY) -m scripts.product.intake verify
.PHONY: research-media research-profile research-baseline
RESEARCH_ENV := HF_HUB_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1 OTEL_SDK_DISABLED=true AWS_EC2_METADATA_DISABLED=true NO_PROXY=localhost,127.0.0.1
research-media:
> $(PY) -m scripts.rc2.media
research-profile:
> $(RESEARCH_ENV) timeout 10m $(PY) -m scripts.rc2.profile
research-baseline:
> $(RESEARCH_ENV) timeout 20m $(PY) -m scripts.rc2.live
.PHONY: research-regression research-timing research-trial
research-regression:
> $(RESEARCH_ENV) timeout 3m $(PY) -m scripts.rc2.regression
research-timing:
> $(PY) -m scripts.rc2.ablate
> $(PY) -c 'from scripts.rc2.trial import lock; lock()'
research-trial:
> $(RESEARCH_ENV) timeout 12m $(PY) -m scripts.rc2.trial
.PHONY: research-intake
research-intake:
> $(RESEARCH_ENV) timeout 16m $(PY) -m scripts.rc2.intake
.PHONY: research-observe
research-observe:
> $(RESEARCH_ENV) timeout 15m $(PY) -m scripts.rc2.observe
.PHONY: research-player
research-player:
> timeout 45s node scripts/rc2/inspect.mjs
.PHONY: research-worksheet research-check
research-worksheet:
> $(PY) -m scripts.rc2.worksheet
# Offline reconciliation requires the private development receipts. No model calls.
research-check: research-timing
> $(BIN)/pytest -q tests/test_rc2.py
> $(PY) -m scripts.rc2.counts
> $(PY) -m scripts.rc2.trace
> $(PY) -m scripts.rc2.compare
> $(PY) -m scripts.rc2.camera_report

# Compare the fallback with its original tag and the existing local submission.
.PHONY: research-fallback
research-fallback:
> test "$$(git rev-parse 'winter-hacks-2026-rc1^{tag}')" = 7a49d091026db253177b08ebed5cc5d345441efc
> test "$$(git rev-parse 'winter-hacks-2026-rc1^{commit}')" = 2534408bcac706f5cac11abee1b6c70fe765fca6
> git diff --quiet winter-hacks-2026-rc1 -- src frontend data evals schemas docs/submission docs/release docs/evaluation scripts tests README.md uv.lock pyproject.toml ':(exclude)docs/evaluation/rc2/**' ':(exclude)scripts/rc2/**' ':(exclude)tests/test_rc2.py'
> git diff --quiet --no-renames --diff-filter=DMRTUXB winter-hacks-2026-rc1 -- evidence
> cd artifacts/submission && printf '%s\n' \
>   '743ca008053af17850104e35dcc67a9668dfab7cec20d5fd3b6a8be127a01877  ANDAAZ-Winter-Hacks-2534408bcac7.zip' \
>   '94873928ee868ee8b55ccd196639a4adf771b0d6bead89de22c667e612c2b670  ANDAAZ.mp4' \
>   'b7e0edbce797d2c61b551158ce2c10b03499c5843b99c5b8909d9d01230675a7  ANDAAZ.en.srt' \
>   '05888c81240379dec711c93e7560af091cc3ed132b41b6cdac30fefe27e55107  thumbnail.jpg' | sha256sum --check

# The product branch changes code. The studies, tag, submitted assets and kit stay frozen.
.PHONY: product-protect
product-protect:
> test "$$(git rev-parse 'winter-hacks-2026-rc1^{tag}')" = 7a49d091026db253177b08ebed5cc5d345441efc
> test "$$(git rev-parse 'winter-hacks-2026-rc1^{commit}')" = 2534408bcac706f5cac11abee1b6c70fe765fca6
> git merge-base --is-ancestor e573f43c08611d3489d14953a1501ded4e131055 HEAD
> git diff --quiet e573f43c08611d3489d14953a1501ded4e131055 -- frontend/public data evals schemas docs/submission docs/release docs/evaluation scripts/film scripts/rc2 tests/test_rc2.py uv.lock pyproject.toml ':(exclude)docs/evaluation/product/**'
> git diff --quiet --no-renames --diff-filter=DMRTUXB winter-hacks-2026-rc1 -- evidence
> cd artifacts/submission && printf '%s\n' \
>   '743ca008053af17850104e35dcc67a9668dfab7cec20d5fd3b6a8be127a01877  ANDAAZ-Winter-Hacks-2534408bcac7.zip' \
>   '94873928ee868ee8b55ccd196639a4adf771b0d6bead89de22c667e612c2b670  ANDAAZ.mp4' \
>   'b7e0edbce797d2c61b551158ce2c10b03499c5843b99c5b8909d9d01230675a7  ANDAAZ.en.srt' \
>   '05888c81240379dec711c93e7560af091cc3ed132b41b6cdac30fefe27e55107  thumbnail.jpg' | sha256sum --check

BIN := .venv/bin
PY := $(BIN)/python
.PHONY: sync setup doctor lint format format-check typecheck test coverage architecture security security-audit verify check eval release frontend-ready build smoke
sync:
> UV_CACHE_DIR=/tmp/andaaz-uv uv sync --locked
setup: sync
> cd frontend && npm ci --ignore-scripts --no-fund --no-audit --cache /tmp/andaaz-npm
doctor:
> $(PY) scripts/harness.py doctor
frontend-ready:
> @test -f frontend/package-lock.json -a -d frontend/node_modules || { echo "BLOCKED: frontend lockfile and local dependencies required; see README.md"; exit 2; }
lint: frontend-ready
> $(BIN)/ruff check .
> cd frontend && npm run lint
format:
> $(BIN)/ruff check --fix .
> $(BIN)/ruff format .
format-check:
> $(BIN)/ruff format --check .
typecheck: frontend-ready
> $(BIN)/pyright
> cd frontend && npm run typecheck
test: frontend-ready
> $(BIN)/pytest -q
> cd frontend && npm test
coverage:
> $(BIN)/pytest -q --cov=andaaz --cov-report=term-missing --cov-fail-under=90
> $(MAKE) --no-print-directory coverage-totals
.PHONY: coverage-totals
coverage-totals:
> $(BIN)/coverage json -o - | $(PY) -c 'import json, sys; print(json.dumps(json.load(sys.stdin)["totals"], sort_keys=True))'
architecture:
> $(PY) scripts/harness.py architecture
security:
> $(PY) scripts/harness.py security
# Explicit network operations: skipped/unavailable audits are failures, never passes.
security-audit:
> $(BIN)/pip-audit --local
> cd frontend && npm audit --audit-level=low
build: frontend-ready
> cd frontend && npm run build
smoke: frontend-ready
> cd frontend && npm run smoke
verify: lint format-check typecheck test architecture security aws-check study-check build
> @echo "OFFLINE VERIFICATION PASSED; network audits and browser smoke are separate"
check: verify
.PHONY: submission-check
verify: submission-check
submission-check:
> $(PY) scripts/submission.py
eval:
> $(PY) scripts/harness.py eval
release: aws-check study-check film-receipts submission-check
> $(PY) scripts/harness.py release

# Explicit product workflows. Offline verification never runs models or fetches recordings.
.PHONY: source acquire process replay view
source acquire:
> $(BIN)/andaaz $@
process:
> HF_HUB_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1 OTEL_SDK_DISABLED=true AWS_EC2_METADATA_DISABLED=true timeout 30m $(BIN)/andaaz process
replay:
> $(BIN)/andaaz replay
view: frontend-ready
> cd frontend && npm run dev -- --port 5173 --strictPort
.PHONY: view-windows edge-check screenshots
view-windows: build
> node.exe "$$(wslpath -w "$$PWD/play.mjs")"
edge-check: build
> mkdir -p artifacts/review
> timeout 45s node.exe "$$(wslpath -w "$$PWD/scripts/edge-check.mjs")"
screenshots: build
> node scripts/review.mjs
.PHONY: vision-check aws-check
vision-check:
> OTEL_SDK_DISABLED=true AWS_EC2_METADATA_DISABLED=true timeout 180s $(PY) scripts/vision_check.py
aws-check:
> $(PY) scripts/vision_check.py --offline
.PHONY: worksheet
worksheet:
> $(PY) scripts/worksheet.py
.PHONY: freeze-holdout run-holdout score study-check replay-eval sources archive
freeze-holdout:
> $(PY) scripts/benchmark.py freeze
run-holdout:
> HF_HUB_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1 OTEL_SDK_DISABLED=true AWS_EC2_METADATA_DISABLED=true timeout 30m $(PY) scripts/benchmark.py run
score:
> $(PY) scripts/benchmark.py score
study-check:
> $(PY) scripts/benchmark.py check
sources: source
> $(PY) scripts/benchmark.py source
replay-eval:
> $(PY) scripts/benchmark.py replay
archive: aws-check replay replay-eval
.PHONY: review review-edit review-jollof review-edit-jollof review-private review-edit-private
review review-edit review-jollof review-edit-jollof review-private review-edit-private:
> $(PY) scripts/owner.py $(if $(findstring jollof,$@),--lesson jollof) $(if $(findstring private,$@),--lesson private) $(if $(findstring edit,$@),--edit)
.PHONY: local-check local-process local-viewer local-reviewed-viewer
local-check:
> $(PY) scripts/ingest.py check
.PHONY: local-prepare local-status local-step local-resume
local-process local-prepare local-status local-step local-resume:
> $(RESEARCH_ENV) timeout --kill-after=30s 1770s $(PY) scripts/ingest.py $(patsubst local-%,%,$@)
local-viewer: frontend-ready
> $(PY) scripts/ingest.py viewer
local-reviewed-viewer: frontend-ready
> $(PY) scripts/ingest.py reviewed
.PHONY: local-smoke
local-smoke: frontend-ready
> $(PY) scripts/ingest.py smoke
.PHONY: candidate assets-check
assets-check:
> $(PY) scripts/candidate.py
candidate: verify coverage smoke assets-check
.PHONY: clean-check
clean-check:
> bash scripts/clean-check.sh
.PHONY: freeze-check
freeze-check: aws-check study-check assets-check
> $(PY) scripts/freeze_candidate.py

# These checks never run models. Only the explicit vision-check target does new inference.
.PHONY: film-receipts film-check film-captures film-playback film-render
verify: film-receipts
film-receipts:
> $(PY) scripts/check_film.py --receipts
film-check: freeze-check
> $(PY) scripts/check_film.py
film-captures: freeze-check
> $(PY) scripts/check_film.py --with-captures
film-playback:
> timeout 55s node.exe "$$(wslpath -w "$$PWD/scripts/film/playback.mjs")"
film-render: freeze-check
> node scripts/film/art.mjs --extract
> node scripts/film/render.mjs
> $(PY) scripts/check_film.py --with-captures

# Local handoff only. The candidate and verified footage are both mandatory.
.PHONY: kit kit-check kit-movie
kit: candidate film-captures
> $(PY) scripts/build_kit.py
kit-check:
> $(PY) scripts/build_kit.py --check
kit-movie:
> timeout 80s node.exe "$$(wslpath -w "$$PWD/scripts/kit-smoke.mjs")" "$$(wslpath -w "$$PWD/artifacts/submission/ANDAAZ-Winter-Hacks-$$(git rev-parse --verify HEAD | cut -c1-12)")" --movie
