# GeoProperty Scout QLD Tests Reference

## Purpose

This document is the canonical source-of-truth reference for the active `tests/` tree.

It reflects the repository after the separate-agent-runtimes migration and removal of the embedded bounded-agent LLM contour.

## What the tests protect

The active test contour protects four things:

1. backend orchestration behavior
2. external adapter behavior
3. bounded agent runtime contracts
4. architecture guardrails

## Active test groups

### Bounded agent runtime tests

- `test_adk_agent_package_standard.py`
- `test_adk_agent_env_overrides.py`
- `test_adk_agent_service_routes.py`
- `test_adk_shared_execution.py`
- `test_agent_callback_routes.py`
- `test_agent_runtime_contracts.py`
- `test_http_geo_intake_agent_adapter.py`
- `test_http_geo_spatial_planning_agent_adapter.py`
- `test_http_geo_vision_analysis_agent_adapter.py`
- `test_settings_external_agents.py`

These tests protect:
- standalone agent HTTP services
- direct ADK execution helper behavior
- internal callback payloads
- external backend-to-agent transport mapping
- separate-agent env wiring

### Backend orchestration and domain tests

- `test_core_runtime_smoke.py`
- `test_geo_ingress_orchestrator.py`
- `test_chunk_flow.py`
- `test_chunk_puzzle_planning.py`
- `test_fragment_planner.py`
- `test_region_chunk_planner.py`
- `test_region_chunk_planning.py`
- `test_stage2_review.py`
- `test_two_stage_region_pipeline.py`
- `test_two_stage_result_exports.py`
- `test_geo_domain_contracts.py`
- `test_scoring_engine.py`
- `test_selected_chunk_preview.py`

These tests protect:
- parcel-aware orchestration
- chunk and fragment planning
- stage 1 / stage 2 flow
- scoring and preview rendering
- domain contract stability

### Integration adapter tests

- Firestore task state and event-state-machine tests
- Telegram adapter tests
- QLD ArcGIS region and parcel provider tests
- Queensland imagery provider tests
- Google Sheets config/export tests
- Google Drive object storage tests
- Pub/Sub auth/idempotency/service tests
- rate limiter tests
- structured logging and redaction tests

These tests protect replaceable infrastructure and fail-fast wiring.

### Architecture guardrails

`tests/architecture/` protects:

- module size guardrails
- separation of entrypoint policy/contract/runtime-factory concerns
- Firestore state machine decomposition
- Google Sheets provider decomposition
- log redaction and structured logging boundaries
- geo runtime cleanup rules
- prevention of reintroducing forbidden legacy runtime contours

## Important truth after migration

The following legacy test contours are intentionally removed:

- embedded `src/llm/*` bounded-agent tests
- embedded `src/runtime_agents/*` tests
- guardrails tied only to the removed embedded LLM contour

If those tests reappear without a deliberate architecture change, that indicates drift back toward the removed legacy runtime.

## Minimal execution commands

Use these commands as the standard verification baseline:

```bash
pytest -q
pytest tests/architecture -q
```

At the time of the current reference, the active suite passes without relying on any embedded bounded-agent LLM package.
