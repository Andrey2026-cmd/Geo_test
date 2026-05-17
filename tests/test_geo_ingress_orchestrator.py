import pytest

from src.services.geo_processing.ingress_orchestrator import GeoIngressOrchestrator


class _FakeClock:
    def now_iso(self) -> str:
        return "2026-05-18T10:00:00+00:00"


class _FakeMessenger:
    def __init__(self) -> None:
        self.messages: list[tuple[str, str]] = []

    async def send_message(self, chat_id: str, text: str) -> None:
        self.messages.append((chat_id, text))


class _FakeTaskRepository:
    def __init__(self) -> None:
        self.jobs = {}

    async def save_job(self, job) -> None:
        self.jobs[job.job_id] = job

    async def get_job(self, job_id: str):
        return self.jobs.get(job_id)

    async def find_latest_job_for_chat(self, chat_id: str):
        matches = [job for job in self.jobs.values() if job.chat_id == chat_id]
        if not matches:
            return None
        matches.sort(key=lambda item: item.updated_at, reverse=True)
        return matches[0]


def _normalized_payload(text: str) -> dict:
    return {
        "channel": "telegram",
        "source_identity": "5860759471",
        "external_user_id": "5860759471",
        "conversation_identity": "5860759471",
        "event_identity": "evt-1",
        "text": text,
        "content_type": "text",
    }


@pytest.mark.asyncio
async def test_start_command_sends_onboarding_message():
    messenger = _FakeMessenger()
    repository = _FakeTaskRepository()
    orchestrator = GeoIngressOrchestrator(
        settings=object(),
        messaging_channel=messenger,
        task_repository=repository,
        clock=_FakeClock(),
    )

    result = await orchestrator.handle_normalized_message(_normalized_payload("/start"))

    assert result.status == "success"
    assert messenger.messages
    assert "GeoProperty Scout QLD is connected." in messenger.messages[0][1]


@pytest.mark.asyncio
async def test_new_task_command_persists_job_and_sends_ack():
    messenger = _FakeMessenger()
    repository = _FakeTaskRepository()
    orchestrator = GeoIngressOrchestrator(
        settings=object(),
        messaging_channel=messenger,
        task_repository=repository,
        clock=_FakeClock(),
    )

    result = await orchestrator.handle_normalized_message(_normalized_payload("/new_task Carrara"))

    assert result.status == "success"
    saved_jobs = list(repository.jobs.values())
    assert len(saved_jobs) == 1
    assert saved_jobs[0].requested_regions == ["Carrara"]
    assert "Task created." in messenger.messages[0][1]


@pytest.mark.asyncio
async def test_status_command_reports_latest_job():
    messenger = _FakeMessenger()
    repository = _FakeTaskRepository()
    orchestrator = GeoIngressOrchestrator(
        settings=object(),
        messaging_channel=messenger,
        task_repository=repository,
        clock=_FakeClock(),
    )
    await orchestrator.handle_normalized_message(_normalized_payload("/new_task Carrara"))
    messenger.messages.clear()

    result = await orchestrator.handle_normalized_message(_normalized_payload("/status"))

    assert result.status == "success"
    assert "Latest task status:" in messenger.messages[0][1]
