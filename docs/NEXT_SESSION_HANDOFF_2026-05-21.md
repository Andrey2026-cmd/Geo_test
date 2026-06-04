# GeoProperty Scout QLD - Next Session Handoff (2026-05-21)

This handoff records the current live truth after the batch-progress and lot_plan-oriented documentation sync.
For the canonical status, also see [PROJECT_STATUS_SUMMARY.md](PROJECT_STATUS_SUMMARY.md).

## 1. Current product state

The backend now runs the current batch-oriented Geo-AI contour:

```text
Telegram
-> webhook
-> geo_intake_agent
-> official region resolver
-> persistent backend chunk map
-> explicit chunk selection
-> execution mode selection
-> whole chunk batch conveyor OR direct lot_plan/address review
-> annotation
-> Google Drive upload
-> Google Sheets export
-> Telegram status/result reply
```

This is a live backend-owned Geo-AI pipeline with real GCP infrastructure, real Telegram, real ArcGIS/imagery calls, real Drive storage, and real Sheets export.

## 2. What is currently true

- Region chunking is backend-deterministic.
- The selected chunk is no longer split for whole-chunk execution by an AI planner.
- Whole-chunk processing uses backend-owned lot_plan batches of 20 parcels each.
- The client can choose:
  - `whole chunk`
  - `lot_plan / address`
  - `back`
- Whole-chunk execution now emits progress after each completed batch.
- Whole-chunk failures expose recovery controls only when there is a failed batch:
  - `retry batch`
  - `restart chunk`
- The customer can review one or multiple lot_plan targets inside the selected chunk.
- Direct cadastral review also works without prior chunk processing.
- `ai_fragment` remains a backend compatibility path for direct review exports, but it is no longer the main chunk-selection UX surface.
- `ChunkReview`, `FragmentReview`, and `ParcelReview` remain the customer-facing Sheets tabs.
- `Stage1Candidates` and `Stage2Review` remain internal/debug tabs.

## 3. What was just synchronized

- `docs/PROJECT_STATUS_SUMMARY.md` was updated to match the batch conveyor and current Telegram UX.
- `docs/PROJECT_SOURCE_REFERENCE.md` was updated to match the live geo-processing responsibilities.
- `docs/GOOGLE_SHEETS_CONFIGURATION.md` was updated to reflect batch-by-batch exports and the RunLog / debug-tab roles.
- `docs/TESTS_REFERENCE.md` was updated to include the new lot_plan batch and progress tests.
- `docs/PROJECT_WORK_REPORT.md` now contains the 2026-05-21 work log entry.

## 4. What remains for the next session

Start with one live end-to-end smoke check:

1. confirm a region is resolved correctly
2. confirm the chunk map is built and stored
3. choose one chunk
4. confirm the mode menu shows the current execution actions
5. run `whole chunk`
6. confirm batch-progress messages are delivered
7. confirm `retry batch` and `restart chunk` only appear when a failed batch exists
8. confirm direct lot_plan / address review still works for single and multiple targets
9. confirm Drive and Sheets artifacts appear under the current naming and row contract
10. confirm repeated delivery updates existing review-mode rows instead of creating duplicates

## 5. Key files most relevant for the next session

- `src/services/geo_processing/ingress_orchestrator.py`
- `src/services/geo_processing/chunk_mode_flow.py`
- `src/services/geo_processing/chunk_flow.py`
- `src/services/geo_processing/direct_review_pipeline.py`
- `src/services/geo_processing/stage1_candidate_pipeline.py`
- `src/services/geo_processing/stage1_fragment_planner.py`
- `src/services/geo_processing/selected_chunk_preview.py`
- `src/services/geo_processing/two_stage_region_pipeline.py`
- `src/adapters/spreadsheets/google_sheets/result_exporter.py`
- `src/use_cases/result_export/review_mode_row_builder.py`
- `src/use_cases/task_status/status_messages.py`
- `tests/test_geo_ingress_orchestrator.py`
- `tests/test_chunk_flow.py`
- `tests/test_task_status_messages.py`
- `tests/test_two_stage_region_pipeline.py`
- `tests/test_two_stage_result_exports.py`
- `tests/test_lot_plan_batch_architecture.py`

## 6. Current conclusions that should remain stable

- Backend-first orchestration stays.
- Telegram remains the control surface, not the processing engine.
- Region chunking remains backend-owned.
- Whole-chunk execution is backend-owned and deterministic.
- The AI planner is not part of the whole-chunk split anymore.
- Backend owns scoring, annotation, Drive, Sheets, and notifications.
- `lot_plan` is the stable customer-facing selection identifier inside a chunk.
- Parcel remains the result scope, not the fragment.
