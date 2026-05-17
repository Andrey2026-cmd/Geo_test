"""FastAPI webhook service bootstrap for GeoProperty Scout QLD."""
from __future__ import annotations

from fastapi import FastAPI

from .entrypoints.http_routes import router as http_router
from .entrypoints.runtime_dependencies import geo_ingress_orchestrator
from .settings import load_settings

app = FastAPI(title="GeoProperty Scout QLD Backend")
settings = load_settings()
app.state.settings = settings
app.include_router(http_router)


# Runtime test shim for the active Geo-AI ingress boundary.
def _geo_ingress_orchestrator():
    return geo_ingress_orchestrator(app.state.settings)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("src.main:app", host=settings.app_host, port=settings.app_port, reload=False)
