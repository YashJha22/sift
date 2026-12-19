import csv
import io
import time
from collections import defaultdict
from pathlib import Path
from typing import Literal

import httpx
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from sift.db import OptimizationRun, SessionLocal, init_db
from sift.optimizer import (
    build_word_diff,
    classify_task_and_model,
    compress_prompt,
    compute_savings,
    count_tokens,
    resolve_price,
    verify_constraints,
    verify_output_parity,
)
from sift.scanner import scan_github_repo

app = FastAPI(title="Sift", version="0.1.0")
init_db()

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
    resp.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self'; style-src 'self'; frame-ancestors 'none'"
    )
    return resp


def enforce_rate_limit(request: Request) -> None:
    forwarded = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    ip = forwarded or (request.client.host if request.client else "unknown")
    now = time.monotonic()
    cutoff = now - RATE_LIMIT_WINDOW_S

    # Drop stale buckets so memory stays bounded under distributed traffic.
    for key in [k for k, ts in _rate_buckets.items() if not ts or ts[-1] <= cutoff]:
        del _rate_buckets[key]

    recent = [t for t in _rate_buckets[ip] if t > cutoff]
    if len(recent) >= RATE_LIMIT_MAX:
        _rate_buckets[ip] = recent
        raise HTTPException(status_code=429, detail="Rate limit exceeded. Try again shortly.")
    recent.append(now)
    _rate_buckets[ip] = recent


def safe_csv_cell(value: object) -> object:
    if isinstance(value, str) and value and value[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value
    return value


class OptimizeRequest(BaseModel):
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
    rationale: str


class ScanRepoRequest(BaseModel):
    repo_url: str = Field(..., min_length=15, max_length=300)
    monthly_calls: int = Field(default=50_000, ge=1, le=100_000_000)
    model_preset: str = Field(default="gpt-4o")
    cost_per_1m_tokens: float | None = Field(default=None, ge=0.05, le=100.0)


class VerifyParityRequest(BaseModel):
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
    optimized_prompt: str
    recommended_model: str
    model_advice: ModelAdviceOut
    monthly_usd_saved: float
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
    return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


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
    try:
        opt_prompt, rec_model, notes = await compress_prompt(req.prompt)
    except (httpx.HTTPError, KeyError, ValueError) as exc:
        raise HTTPException(status_code=502, detail="Upstream compression service failed.") from exc

    opt_tok, _ = count_tokens(opt_prompt)
    saved = max(0, orig_tok - opt_tok)
    price = resolve_price(req.model_preset, req.cost_per_1m_tokens)
    savings = compute_savings(saved, req.monthly_calls, price)
    advice = classify_task_and_model(req.prompt, req.tool)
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
        recommended_model=final_model,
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
        optimized_prompt=opt_prompt,
        recommended_model=final_model,
        model_advice=ModelAdviceOut(
            task_type=advice.task_type,
            capabilities=advice.capabilities,
            recommended_model=advice.recommended_model,
            rationale=advice.rationale,
        ),
        monthly_usd_saved=savings.usd,
        monthly_wh_saved=savings.wh,
        monthly_co2_saved_g=savings.co2_g,
        notes=notes,
        constraints=ConstraintCheck(**constraints),
        diff=[DiffSegment(**seg) for seg in diff],
    )


@app.post("/api/verify")
async def verify_endpoint(req: VerifyParityRequest, request: Request) -> JSONResponse:
    enforce_rate_limit(request)
    try:
        result = await verify_output_parity(
            req.original_prompt,
            req.optimized_prompt,
            req.sample_input,
        )
    except (httpx.HTTPError, KeyError, ValueError) as exc:
        raise HTTPException(status_code=502, detail="Upstream verification service failed.") from exc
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
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail="Failed to fetch repository from GitHub.") from exc
    return JSONResponse(report)


@app.get("/api/history")
async def history_endpoint(db: Session = Depends(get_db)) -> JSONResponse:
    runs = db.query(OptimizationRun).order_by(OptimizationRun.id.desc()).limit(25).all()
    return JSONResponse({
        "totals": {
            "runs": len(runs),
            "tokens_saved": sum(r.tokens_saved for r in runs),
            "monthly_usd_saved": round(sum(r.monthly_usd_saved for r in runs), 2),
            "monthly_wh_saved": round(sum(r.monthly_wh_saved for r in runs), 2),
            "monthly_co2_saved_g": round(sum(r.monthly_co2_saved_g for r in runs), 1),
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


@app.delete("/api/history/{run_id}")
async def delete_run(run_id: int, db: Session = Depends(get_db)) -> dict[str, int]:
    run = db.get(OptimizationRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    db.delete(run)
    db.commit()
    return {"deleted": run_id}


@app.get("/api/export")
async def export_csv(db: Session = Depends(get_db)) -> StreamingResponse:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "id", "created_at", "original_tokens", "optimized_tokens", "tokens_saved",
        "monthly_calls", "monthly_usd_saved", "monthly_wh_saved", "monthly_co2_saved_g",
        "preservation_pct", "recommended_model", "optimized_prompt",
    ])
    for r in db.query(OptimizationRun).order_by(OptimizationRun.id.desc()).all():
        writer.writerow([
            r.id, r.created_at.isoformat(), r.original_tokens, r.optimized_tokens,
            r.tokens_saved, r.monthly_calls, r.monthly_usd_saved, r.monthly_wh_saved,
            r.monthly_co2_saved_g, r.preservation_pct,
            safe_csv_cell(r.recommended_model), safe_csv_cell(r.optimized_prompt),
        ])
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=sift_audit.csv"},
    )
