# GeoProperty Scout QLD - Project Status Summary

This document is the current human-readable status for the three quorks.
It reflects the live backend state as of the latest deployed revision.

For the detailed breakdown, see [PROJECT_WORK_REPORT.md](PROJECT_WORK_REPORT.md) and [PROJECT_DEVELOPMENT_PLAN.md](PROJECT_DEVELOPMENT_PLAN.md).

## Current truth

- Telegram is connected and replies through the live backend.
- The backend resolves official Queensland regions.
- The backend builds and persists chunk maps for regions.
- The client can manually choose chunk(s) to process.
- After selecting a chunk, the client now gets a mode menu that focuses on execution, not fragments:
  - `whole chunk`
  - `lot_plan / address`
  - `back`
- The whole-chunk path no longer depends on AI fragment splitting.
- Whole-chunk processing now runs as a deterministic parcel batch conveyor:
  - backend orders the chunk parcels by stable `lot_plan` / address / parcel id;
  - backend batches them in groups of 20;
  - Stage 1 runs batch-by-batch;
  - Stage 2 follows the candidate stream from completed batches.
- Batch progress is visible to the client after each completed batch:
  - processed lot/plans;
  - candidates in batch;
  - candidates total;
  - reviewed parcels;
  - current batch / total batches;
  - failed batch when relevant.
- Failed whole-chunk jobs expose recovery actions:
  - `retry batch`
  - `restart chunk`
- `lot_plan` is now the stable customer-facing identifier for chunk-level parcel selection, with direct support for single and multi-target input.
- Direct cadastral review works both from a previously selected chunk and as a direct lookup path without prior region/chunk processing.
- `ai_fragment` still exists as a backend compatibility path for direct review/export, but it is no longer the main action surfaced in the chunk menu.
- Region chunking remains backend-deterministic.
- AI spatial planning remains scoped only to the selected chunk's internal preview/review helpers, not to whole-chunk splitting.
- Stage 1 and Stage 2 run only inside the selected review scope.
- AI vision, scoring, Drive upload, and Google Sheets export are implemented.
- Bounded agents are now separated from the backend runtime:
  - backend = orchestrator only
  - `geo-intake-agent` = separate agent service
  - `geo-spatial-planning-agent` = separate agent service
  - `geo-vision-analysis-agent` = separate agent service
- Customer-facing Google Sheets export is split by review mode:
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

- Live 4-service Cloud Run rollout using the new separate-agent topology.
- Final customer-environment smoke-check on the exact production scenario.
- Final handoff packaging polish on the remaining long-form reference docs.

### Next session order

1. Deploy backend and the three bounded agent services to Cloud Run.
2. Bind final internal audiences and service-account caller policies.
3. Smoke-check one live Telegram chunk flow end to end.
4. Verify Drive and Sheets artifact integrity on the new 4-service runtime.
5. Refresh remaining long-form reference docs if client delivery requires them.
