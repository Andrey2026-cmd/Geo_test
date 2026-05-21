# GeoProperty Scout QLD - Project Status Summary

This document is the current human-readable status for the three quorks.
It reflects the live backend state as of the latest deployed revision.

For the detailed breakdown, see [PROJECT_WORK_REPORT.md](PROJECT_WORK_REPORT.md) and [PROJECT_DEVELOPMENT_PLAN.md](PROJECT_DEVELOPMENT_PLAN.md).

## Current truth

- Telegram is connected and replies through the live backend.
- The backend resolves official Queensland regions.
- The backend builds and persists chunk maps for regions.
- The client can manually choose chunk(s) to process.
- The client can then choose whole chunk, AI fragment, or parcel/address review mode.
- `cadastral_parcel` now works in two backend-owned modes:
  - inside an already selected chunk;
  - as a direct cadastral lookup without prior region/chunk processing.
- Region chunking is backend-deterministic; AI spatial planning is only used inside the selected chunk.
- Stage 1 and Stage 2 run only inside the selected review scope.
- `whole_chunk` no longer runs as one monolithic linear pass.
- `whole_chunk` now runs as a batched conveyor pipeline:
  - planner builds Stage 1 fragments;
  - backend executes them batch-by-batch;
  - Stage 1 rows, Drive artifacts, Stage 2 reviews, and `ChunkReview` rows are persisted incrementally after each batch.
- Batch progress is now visible in backend task state:
  - `total_batches`
  - `completed_batches`
  - `current_batch_index`
  - `failed_batch_index`
  - `batch_run_status`
- Failed whole-chunk jobs can now be resumed through backend-owned recovery actions:
  - `retry batch`
  - `restart chunk`
- AI spatial planning, AI vision, scoring, Drive upload, and Google Sheets export are implemented.
- Customer-facing Google Sheets export is now split by review mode:
  - `whole_chunk -> ChunkReview`
  - `ai_fragment -> FragmentReview`
  - `cadastral_parcel -> ParcelReview`

## Quork 1 - project setup, infrastructure, and base region/parcel logic

### Closed

- Legacy assistant memory/dialog/CRM runtime removed from active flow.
- Geo domain models and backend ports added.
- FastAPI backend structure cleaned for Geo-AI.
- Telegram webhook entrypoint works.
- Pub/Sub task flow works.
- Firestore-backed job state and idempotency work.
- Official Queensland region resolution works.
- Cadastral parcel fetching works.
- Parcel-aware fragment planning works.
- Manual chunk map persistence works.
- Selected-chunk AI puzzle planning works.
- Live Cloud Run deployment works.

### Still open

- No core Quork 1 architecture gap remains.
- Quork 1 is considered fully closed.
- Remaining work is operational only: maintenance, deploy hygiene, and future resilience tuning.

## Quork 2 - AI analysis, scoring, confidence, and Sheets export

### Closed

- Vision analysis agent exists.
- Stage 1 candidate screening is implemented.
- Stage 1 candidate queueing and buffered Sheets export are implemented.
- Stage 1 candidate export is now retry-safe by `idempotency_key`.
- Stage 2 detailed review is implemented.
- Stage 2 detailed review export is now retry-safe by `idempotency_key`.
- Backend scoring and confidence logic exist.
- Annotation pipeline exists.
- Google Drive upload exists.
- Google Sheets export exists.
- Customer-facing review-mode sheet tabs are supported.
- `Stage1Candidates` and `Stage2Review` remain internal/debug tabs for the backend pipeline.

### Still open

- Live prompt and catalog tuning based on real-world samples.
- Ongoing quality calibration of detection, scoring, and annotation presentation.
- Optional future improvements to annotation richness and visualization polish.

## Quork 3 - Telegram management, final integration, testing, and handoff

### Closed

- Natural-language Telegram intake works.
- `geo_intake_agent` translates human text into backend intent.
- Manual chunk selection through Telegram works.
- Status and result responses work.
- Chunk map generation and reuse work.
- Live service deployment works.
- Telegram can start work, show chunk maps, and run selected chunks.
- Telegram can route the three chunk review modes after chunk selection.
- Telegram can now start direct parcel/address review even when the region has not been processed before.
- Telegram whole-chunk flow now exposes failed-batch recovery controls:
  - `Повторить батч`
  - `Перезапустить chunk`

### Still open

- Final demo smoke-check on the exact customer scenario.
- Minor UX copy polishing if needed after live demo.
- Final handoff packaging and documentation cleanup.

### Next session order

1. Run targeted backend tests on the deployed revision.
2. Smoke-check one live chunk flow.
3. Verify chunk map generation and selected-chunk execution.
4. Inspect vision analysis behavior after the caching and backoff changes.
5. Check Drive and Sheets for duplicate or missing artifacts.
