"""Backend-owned ingress orchestration boundary for Geo-AI messages."""
from __future__ import annotations

import logging
import uuid

from src.domain.channel_identity import build_channel_identity
from src.domain.contracts.geo_ports import (
    ChunkMapRendererPort,
    ClockPort,
    GeoIntakeAgentPort,
    GeoSpatialPlanningAgentPort,
    ImageAnnotationPort,
    ImageryProviderPort,
    MessagingChannelPort,
    ObjectStoragePort,
    ParcelProviderPort,
    RegionChunkMapRepositoryPort,
    RegionResolverPort,
    ResultExportSettingsProviderPort,
    ResultExporterPort,
    ScoringSettingsProviderPort,
    TaskStateRepositoryPort,
    VisionAnalyzerPort,
)
from src.domain.pipeline_status import PipelineResult
from src.domain.jobs import ProcessingJob, TaskError
from src.services.geo_processing.confirmation_flow import handle_confirmation_reply
from src.services.geo_processing.chunk_mode_flow import (
    handle_chunk_mode_flow,
    is_failed_chunk_retry_text,
    is_whole_chunk_restart_text,
    restart_whole_chunk_processing,
    retry_failed_chunk_batch,
)
from src.services.geo_processing.direct_parcel_flow import handle_direct_parcel_flow
from src.services.geo_processing.direct_parcel_flow_support import (
    is_direct_parcel_entry_text,
    start_direct_parcel_review_job,
)
from src.services.geo_processing.messaging import send_message_safely
from src.services.geo_processing.new_task_flow import handle_new_task_request
from src.use_cases.task_status import (
    build_back_to_main_menu_message,
    build_chunk_map_status_message,
    build_help_message,
    build_main_menu_keyboard,
    build_main_menu_message,
    build_menu_input_prompt,
    build_result_message,
    build_start_message,
    build_status_message,
    normalize_main_menu_action,
)

logger = logging.getLogger(__name__)


class GeoIngressOrchestrator:
    """Handle normalized channel events without legacy assistant side effects."""

    def __init__(
        self,
        *,
        settings,
        messaging_channel: MessagingChannelPort,
        task_repository: TaskStateRepositoryPort,
        geo_intake_agent: GeoIntakeAgentPort,
        region_resolver: RegionResolverPort,
        parcel_provider: ParcelProviderPort,
        region_chunk_map_repository: RegionChunkMapRepositoryPort,
        imagery_provider: ImageryProviderPort,
        image_annotator: ImageAnnotationPort,
        chunk_map_renderer: ChunkMapRendererPort,
        object_storage: ObjectStoragePort,
        vision_analyzer: VisionAnalyzerPort,
        scoring_settings_provider: ScoringSettingsProviderPort,
        result_export_settings_provider: ResultExportSettingsProviderPort,
        result_exporter: ResultExporterPort,
        spatial_planning_agent: GeoSpatialPlanningAgentPort,
        clock: ClockPort,
    ) -> None:
        self.settings = settings
        self.messaging_channel = messaging_channel
        self.task_repository = task_repository
        self.geo_intake_agent = geo_intake_agent
        self.region_resolver = region_resolver
        self.parcel_provider = parcel_provider
        self.region_chunk_map_repository = region_chunk_map_repository
        self.imagery_provider = imagery_provider
        self.image_annotator = image_annotator
        self.chunk_map_renderer = chunk_map_renderer
        self.object_storage = object_storage
        self.vision_analyzer = vision_analyzer
        self.scoring_settings_provider = scoring_settings_provider
        self.result_export_settings_provider = result_export_settings_provider
        self.result_exporter = result_exporter
        self.spatial_planning_agent = spatial_planning_agent
        self.clock = clock

    def _language(self) -> str:
        return str(getattr(self.settings, "result_export_language", "ru") or "ru").strip().lower()

    async def handle_normalized_message(self, normalized: dict) -> PipelineResult:
        """Accept a normalized Telegram event and route it into the Geo-AI flow."""
        channel = str(normalized.get("channel") or "").strip().lower()
        text = str(normalized.get("text") or "").strip()
        event_identity = str(normalized.get("event_identity") or "").strip()

        logger.info(
            "geo_ingress_received",
            extra={
                "channel": channel,
                "event_identity": event_identity,
                "has_text": bool(text),
                "task": "geo_intake",
                "status": "accepted",
            },
        )

        if channel != "telegram":
            logger.warning(
                "geo_ingress_unsupported_channel",
                extra={"channel": channel, "task": "geo_intake", "status": "ignored"},
            )
            return PipelineResult(status="degraded", reply_text="Unsupported channel")

        if not text:
            return PipelineResult(status="degraded", reply_text="Only text input is supported")

        identity = build_channel_identity(normalized)
        latest_job = await self.task_repository.find_latest_job_for_chat(identity.conversation_identity)

        menu_action = normalize_main_menu_action(text)
        if menu_action == "back":
            return await self._return_to_main_menu(latest_job, identity.conversation_identity)

        if (
            latest_job is not None
            and latest_job.status == "queued"
            and latest_job.selection_mode == "whole_chunk"
            and not text.startswith("/")
            and "status" not in text.lower()
            and "result" not in text.lower()
            and "help" not in text.lower()
        ):
            logger.info(
                "WHOLE_CHUNK_DUPLICATE_RUN_SKIPPED",
                extra={
                    "job_id": latest_job.job_id,
                    "chat_id": latest_job.chat_id,
                    "status": latest_job.status,
                    "batch_run_status": latest_job.batch_run_status,
                },
            )
            sent, _job = await send_message_safely(
                messaging_channel=self.messaging_channel,
                task_repository=self.task_repository,
                clock=self.clock,
                chat_id=identity.conversation_identity,
                text=build_status_message(latest_job, language=self._language()),
                context="whole_chunk_duplicate_run_skipped",
                job=latest_job,
            )
            return PipelineResult(
                status="success" if sent else "degraded",
                reply_text="Whole-chunk processing is already running",
            )

        if (
            latest_job is not None
            and latest_job.status in {"awaiting_region_input", "awaiting_chunk_input", "awaiting_fragment_input"}
            and not text.startswith("/")
        ):
            intake = await self._interpret_text_or_reply(
                raw_text=text,
                chat_id=identity.conversation_identity,
                latest_job=latest_job,
                context="awaiting_menu_input",
            )
            if isinstance(intake, PipelineResult):
                return intake
            return await handle_new_task_request(
                raw_text=text,
                intake=intake,
                chat_id=identity.conversation_identity,
                region_resolver=self.region_resolver,
                parcel_provider=self.parcel_provider,
                region_chunk_map_repository=self.region_chunk_map_repository,
                imagery_provider=self.imagery_provider,
                image_annotator=self.image_annotator,
                chunk_map_renderer=self.chunk_map_renderer,
                object_storage=self.object_storage,
                vision_analyzer=self.vision_analyzer,
                scoring_settings_provider=self.scoring_settings_provider,
                result_export_settings_provider=self.result_export_settings_provider,
                result_exporter=self.result_exporter,
                geo_intake_agent=self.geo_intake_agent,
                spatial_planning_agent=self.spatial_planning_agent,
                task_repository=self.task_repository,
                messaging_channel=self.messaging_channel,
                clock=self.clock,
                language=self._language(),
            )

        if (
            latest_job is not None
            and latest_job.status in {"awaiting_chunk_selection", "awaiting_selection_mode"}
            and not text.startswith("/")
            and "status" not in text.lower()
            and "result" not in text.lower()
            and "help" not in text.lower()
            and "start" not in text.lower()
            ):
            return await handle_chunk_mode_flow(
                job=latest_job,
                raw_text=text,
                geo_intake_agent=self.geo_intake_agent,
                region_resolver=self.region_resolver,
                parcel_provider=self.parcel_provider,
                region_chunk_map_repository=self.region_chunk_map_repository,
                imagery_provider=self.imagery_provider,
                image_annotator=self.image_annotator,
                object_storage=self.object_storage,
                vision_analyzer=self.vision_analyzer,
                scoring_settings_provider=self.scoring_settings_provider,
                result_export_settings_provider=self.result_export_settings_provider,
                result_exporter=self.result_exporter,
                task_repository=self.task_repository,
                messaging_channel=self.messaging_channel,
                clock=self.clock,
                language=self._language(),
            )

        if menu_action in {"region", "chunk", "cadastral"}:
            if menu_action == "cadastral":
                return await start_direct_parcel_review_job(
                    raw_text=text,
                    chat_id=identity.conversation_identity,
                    task_repository=self.task_repository,
                    messaging_channel=self.messaging_channel,
                    clock=self.clock,
                    prompt_user=True,
                    language=self._language(),
                )
            return await self._start_menu_input_flow(
                chat_id=identity.conversation_identity,
                raw_text=text,
                menu_action=menu_action,
            )

        if latest_job is not None and latest_job.status == "awaiting_confirmation" and not text.startswith("/"):
            return await handle_confirmation_reply(
                job=latest_job,
                raw_text=text,
                messaging_channel=self.messaging_channel,
                task_repository=self.task_repository,
                region_resolver=self.region_resolver,
                parcel_provider=self.parcel_provider,
                region_chunk_map_repository=self.region_chunk_map_repository,
                imagery_provider=self.imagery_provider,
                image_annotator=self.image_annotator,
                chunk_map_renderer=self.chunk_map_renderer,
                object_storage=self.object_storage,
                vision_analyzer=self.vision_analyzer,
                scoring_settings_provider=self.scoring_settings_provider,
                result_export_settings_provider=self.result_export_settings_provider,
                result_exporter=self.result_exporter,
                geo_intake_agent=self.geo_intake_agent,
                spatial_planning_agent=self.spatial_planning_agent,
                clock=self.clock,
                language=self._language(),
            )

        if (
            latest_job is not None
            and latest_job.status == "failed"
            and latest_job.selection_mode == "whole_chunk"
            and latest_job.failed_batch_index is not None
            and is_failed_chunk_retry_text(text)
        ):
            return await retry_failed_chunk_batch(
                job=latest_job,
                region_resolver=self.region_resolver,
                parcel_provider=self.parcel_provider,
                region_chunk_map_repository=self.region_chunk_map_repository,
                imagery_provider=self.imagery_provider,
                image_annotator=self.image_annotator,
                object_storage=self.object_storage,
                vision_analyzer=self.vision_analyzer,
                scoring_settings_provider=self.scoring_settings_provider,
                result_export_settings_provider=self.result_export_settings_provider,
                result_exporter=self.result_exporter,
                task_repository=self.task_repository,
                messaging_channel=self.messaging_channel,
                clock=self.clock,
                language=self._language(),
            )

        if (
            latest_job is not None
            and latest_job.selection_mode == "whole_chunk"
            and is_whole_chunk_restart_text(text)
        ):
            return await restart_whole_chunk_processing(
                job=latest_job,
                region_resolver=self.region_resolver,
                parcel_provider=self.parcel_provider,
                region_chunk_map_repository=self.region_chunk_map_repository,
                imagery_provider=self.imagery_provider,
                image_annotator=self.image_annotator,
                object_storage=self.object_storage,
                vision_analyzer=self.vision_analyzer,
                scoring_settings_provider=self.scoring_settings_provider,
                result_export_settings_provider=self.result_export_settings_provider,
                result_exporter=self.result_exporter,
                task_repository=self.task_repository,
                messaging_channel=self.messaging_channel,
                clock=self.clock,
                language=self._language(),
            )

        if (
            latest_job is not None
            and latest_job.status in {"awaiting_direct_parcel_query", "awaiting_direct_parcel_confirmation"}
            and not text.startswith("/")
        ):
            if latest_job.status == "awaiting_direct_parcel_query" and _looks_like_chunk_scoped_query(text):
                intake = await self._interpret_text_or_reply(
                    raw_text=text,
                    chat_id=identity.conversation_identity,
                    latest_job=latest_job,
                    context="direct_parcel_chunk_scoped_query",
                )
                if isinstance(intake, PipelineResult):
                    return intake
                return await handle_new_task_request(
                    raw_text=text,
                    intake=intake,
                    chat_id=identity.conversation_identity,
                    region_resolver=self.region_resolver,
                    parcel_provider=self.parcel_provider,
                    region_chunk_map_repository=self.region_chunk_map_repository,
                    imagery_provider=self.imagery_provider,
                    image_annotator=self.image_annotator,
                    chunk_map_renderer=self.chunk_map_renderer,
                    object_storage=self.object_storage,
                    vision_analyzer=self.vision_analyzer,
                    scoring_settings_provider=self.scoring_settings_provider,
                    result_export_settings_provider=self.result_export_settings_provider,
                    result_exporter=self.result_exporter,
                    geo_intake_agent=self.geo_intake_agent,
                    spatial_planning_agent=self.spatial_planning_agent,
                    task_repository=self.task_repository,
                    messaging_channel=self.messaging_channel,
                    clock=self.clock,
                    language=self._language(),
                )
            return await handle_direct_parcel_flow(
                job=latest_job,
                raw_text=text,
                parcel_provider=self.parcel_provider,
                region_resolver=self.region_resolver,
                imagery_provider=self.imagery_provider,
                image_annotator=self.image_annotator,
                object_storage=self.object_storage,
                vision_analyzer=self.vision_analyzer,
                scoring_settings_provider=self.scoring_settings_provider,
                result_export_settings_provider=self.result_export_settings_provider,
                result_exporter=self.result_exporter,
                task_repository=self.task_repository,
                messaging_channel=self.messaging_channel,
                clock=self.clock,
                language=self._language(),
            )

        if (
            is_direct_parcel_entry_text(text)
            and (latest_job is None or latest_job.status in {"completed", "failed", "partial", "cancelled"})
        ):
            direct_query = text.strip()
            mode_only_inputs = {"кадастровый адрес", "cadastral address", "проверить lot/plan", "check lot/plan"}
            prompt_result = await start_direct_parcel_review_job(
                raw_text=text,
                chat_id=identity.conversation_identity,
                task_repository=self.task_repository,
                messaging_channel=self.messaging_channel,
                clock=self.clock,
                prompt_user=direct_query.lower() in mode_only_inputs,
                language=self._language(),
            )
            if direct_query.lower() in mode_only_inputs:
                return prompt_result
            created_job = await self.task_repository.find_latest_job_for_chat(identity.conversation_identity)
            if created_job is None:
                return PipelineResult(status="degraded", reply_text="Direct parcel job was not created")
            return await handle_direct_parcel_flow(
                job=created_job,
                raw_text=text,
                parcel_provider=self.parcel_provider,
                region_resolver=self.region_resolver,
                imagery_provider=self.imagery_provider,
                image_annotator=self.image_annotator,
                object_storage=self.object_storage,
                vision_analyzer=self.vision_analyzer,
                scoring_settings_provider=self.scoring_settings_provider,
                result_export_settings_provider=self.result_export_settings_provider,
                result_exporter=self.result_exporter,
                task_repository=self.task_repository,
                messaging_channel=self.messaging_channel,
                clock=self.clock,
                language=self._language(),
            )

        intake = await self._interpret_text_or_reply(
            raw_text=text,
            chat_id=identity.conversation_identity,
            latest_job=latest_job,
            context="default_text_interpretation",
        )
        if isinstance(intake, PipelineResult):
            return intake
        intent = intake.intent.strip().lower()

        if intent in {"start", "show_start", "help", "show_help"}:
            builder = build_start_message if intent in {"start", "show_start"} else build_help_message
            text_out = (
                f"{builder(language=self._language())}\n\n{build_main_menu_message(language=self._language())}"
                if intent in {"start", "show_start"}
                else builder(language=self._language())
            )
            sent, _job = await send_message_safely(
                messaging_channel=self.messaging_channel,
                task_repository=self.task_repository,
                clock=self.clock,
                chat_id=identity.conversation_identity,
                text=text_out,
                reply_markup=build_main_menu_keyboard(language=self._language()),
                context="help_or_start_message",
            )
            return PipelineResult(
                status="success" if sent else "degraded",
                reply_text="Help/start message sent" if sent else "Help/start delivery failed",
            )

        if intent in {"show_status", "status"}:
            if intake.region_candidates:
                resolved_regions = await self.region_resolver.resolve(
                    intake.region_candidates[0].official_name or intake.region_candidates[0].display_name
                )
                if len(resolved_regions) == 1:
                    chunk_map = await self.region_chunk_map_repository.get_chunk_map(resolved_regions[0].region_id)
                    if chunk_map is not None:
                        sent, _job = await send_message_safely(
                            messaging_channel=self.messaging_channel,
                            task_repository=self.task_repository,
                            clock=self.clock,
                            chat_id=identity.conversation_identity,
                            text=build_chunk_map_status_message(
                                resolved_regions[0].official_name,
                                chunk_map,
                                language=self._language(),
                            ),
                            context="chunk_status_message",
                        )
                        return PipelineResult(
                            status="success" if sent else "degraded",
                            reply_text="Chunk status message sent" if sent else "Chunk status delivery failed",
                        )
            sent, _job = await send_message_safely(
                messaging_channel=self.messaging_channel,
                task_repository=self.task_repository,
                clock=self.clock,
                chat_id=identity.conversation_identity,
                text=build_status_message(latest_job, language=self._language()),
                context="status_message",
            )
            return PipelineResult(
                status="success" if sent else "degraded",
                reply_text="Status message sent" if sent else "Status message delivery failed",
            )

        if intent in {"show_result", "result"}:
            sent, _job = await send_message_safely(
                messaging_channel=self.messaging_channel,
                task_repository=self.task_repository,
                clock=self.clock,
                chat_id=identity.conversation_identity,
                text=build_result_message(latest_job, language=self._language()),
                context="result_message",
            )
            return PipelineResult(
                status="success" if sent else "degraded",
                reply_text="Result message sent" if sent else "Result message delivery failed",
            )

        if intent in {"out_of_scope", "unsupported"} and intake.needs_clarification:
            sent, _job = await send_message_safely(
                messaging_channel=self.messaging_channel,
                task_repository=self.task_repository,
                clock=self.clock,
                chat_id=identity.conversation_identity,
                text=intake.confirmation_text,
                context="clarification_message",
            )
            return PipelineResult(
                status="degraded",
                reply_text="Clarification message sent" if sent else "Clarification delivery failed",
            )

        if intent not in {"show_chunk_map", "run_chunks", "new_task"} and intake.needs_clarification:
            sent, _job = await send_message_safely(
                messaging_channel=self.messaging_channel,
                task_repository=self.task_repository,
                clock=self.clock,
                chat_id=identity.conversation_identity,
                text=intake.confirmation_text,
                context="clarification_message",
            )
            return PipelineResult(
                status="degraded",
                reply_text="Clarification message sent" if sent else "Clarification delivery failed",
            )

        return await handle_new_task_request(
            raw_text=text,
            intake=intake,
            chat_id=identity.conversation_identity,
            region_resolver=self.region_resolver,
            parcel_provider=self.parcel_provider,
            region_chunk_map_repository=self.region_chunk_map_repository,
            imagery_provider=self.imagery_provider,
            image_annotator=self.image_annotator,
            chunk_map_renderer=self.chunk_map_renderer,
            object_storage=self.object_storage,
            vision_analyzer=self.vision_analyzer,
            scoring_settings_provider=self.scoring_settings_provider,
            result_export_settings_provider=self.result_export_settings_provider,
            result_exporter=self.result_exporter,
            geo_intake_agent=self.geo_intake_agent,
            spatial_planning_agent=self.spatial_planning_agent,
            task_repository=self.task_repository,
            messaging_channel=self.messaging_channel,
            clock=self.clock,
            language=self._language(),
        )



    async def _start_menu_input_flow(
        self,
        *,
        chat_id: str,
        raw_text: str,
        menu_action: str,
    ) -> PipelineResult:
        """Create a lightweight state record after a persistent main-menu button click."""
        now_iso = self.clock.now_iso()
        status_by_action = {
            "region": "awaiting_region_input",
            "chunk": "awaiting_chunk_input",
        }
        job = ProcessingJob(
            job_id=f"geo-{uuid.uuid4().hex[:12]}",
            chat_id=chat_id,
            status=status_by_action[menu_action],
            raw_user_input=raw_text,
            requested_regions=[menu_action],
            selected_chunk_ids=[],
            created_at=now_iso,
            updated_at=now_iso,
        )
        await self.task_repository.save_job(job)
        sent, _job = await send_message_safely(
            messaging_channel=self.messaging_channel,
            task_repository=self.task_repository,
            clock=self.clock,
            chat_id=chat_id,
            text=build_menu_input_prompt(menu_action=menu_action, language=self._language()),
            reply_markup=build_main_menu_keyboard(language=self._language()),
            context="main_menu_input_prompt",
            job=job,
        )
        return PipelineResult(
            status="success" if sent else "degraded",
            reply_text="Main menu input requested" if sent else "Main menu input prompt failed",
        )

    async def _return_to_main_menu(self, latest_job: ProcessingJob | None, chat_id: str) -> PipelineResult:
        """Cancel incomplete input and show the persistent main menu again."""
        if latest_job is not None and latest_job.status not in {"completed", "failed", "partial", "cancelled"}:
            await self.task_repository.save_job(
                latest_job.model_copy(update={"status": "cancelled", "updated_at": self.clock.now_iso()})
            )
        sent, _job = await send_message_safely(
            messaging_channel=self.messaging_channel,
            task_repository=self.task_repository,
            clock=self.clock,
            chat_id=chat_id,
            text=f"{build_back_to_main_menu_message(latest_job, language=self._language())}\n{build_main_menu_message(language=self._language())}",
            reply_markup=build_main_menu_keyboard(language=self._language()),
            context="main_menu_return",
            job=latest_job,
        )
        return PipelineResult(
            status="success" if sent else "degraded",
            reply_text="Returned to main menu" if sent else "Main menu delivery failed",
        )

    async def _interpret_text_or_reply(
        self,
        *,
        raw_text: str,
        chat_id: str,
        latest_job: ProcessingJob | None,
        context: str,
    ) -> GeoIntakeInterpretation | PipelineResult:
        """Run geo intake safely and degrade to a user-visible retry prompt on provider/runtime failures."""
        try:
            return await self.geo_intake_agent.interpret(raw_text)
        except Exception as exc:  # noqa: BLE001
            logger.exception(
                "GEO_INTAKE_AGENT_FAILED",
                extra={
                    "task": "geo_intake",
                    "status": "failed",
                    "context": context,
                    "chat_id": chat_id,
                    "error_summary": str(exc)[:200],
                },
            )
            failed_job = await self._record_runtime_error(
                latest_job=latest_job,
                code="geo_intake_runtime_failed",
                message=str(exc),
                stage=context,
            )
            sent, _job = await send_message_safely(
                messaging_channel=self.messaging_channel,
                task_repository=self.task_repository,
                clock=self.clock,
                chat_id=chat_id,
                text=_build_intake_retry_message(language=self._language()),
                reply_markup=build_main_menu_keyboard(language=self._language()),
                context="geo_intake_runtime_failed",
                job=failed_job,
            )
            return PipelineResult(
                status="degraded",
                reply_text="Geo intake runtime failed" if sent else "Geo intake runtime failed and reply delivery degraded",
                error_type="geo_intake_runtime_failed",
            )

    async def _record_runtime_error(
        self,
        *,
        latest_job: ProcessingJob | None,
        code: str,
        message: str,
        stage: str,
    ) -> ProcessingJob | None:
        """Persist a recoverable runtime error on the active job when one exists."""
        if latest_job is None:
            return None
        updated_job = latest_job.model_copy(
            update={
                "errors": [
                    *latest_job.errors,
                    TaskError(
                        code=code,
                        message=message,
                        stage=stage,
                        recoverable=True,
                    ),
                ],
                "updated_at": self.clock.now_iso(),
            }
        )
        await self.task_repository.save_job(updated_job)
        return updated_job


def _looks_like_chunk_scoped_query(raw_text: str) -> bool:
    """Return True when direct parcel input includes an explicit chunk context."""
    lowered = str(raw_text or "").strip().lower()
    return ("chunk" in lowered or "чанк" in lowered) and any(
        token in lowered
        for token in ("parcel", "address", "lot plan", "lot/plan", "lot_plan", "lotplan", "cadastre", "кадастр", "адрес", "участок", "лот план")
    )


def _build_intake_retry_message(*, language: str) -> str:
    """Return a user-visible retry prompt for transient intake/LLM failures."""
    if str(language or "ru").strip().lower() == "en":
        return "The AI request could not be processed right now. Please resend your message in 1-2 minutes."
    return "Сейчас не удалось обработать запрос через AI. Повторите сообщение через 1-2 минуты."
