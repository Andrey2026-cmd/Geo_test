# GeoProperty Scout QLD - Next Session Handoff (2026-05-20)

This handoff records the live state after the current documentation and flow synchronization.
For the canonical current summary, also see [PROJECT_STATUS_SUMMARY.md](PROJECT_STATUS_SUMMARY.md).

Superseded by [NEXT_SESSION_HANDOFF_2026-05-21.md](NEXT_SESSION_HANDOFF_2026-05-21.md).

## 1. Current product state

The backend now runs the final chunk-driven Geo-AI contour:

```text
Telegram
-> webhook
-> geo_intake_agent
-> official region resolver
-> persistent backend chunk map
-> explicit chunk selection
-> review mode selection
-> whole chunk screening OR AI fragment review OR cadastral parcel review
-> annotation
-> Google Drive upload
-> Google Sheets export
-> Telegram status/result reply
```

This is a live backend-owned Geo-AI pipeline with real GCP infrastructure, real Telegram, real ArcGIS/imagery calls, real Drive storage, and real Sheets export.

## 2. What is currently true

- Region chunking is backend-deterministic.
- `geo_spatial_planning_agent` is only used for chunk puzzle planning inside the selected chunk.
- The client can choose one of three review modes after selecting a chunk:
  - `whole_chunk`
  - `ai_fragment`
  - `cadastral_parcel`
- `whole_chunk` runs Stage 1 screening first, then Stage 2 only for the candidates.
- `whole_chunk` is now executed as a batched conveyor pipeline, not one monolithic pass.
- After each whole-chunk batch the backend now incrementally persists:
  - Stage 1 candidate rows;
  - Drive screening artifacts;
  - Stage 2 review rows for that batch's selected candidates;
  - `ChunkReview` fragment rows for that batch.
- `ai_fragment` skips Stage 1 and goes directly to Stage 2 on the selected AI fragment.
- `cadastral_parcel` skips Stage 1 and goes directly to Stage 2 on the selected parcel/address.
- Stage 1 candidate rows are buffered and exported to Google Sheets with idempotency and bounded Drive upload behavior.
- Whole-chunk batch progress is now persisted in task state:
  - `total_batches`
  - `completed_batches`
  - `current_batch_index`
  - `failed_batch_index`
  - `batch_run_status`
- Failed whole-chunk jobs now support backend-owned recovery actions:
  - `retry batch`
  - `restart chunk`
- Customer-facing Google Sheets export now routes by review mode:
  - `whole_chunk -> ChunkReview`
  - `ai_fragment -> FragmentReview`
  - `cadastral_parcel -> ParcelReview`
- `Stage1Candidates` and `Stage2Review` remain internal/debug tabs.

## 3. What was just synchronized

- README and canonical project docs were updated to match the live tri-mode chunk flow.
- Outdated legacy docs were retired and should no longer be used as project truth.
- The source reference now matches the current source tree and runtime contours.
- The test reference now matches the active tests and current flow boundaries.

## 4. What remains for the next session

Start with one live end-to-end smoke check:

1. confirm a region is resolved correctly
2. confirm the chunk map is built and stored
3. choose one chunk
4. choose a review mode
5. verify the correct branch runs
6. confirm Drive and Sheets artifacts appear under the current naming and row contract
7. confirm repeated delivery updates existing review-mode rows instead of creating duplicates
8. confirm failed whole-chunk status exposes recovery controls
9. confirm `retry batch` resumes from the failed batch without duplicating Stage1/Stage2/ChunkReview rows
10. confirm `restart chunk` reruns from batch 1 successfully

## 5. Key files most relevant for the next session

- `src/services/geo_processing/ingress_orchestrator.py`
- `src/services/geo_processing/chunk_mode_flow.py`
- `src/services/geo_processing/chunk_flow.py`
- `src/services/geo_processing/direct_review_pipeline.py`
- `src/services/geo_processing/stage1_candidate_pipeline.py`
- `src/services/geo_processing/selected_chunk_preview.py`
- `src/services/geo_processing/spatial_planning.py`
- `src/services/geo_processing/two_stage_region_pipeline.py`
- `src/runtime_agents/geo_spatial_planning_agent/llm_geo_spatial_planning_agent.py`
- `src/llm/tasks/geo_spatial_planning_task.py`
- `src/runtime_agents/geo_vision_analysis_agent/llm_geo_vision_analysis_agent.py`
- `src/llm/tasks/geo_vision_analysis_task.py`
- `src/adapters/spreadsheets/google_sheets/result_exporter.py`
- `src/use_cases/result_export/review_mode_row_builder.py`
- `src/use_cases/task_status/status_messages.py`
- `tests/test_geo_ingress_orchestrator.py`
- `tests/test_geo_command_parser.py`
- `tests/test_chunk_flow.py`
- `tests/test_google_sheets_result_exporter.py`
- `tests/test_review_result_row_builder.py`
- `tests/test_two_stage_region_pipeline.py`
- `tests/test_two_stage_result_exports.py`

## 6. Current conclusions that should remain stable

- Backend-first orchestration stays.
- `geo_intake_agent`, `geo_spatial_planning_agent`, and `geo_vision_analysis_agent` remain the bounded agent contour.
- Telegram remains the control surface, not the processing engine.
- Vision prompt/config remains bounded and backend-owned.
- Region chunking remains backend-owned.
- AI planning remains scoped to the selected chunk.
- Backend owns scoring, annotation, Drive, Sheets, and notifications.
- Parcel is the result unit, not the fragment.
