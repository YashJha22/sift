import csv
import hmac
import io
import os
import time
from collections import defaultdict
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

import httpx
from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import func
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException as StarletteHTTPException

from sift.db import OptimizationRun, SessionLocal, init_db
from sift.optimizer import (
    MODEL_PRICING_USD_PER_1M,
    build_word_diff,
    classify_task_and_model,
    compress_prompt,
    compute_routed_savings,
    compute_savings,
    count_tokens,
    resolve_price,
    verify_constraints,
    verify_output_parity,
)
from sift.scanner import scan_github_repo


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


_is_prod = os.getenv("SIFT_ENV", "").strip().lower() == "production"
app = FastAPI(
    title="Sift",
    version="0.1.0",
    lifespan=lifespan,
    docs_url=None if _is_prod else "/docs",
    redoc_url=None if _is_prod else "/redoc",
)

_allowed_hosts = [h.strip() for h in os.getenv("SIFT_ALLOWED_HOSTS", "").split(",") if h.strip()]
if _allowed_hosts:
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=_allowed_hosts)

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
SEO_DIR = Path(__file__).resolve().parent.parent / "seo"
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

RATE_LIMIT_MAX = 20
RATE_LIMIT_WINDOW_S = 60.0
_rate_buckets: dict[str, list[float]] = defaultdict(list)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    resp = await call_next(request)
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Referrer-Policy"] = "no-referrer"
    resp.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    resp.headers["Cross-Origin-Opener-Policy"] = "same-origin"
    resp.headers["Cross-Origin-Resource-Policy"] = "same-origin"
    resp.headers["X-Permitted-Cross-Domain-Policies"] = "none"
    resp.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self'; style-src 'self'; "
        "base-uri 'none'; form-action 'self'; object-src 'none'; frame-ancestors 'none'"
    )
    if request.url.scheme == "https" or request.headers.get("x-forwarded-proto") == "https":
        resp.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    if request.url.path.startswith("/api/"):
        resp.headers["Cache-Control"] = "no-store"
    return resp


def enforce_rate_limit(request: Request) -> None:
    forwarded_parts = [p.strip() for p in request.headers.get("x-forwarded-for", "").split(",") if p.strip()]
    ip = forwarded_parts[-1] if forwarded_parts else (request.client.host if request.client else "unknown")
    now = time.monotonic()
    cutoff = now - RATE_LIMIT_WINDOW_S

    for key in [k for k, ts in _rate_buckets.items() if not ts or ts[-1] <= cutoff]:
        del _rate_buckets[key]

    recent = [t for t in _rate_buckets[ip] if t > cutoff]
    if len(recent) >= RATE_LIMIT_MAX:
        _rate_buckets[ip] = recent
        raise HTTPException(
            status_code=429,
            detail="Rate limit exceeded. Try again shortly.",
            headers={"Retry-After": str(int(RATE_LIMIT_WINDOW_S))},
        )
    recent.append(now)
    _rate_buckets[ip] = recent


def safe_csv_cell(value: object) -> object:
    if isinstance(value, str):
        stripped = value.lstrip()
        if stripped and stripped[0] in ("=", "+", "-", "@", "\t", "\r"):
            return "'" + value
    return value


class OptimizeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    prompt: str = Field(..., min_length=10, max_length=25_000)
    monthly_calls: int = Field(default=50_000, ge=1, le=100_000_000)
    tool: str = Field(default="direct-api")
    model_preset: str = Field(default="gpt-4o")
    cost_per_1m_tokens: float | None = Field(default=None, ge=0.05, le=100.0)

    @field_validator("prompt")
    @classmethod
    def prompt_not_blank(cls, v: str) -> str:
        stripped = v.strip()
        if len(stripped) < 10:
            raise ValueError("Prompt must contain at least 10 non-whitespace characters.")
        return stripped


class DiffSegment(BaseModel):
    kind: Literal["equal", "delete", "insert"]
    text: str


class ConstraintCheck(BaseModel):
    score_pct: float
    preserved: list[str]
    missing: list[str]


class ModelAdviceOut(BaseModel):
    task_type: str
    capabilities: list[str]
    recommended_model: str
    recommended_price_per_1m: float
    rationale: str


class ScanRepoRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    repo_url: str = Field(..., min_length=15, max_length=300)
    monthly_calls: int = Field(default=50_000, ge=1, le=100_000_000)
    tool: str = Field(default="direct-api")
    model_preset: str = Field(default="gpt-4o")
    cost_per_1m_tokens: float | None = Field(default=None, ge=0.05, le=100.0)


class VerifyParityRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    original_prompt: str = Field(..., min_length=10, max_length=25_000)
    optimized_prompt: str = Field(..., min_length=5, max_length=25_000)
    sample_input: str = Field(..., min_length=2, max_length=4_000)


class OptimizeResponse(BaseModel):
    id: int
    original_tokens: int
    optimized_tokens: int
    tokens_saved: int
    reduction_pct: float
    tokenizer: str
    mode: str
    optimized_prompt: str
    recommended_model: str
    model_advice: ModelAdviceOut
    monthly_usd_saved: float
    routed_monthly_usd_saved: float
    monthly_wh_saved: float
    monthly_co2_saved_g: float
    notes: str
    constraints: ConstraintCheck
    diff: list[DiffSegment]


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@app.exception_handler(StarletteHTTPException)
async def custom_http_exception_handler(request: Request, exc: StarletteHTTPException):
    if exc.status_code == 404 and not request.url.path.startswith("/api/"):
        return FileResponse(STATIC_DIR / "404.html", status_code=404)
    return JSONResponse({"detail": exc.detail}, status_code=exc.status_code, headers=exc.headers)


@app.exception_handler(Exception)
async def unhandled_exception_handler(_request: Request, _exc: Exception):
    return JSONResponse({"detail": "Internal server error."}, status_code=500)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/config")
async def config() -> dict:
    return {"pricing_usd_per_1m": MODEL_PRICING_USD_PER_1M}


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/robots.txt")
async def robots_txt() -> FileResponse:
    return FileResponse(SEO_DIR / "robots.txt", media_type="text/plain")


@app.get("/sitemap.xml")
async def sitemap_xml() -> FileResponse:
    return FileResponse(SEO_DIR / "sitemap.xml", media_type="application/xml")


@app.get("/privacy")
async def privacy_page() -> FileResponse:
    return FileResponse(STATIC_DIR / "privacy.html")


@app.get("/terms")
async def terms_page() -> FileResponse:
    return FileResponse(STATIC_DIR / "terms.html")


@app.get("/thanks")
async def thanks_page() -> FileResponse:
    return FileResponse(STATIC_DIR / "thanks.html")


@app.post("/api/optimize", response_model=OptimizeResponse)
async def optimize_endpoint(
    req: OptimizeRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> OptimizeResponse:
    enforce_rate_limit(request)
    orig_tok, tokenizer = count_tokens(req.prompt)
    opt_prompt, rec_model, notes, mode = await compress_prompt(req.prompt, req.tool)

    opt_tok, _ = count_tokens(opt_prompt)
    saved = max(0, orig_tok - opt_tok)
    price = resolve_price(req.model_preset, req.cost_per_1m_tokens)
    savings = compute_savings(saved, req.monthly_calls, price)
    advice = classify_task_and_model(req.prompt, req.tool)
    routed_usd = compute_routed_savings(
        orig_tok, opt_tok, req.monthly_calls, price, advice.recommended_price_per_1m
    )
    constraints = verify_constraints(req.prompt, opt_prompt)
    diff = build_word_diff(req.prompt, opt_prompt)
    final_model = advice.recommended_model if req.tool != "direct-api" else rec_model

    run = OptimizationRun(
        original_prompt=req.prompt,
        optimized_prompt=opt_prompt,
        original_tokens=orig_tok,
        optimized_tokens=opt_tok,
        tokens_saved=saved,
        monthly_calls=req.monthly_calls,
        monthly_usd_saved=savings.usd,
        monthly_wh_saved=savings.wh,
        monthly_co2_saved_g=savings.co2_g,
        preservation_pct=constraints["score_pct"],
        recommended_model=final_model[:120],
        notes=notes,
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    return OptimizeResponse(
        id=run.id,
        original_tokens=orig_tok,
        optimized_tokens=opt_tok,
        tokens_saved=saved,
        reduction_pct=round((saved / orig_tok) * 100.0, 1) if orig_tok else 0.0,
        tokenizer=tokenizer,
        mode=mode,
        optimized_prompt=opt_prompt,
        recommended_model=final_model,
        model_advice=ModelAdviceOut(
            task_type=advice.task_type,
            capabilities=advice.capabilities,
            recommended_model=advice.recommended_model,
            recommended_price_per_1m=advice.recommended_price_per_1m,
            rationale=advice.rationale,
        ),
        monthly_usd_saved=savings.usd,
        routed_monthly_usd_saved=routed_usd,
        monthly_wh_saved=savings.wh,
        monthly_co2_saved_g=savings.co2_g,
        notes=notes,
        constraints=ConstraintCheck(**constraints),
        diff=[DiffSegment(**seg) for seg in diff],
    )


@app.post("/api/verify")
async def verify_endpoint(req: VerifyParityRequest, request: Request) -> JSONResponse:
    enforce_rate_limit(request)
    result = await verify_output_parity(
        req.original_prompt,
        req.optimized_prompt,
        req.sample_input,
    )
    return JSONResponse(result)


@app.post("/api/scan-repo")
async def scan_repo_endpoint(req: ScanRepoRequest, request: Request) -> JSONResponse:
    enforce_rate_limit(request)
    try:
        report = await scan_github_repo(
            req.repo_url,
            req.monthly_calls,
            req.model_preset,
            req.cost_per_1m_tokens,
            req.tool,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail="Failed to fetch repository from GitHub.") from exc
    return JSONResponse(report)


@app.get("/api/history")
async def history_endpoint(
    request: Request,
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    q: str | None = Query(default=None, max_length=100),
    db: Session = Depends(get_db),
) -> JSONResponse:
    enforce_rate_limit(request)
    agg = db.query(
        func.count(OptimizationRun.id),
        func.coalesce(func.sum(OptimizationRun.tokens_saved), 0),
        func.coalesce(func.sum(OptimizationRun.monthly_usd_saved), 0.0),
        func.coalesce(func.sum(OptimizationRun.monthly_wh_saved), 0.0),
        func.coalesce(func.sum(OptimizationRun.monthly_co2_saved_g), 0.0),
    ).one()
    query = db.query(OptimizationRun)
    if q and q.strip():
        pattern = f"%{q.strip()}%"
        query = query.filter(
            OptimizationRun.optimized_prompt.ilike(pattern)
            | OptimizationRun.recommended_model.ilike(pattern)
        )
    runs = query.order_by(OptimizationRun.id.desc()).offset(offset).limit(limit).all()
    return JSONResponse({
        "totals": {
            "runs": int(agg[0]),
            "tokens_saved": int(agg[1]),
            "monthly_usd_saved": round(float(agg[2]), 2),
            "monthly_wh_saved": round(float(agg[3]), 2),
            "monthly_co2_saved_g": round(float(agg[4]), 1),
        },
        "runs": [
            {
                "id": r.id,
                "original_tokens": r.original_tokens,
                "optimized_tokens": r.optimized_tokens,
                "tokens_saved": r.tokens_saved,
                "monthly_usd_saved": r.monthly_usd_saved,
                "monthly_co2_saved_g": r.monthly_co2_saved_g,
                "preservation_pct": r.preservation_pct,
                "recommended_model": r.recommended_model,
                "optimized_prompt": r.optimized_prompt[:140],
            }
            for r in runs
        ],
    })


@app.get("/api/history/{run_id}")
async def get_run(run_id: int, request: Request, db: Session = Depends(get_db)) -> JSONResponse:
    enforce_rate_limit(request)
    run = db.get(OptimizationRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    return JSONResponse({
        "id": run.id,
        "created_at": run.created_at.isoformat(),
        "original_prompt": run.original_prompt,
        "optimized_prompt": run.optimized_prompt,
        "original_tokens": run.original_tokens,
        "optimized_tokens": run.optimized_tokens,
        "tokens_saved": run.tokens_saved,
        "monthly_calls": run.monthly_calls,
        "monthly_usd_saved": run.monthly_usd_saved,
        "monthly_wh_saved": run.monthly_wh_saved,
        "monthly_co2_saved_g": run.monthly_co2_saved_g,
        "preservation_pct": run.preservation_pct,
        "recommended_model": run.recommended_model,
        "notes": run.notes,
    })


@app.delete("/api/history/{run_id}")
async def delete_run(run_id: int, request: Request, db: Session = Depends(get_db)) -> dict[str, int]:
    admin_token = os.getenv("SIFT_ADMIN_TOKEN", "").strip()
    if admin_token:
        bearer = request.headers.get("authorization", "").removeprefix("Bearer ").strip()
        provided = request.headers.get("x-admin-token", "").strip() or bearer
        if not provided or not hmac.compare_digest(provided, admin_token):
            raise HTTPException(status_code=403, detail="Admin token required to delete runs.")
    run = db.get(OptimizationRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    db.delete(run)
    db.commit()
    return {"deleted": run_id}


@app.get("/api/export")
async def export_csv(request: Request, db: Session = Depends(get_db)) -> StreamingResponse:
    enforce_rate_limit(request)
    def row_stream():
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow([
            "id", "created_at", "original_tokens", "optimized_tokens", "tokens_saved",
            "monthly_calls", "monthly_usd_saved", "monthly_wh_saved", "monthly_co2_saved_g",
            "preservation_pct", "recommended_model", "optimized_prompt",
        ])
        yield buf.getvalue()
        buf.seek(0)
        buf.truncate(0)
        for r in db.query(OptimizationRun).order_by(OptimizationRun.id.desc()).all():
            writer.writerow([
                r.id, r.created_at.isoformat(), r.original_tokens, r.optimized_tokens,
                r.tokens_saved, r.monthly_calls, r.monthly_usd_saved, r.monthly_wh_saved,
                r.monthly_co2_saved_g, r.preservation_pct,
                safe_csv_cell(r.recommended_model), safe_csv_cell(r.optimized_prompt),
            ])
            yield buf.getvalue()
            buf.seek(0)
            buf.truncate(0)

    return StreamingResponse(
        row_stream(),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=sift_audit.csv"},
    )
