# The FastAPI app with /health, the GitHub import, the city (layout plus code analysis) and the AI assistant.
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from .assistant_routes import router as assistant_router
from .http_limits import LOCAL_ORIGIN_REGEX, allowed_origins, city_limiter, enforce, import_limiter
from .layout import LayoutError
from .pipeline import build_full_city
from .scan.github import GithubImportError, import_github
from .scan.model import ScanResult
from .scan_body import read_scan

app = FastAPI(title="FolderCity API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins(),
    allow_origin_regex=LOCAL_ORIGIN_REGEX,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

app.include_router(assistant_router)


@app.api_route("/health", methods=["GET", "HEAD"])
def health() -> dict[str, str]:
    return {"status": "ok"}


class GithubImportRequest(BaseModel):
    url: str


@app.post("/import/github", response_model=ScanResult)
def import_from_github(request: GithubImportRequest, http_request: Request) -> ScanResult:
    enforce(import_limiter(), http_request)
    try:
        return import_github(request.url)
    except GithubImportError as err:
        raise HTTPException(status_code=err.status_code, detail=err.message) from err


@app.post("/city", response_model=None)
def create_city(http_request: Request, scan: ScanResult = Depends(read_scan)) -> JSONResponse:
    enforce(city_limiter(), http_request)
    try:
        return JSONResponse(build_full_city(scan).to_json_dict())
    except LayoutError as err:
        raise HTTPException(status_code=422, detail=str(err)) from err
