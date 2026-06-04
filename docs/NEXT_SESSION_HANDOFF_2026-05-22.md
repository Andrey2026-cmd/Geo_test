# GeoProperty Scout QLD - Next Session Handoff (2026-05-22)

This handoff records the current live truth after today's bug-fix pass on the whole-chunk conveyor, Drive artifact handling, and Sheets backfill behavior.
For the canonical status, also see [PROJECT_STATUS_SUMMARY.md](PROJECT_STATUS_SUMMARY.md) and [PROJECT_WORK_REPORT.md](PROJECT_WORK_REPORT.md).

## 1. Current product state

The live backend contour remains:

```text
Telegram
-> webhook
-> geo_intake_agent
-> official region resolver
-> persistent backend chunk map
-> explicit chunk selection
-> selected chunk lot-plan preview
-> execution mode selection
-> whole chunk batch conveyor OR direct lot_plan/address review
-> Google Drive upload
-> Google Sheets export
-> Telegram progress / result reply
```

The core architecture did not change today:

- backend owns region chunking;
- backend owns lot_plan batching;
- whole-chunk execution does not use AI fragment splitting;
- Stage 1 and Stage 2 remain parcel-oriented.

## 2. What was verified from live evidence today

Live evidence reviewed today included:

- Cloud Run / backend logs;
- Telegram conversation for whole-chunk run;
- CSV exports from Google Sheets;
- Stage 2 rows for job `geo-a68dfb445a04`.

What is now confirmed from that evidence:

- selected chunk preview is sent before mode selection;
- whole-chunk conveyor processed chunk `15` for `Carrara`;
- the run processed `152` lot/plans in `8` batches;
- Telegram progress messages were sent after each completed batch;
- Stage 1 found `5` candidates;
- Stage 2 reviewed `5` parcels;
- Stage 2 rows for `geo-a68dfb445a04` exist and match the candidate count.

## 3. Bugs identified from the live run

The following real bugs were confirmed:

1. Google Drive folder reuse was broken in shared-drive searches, so the backend could create duplicate folders with the same names.
2. Final Telegram summary could show `Stage 1 processed lot/plans: 0` even after the batch progress already showed `152/152`.
3. `Stage1Candidates` rows could remain with:
   - `screening_image_status = uploading`
   - empty `screening_image_link`
4. `Stage2Review` rows could be exported before the relevant Stage 1 screening image link was available, so `screening_image_link` could be empty there too.
5. Customer-facing export language was mixed between Russian and English in the same row set.

## 4. What was fixed today

### Drive behavior

- Shared-drive file/folder lookup in the Google Drive adapter now searches with all-drives parameters, so existing folders can be found and reused instead of duplicated.
- The intended Drive artifact taxonomy remains:
  - `01_Region_Chunks`
  - `02_Selected_Chunks_Lot_Plans`
  - `03_Stage1_Candidates`
  - `04_Stage2_Processed`

### Whole-chunk state and summary

- Final whole-chunk job state now preserves:
  - `stage1_total_parcel_count`
  - `stage1_processed_parcel_count`
  - `stage1_current_batch_parcel_count`
  - `stage1_last_batch_parcel_count`
  - `stage1_last_batch_candidate_count`
- This fixes the final Telegram summary bug where the processed Stage 1 lot-plan count could incorrectly drop to zero.

### Stage 1 / Stage 2 export ordering

- Stage 1 upload backfill is now synchronized into Sheets and in-memory pipeline state before Stage 2 review rows are exported for the same batch.
- This means:
  - `Stage1Candidates` rows should no longer stay stuck in `uploading` after successful upload;
  - `Stage2Review.screening_image_link` should now be populated when the Stage 1 image exists.

### Export localization

- The review/export builders already had the language switch work started earlier in the session.
- Today's handoff keeps that change in scope, but the next live run still needs to confirm the real exported rows are now consistently localized.

## 5. Files most relevant to today's fixes

- `src/adapters/storage/google_drive/drive_storage_adapter.py`
- `src/services/geo_processing/chunk_flow.py`
- `src/services/geo_processing/two_stage_region_pipeline.py`
- `src/services/geo_processing/stage1_candidate_pipeline.py`
- `src/adapters/spreadsheets/google_sheets/result_exporter.py`
- `src/use_cases/task_status/status_messages.py`
- `tests/test_google_drive_object_storage.py`
- `tests/test_chunk_flow.py`
- `tests/test_two_stage_region_pipeline.py`
- `tests/test_geo_ingress_orchestrator.py`
- `tests/test_task_status_messages.py`

## 6. Verification run today

Commands run:

- `python -m compileall src tests`
- `python -m pytest tests/test_chunk_flow.py tests/test_geo_ingress_orchestrator.py tests/test_task_status_messages.py tests/test_two_stage_region_pipeline.py tests/test_two_stage_result_exports.py tests/test_lot_plan_batch_architecture.py -q`

Results:

- compileall passed
- targeted pytest passed: `50 passed in 1.98s`

## 7. What still must be checked on the next live run

Start with one real Telegram run and verify these points in order:

1. Select a region and confirm the chunk map is reused or created once.
2. Select one chunk and confirm the selected chunk lot-plan preview is uploaded into the correct Drive folder.
3. Run `whole chunk`.
4. Confirm Telegram batch progress messages still appear after every batch.
5. Confirm the final Telegram summary shows the correct processed Stage 1 lot-plan count, not zero.
6. Open Google Drive and confirm the backend reuses one region folder instead of creating another duplicate `Carrara`.
7. Confirm `Stage1Candidates` rows end with `screening_image_status = uploaded` and a non-empty `screening_image_link`.
8. Confirm `Stage2Review.screening_image_link` is populated.
9. Confirm the customer-facing export language is consistent for the configured language.

## 8. Known remaining risks

- Old duplicate folders already created in Drive still exist and were not automatically cleaned up.
- The next live run must verify the new Drive-folder reuse fix against the real shared drive.
- `detailed_review_image_link` and `annotated_image_link` may still point to the same Stage 2 processed artifact by current contract; this is not treated as a pipeline failure, but it may need explicit product confirmation later.
