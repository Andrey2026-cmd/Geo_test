# GeoProperty Scout QLD - Google Sheets Configuration Surface

## Purpose

This document fixes the Google Sheets structure as a customer-editable configuration surface for the GeoProperty Scout QLD system.

Why this is needed:

- the customer must be able to control presentation and AI configuration without touching code;
- the backend must keep strict ownership of contracts, validation, scoring flow, and exports;
- the spreadsheet must serve as a stable operating surface that can be shown in a case study as part of the product design.

The spreadsheet is not the task state machine.

Firestore remains the operational source of truth for:

- job state;
- idempotency;
- retry safety;
- processing progress;
- backend errors.

Google Sheets is the customer-facing configuration and reporting surface.

Current export truth:

- whole-chunk results are written incrementally batch-by-batch;
- review-mode result tabs are separate customer-facing surfaces;
- `Stage1Candidates` and `Stage2Review` remain backend/internal tabs.

## Required tabs

The spreadsheet must contain these tabs:

- `ChunkReview`
- `FragmentReview`
- `ParcelReview`
- `Stage1Candidates`
- `Stage2Review`
- `VisionPromptSystem`
- `VisionFeatureCatalog`
- `VisionRules`
- `ScoringRules`
- `PriorityThresholds`
- `SystemSettings`
- `RunLog`

## Tab contracts

### `ChunkReview`

Primary customer-facing result tab for:

- `review_mode = whole_chunk`

One row equals one processed fragment inside the selected chunk.
Rows are written incrementally as each whole-chunk batch completes.

Headers:

```text
processed_at
job_id
region_name
review_mode
chunk_id
fragment_id
fragment_label
parcel_count
cadastral_addresses
parcel_ids
ai_summary
found_features
candidate_parcel_count
candidate_addresses
high_priority_count
medium_priority_count
max_ai_score
avg_ai_confidence
map_link
source_image_link
annotated_image_link
status
error_message
idempotency_key
```

### `FragmentReview`

Primary customer-facing result tab for:

- `review_mode = ai_fragment`

One row equals one selected AI fragment reviewed directly.

Headers:

```text
processed_at
job_id
region_name
review_mode
chunk_id
fragment_id
fragment_label
parcel_count
cadastral_addresses
parcel_ids
target_area_description
ai_summary
found_features
affected_parcel_ids
affected_addresses
ai_score
ai_confidence
ai_certainty
decision_reason
uncertainty_comment
map_link
source_image_link
detailed_review_image_link
annotated_image_link
status
error_message
idempotency_key
```

### `ParcelReview`

Primary customer-facing result tab for:

- `review_mode = cadastral_parcel`

One row equals one directly reviewed cadastral parcel/address.

Headers:

```text
processed_at
job_id
region_name
review_mode
chunk_id
fragment_id
parcel_id
address_text
coordinates
ai_score
ai_confidence
ai_certainty
final_status
found_features
decision_reason
uncertainty_comment
map_link
source_image_link
detailed_review_image_link
annotated_image_link
status
error_message
idempotency_key
```

### `Stage1Candidates`

Internal/debug Stage 1 shortlist rows for parcels that passed screening.
Rows are appended in batches and updated later when Drive uploads resolve.

Headers:

```text
job_id
region_name
chunk_id
fragment_id
parcel_id
address_text
coordinates
ai_score
ai_confidence
found_features
reason
stage1_candidate_signals
stage1_candidate_reason
screening_confidence
status
screening_image_status
screening_image_link
screening_image_error
stage2_status
created_at
updated_at
idempotency_key
```

Ownership:

- backend writes;
- customer reads;
- only candidate parcels appear here;
- screened-out parcels do not appear here.
- `screening_image_status` is updated from `uploading` to `uploaded` or `failed`.
- `stage2_status` is updated from `pending` to `selected` or `deferred_by_limit`.
- Stage 1 progress is checkpointed in backend job state after each batch.

### `Stage2Review`

Internal/debug Stage 2 detailed review rows for shortlisted parcels.

Headers:

```text
job_id
region_name
parcel_id
address_text
stage1_candidate_signals
stage2_final_signals
ai_certainty
decision_reason
uncertainty_comment
screening_image_link
detailed_review_image_link
annotated_image_link
```

Important rule:

- `ai_certainty` means how confident AI is in the analysis.
- It is not the same thing as neglect severity.
- Required customer-facing meanings:
  - `clear sign`
  - `probable sign`
  - `human review required`

### `VisionPromptSystem`

Backend-loaded vision system instruction.

Columns:

```text
key | value
```

Required row:

```text
system_instruction | <instruction text>
```

### `VisionFeatureCatalog`

Customer-editable feature detection catalog.

Columns:

```text
feature_key
feature_label
category
enabled
stage1_enabled
stage2_enabled
prompt_description
examples
negative_examples
annotation_label
score_weight
min_confidence
```

### `VisionRules`

Customer-editable interpretation guidance.

Columns:

```text
rule_key
enabled
instruction
```

Important:

- the backend keeps the transport contract fixed and owns Stage 1 / Stage 2 routing behavior;
- this tab is for operator guidance and policy notes, not for changing the prompt contract or moving control flow out of code.

Recommended rules to keep active:

- first-pass screening must identify candidate parcels rather than produce deep final review for every parcel;
- stage 1 should prioritize these signals:
  - trees overhanging roofs or outbuildings;
  - green / dark / empty pool;
  - strong overgrowth;
  - rubbish / storage clutter;
  - tarp / temporary structure;
  - poor roof condition;
  - 3+ vehicles;
  - general neglect appearance.
- stage 2 should focus deeper review on parcels that passed stage 1 screening.

### `ScoringRules`

Backend-owned scoring rules editable by the customer through a controlled sheet contract.

Columns:

```text
feature_key
weight
enabled
minimum_confidence
```

### `PriorityThresholds`

Score thresholds.

Columns:

```text
key | value
```

Required rows:

```text
high_priority_threshold | <int>
medium_priority_threshold | <int>
```

### `SystemSettings`

Customer-editable operating settings for presentation and non-domain UI behavior.

Columns:

```text
key | value
```

Current supported keys:

```text
result_export_language | ru
```

Allowed values:

- `ru`
- `en`

Example:

```text
key                     | value
result_export_language  | ru
```

Meaning:

- `ru` -> customer-facing review tabs are exported in Russian where localization is supported;
- `en` -> customer-facing review tabs are exported in English where localization is supported.

Current scope:

- affects `status`;
- affects `reason`;
- affects `found_features`.

## Fallback behavior

If `SystemSettings` is missing, empty, or does not contain `result_export_language`, the backend falls back to:

```text
ru
```

Why this is needed:

- the live pipeline must not fail just because a presentation tab was not created yet;
- configuration errors in customer-facing text must degrade safely;
- processing reliability is more important than optional localization settings.

## Enterprise rule

What changes here:

- customer-facing result export is now split by review mode instead of legacy processing stage.

Why this is needed:

- non-technical operators can change customer-facing language without deploys;
- the product looks controlled and scalable rather than hardcoded;
- the same mechanism can later hold report labels, export toggles, or country-specific formatting options.

Which layer is affected:

- adapters / spreadsheets
- result export

What this protects:

- separation between backend logic and customer operations;
- production supportability;
- demo and case-study readiness.

What errors it prevents:

- redeploys for trivial presentation changes;
- ad hoc edits in code for localization;
- accidental pipeline failure because a non-critical configuration tab is absent.

## Primary result rule

Customer-facing results now live in:

- `ChunkReview`
- `FragmentReview`
- `ParcelReview`

`Stage1Candidates` and `Stage2Review` are internal/debug tabs and are not the primary customer-facing result tabs.

The `RunLog` tab is the human-readable execution log surface:

- batch progress summaries;
- recovery notes;
- operational commentary;
- non-authoritative pipeline snapshots.
