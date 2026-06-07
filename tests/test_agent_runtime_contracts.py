from src.domain.agent_runtime import AgentCallMetadata, AgentServiceError, GeoAgentServiceRequest


def test_agent_service_request_requires_contract_version():
    request = GeoAgentServiceRequest(
        contract_version="v1",
        correlation_id="corr-1",
        payload={"raw_text": "Carrara"},
        metadata=AgentCallMetadata(source_service="backend", operation="geo_intake"),
    )

    assert request.contract_version == "v1"
    assert request.metadata.source_service == "backend"


def test_agent_service_error_is_structured():
    error = AgentServiceError(code="timeout", message="vision agent timed out", retriable=True)

    assert error.code == "timeout"
    assert error.retriable is True
