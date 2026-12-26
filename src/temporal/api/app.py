"""FastAPI adapter exposing ``POST /v1/temporal/parse`` and the demo UI."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError as PydanticRequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from ..errors import RequestValidationError
from ..service import parse_text
from .schemas import ParseRequestModel, build_domain_request

_STATIC_DIR = Path(__file__).resolve().parent / "static"
_INDEX_FILE = _STATIC_DIR / "index.html"


def create_app() -> FastAPI:
    app = FastAPI(title="Temporal NLU", version="0.1.0")
    app.mount("/static", StaticFiles(directory=str(_STATIC_DIR)), name="static")

    @app.get("/", include_in_schema=False)
    async def index() -> FileResponse:
        return FileResponse(str(_INDEX_FILE))

    @app.exception_handler(RequestValidationError)
    async def handle_domain_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(status_code=400, content=exc.to_error())

    @app.exception_handler(PydanticRequestValidationError)
    async def handle_transport_error(
        _request: Request, exc: PydanticRequestValidationError
    ) -> JSONResponse:
        errors = exc.errors()
        message = "; ".join(str(error.get("msg", "Invalid request")) for error in errors)
        field = None
        if errors:
            location = errors[0].get("loc") or ()
            parts = [str(part) for part in location if part != "body"]
            if parts:
                field = ".".join(parts)
        error: Dict[str, Any] = {"code": "INVALID_REQUEST", "message": message or "Invalid request"}
        if field is not None:
            error["field"] = field
        return JSONResponse(status_code=400, content={"error": error})

    @app.post("/v1/temporal/parse")
    async def parse_endpoint(payload: ParseRequestModel) -> Dict[str, Any]:
        response = parse_text(build_domain_request(payload))
        return response.to_dict()

    return app


app = create_app()
