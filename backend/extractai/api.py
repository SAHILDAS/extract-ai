"""Local REST API for ingestion, extraction, review, and export."""

import csv
import io
import math
import os
import time
from copy import deepcopy
from decimal import Decimal, InvalidOperation
from pathlib import Path
from threading import BoundedSemaphore, Lock
from typing import Annotated, Literal

import simplejson as json
from fastapi import APIRouter, FastAPI, File, HTTPException, Query, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, StreamingResponse
from pydantic import Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm.exc import StaleDataError
from starlette.staticfiles import StaticFiles
from starlette.types import ASGIApp, Receive, Scope, Send

from .db import (
    Document,
    EvaluationResult,
    EvaluationRun,
    Job,
    ReviewAction,
    Schema,
    SchemaVersion,
    engine,
    transaction,
)
from .domain import ConfigModel, SchemaSpec, assess, compile_schema, import_schema
from .engines import (
    MAX_CHARS,
    MAX_UPLOAD,
    InputError,
    ProviderError,
    extract,
    ingest_file,
    ingest_text,
    ner_entities,
    refresh,
)
from .evaluation import DATASET, cases, evaluation
from .templates import SAMPLES, TEMPLATES

Method = Literal["rules", "ner", "llm", "hybrid"]
Provider = Literal["mock", "ollama"]
JOB_LIMIT = BoundedSemaphore(2)
TEMPLATE_LOCK = Lock()
MAX_BODY = MAX_UPLOAD + 128 * 1024
Page = Annotated[int, Query(ge=0, le=1_000_000)]
PageSize = Annotated[int, Query(ge=1, le=100)]


class Json(Response):
    media_type = "application/json"

    def render(self, content):
        return json.dumps(content, ensure_ascii=False).encode()


def problem(code, message):
    return Json({"detail": message}, status_code=code)


class LimitBody:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] != "http" or scope["method"] not in {"POST", "PATCH", "PUT"}:
            await self.app(scope, receive, send)
            return
        messages, count = [], 0
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            count += len(message.get("body", b""))
            if count > MAX_BODY:
                await problem(413, "Request body exceeds the size limit")(
                    scope, receive, send
                )
                return
            messages.append(message)
            if not message.get("more_body"):
                break
        pending = iter(messages)

        async def bounded_receive():
            message = next(pending, None)
            return message if message is not None else await receive()

        await self.app(scope, bounded_receive, send)


class TextInput(ConfigModel):
    text: str = Field(max_length=MAX_CHARS)


class ExtractionInput(ConfigModel):
    document_id: str
    version_id: str
    method: Method = "rules"
    provider: Provider = "mock"


class CompareInput(ExtractionInput):
    compare_with: Method = "llm"


class ReviewInput(ConfigModel):
    revision: int = Field(ge=0)
    action: Literal[
        "correct",
        "approve",
        "reject",
        "missing",
        "not_applicable",
        "comment",
        "approve_record",
    ]
    field: str | None = None
    value: str | bool | int | Decimal | list | None = None
    reason: str = Field(default="", max_length=1000)
    reviewer: str = Field(default="local", max_length=80)
    start: int | None = Field(default=None, ge=0)
    end: int | None = Field(default=None, ge=0)


class EvaluationInput(ConfigModel):
    method: Method = "rules"
    provider: Provider = "mock"
    category: Literal["contact", "invoice", "employment"] | None = None


def required(session, model, obj_id):
    value = session.get(model, obj_id)
    if value is None:
        raise HTTPException(404, "Record not found")
    return value


def version_view(row):
    spec = SchemaSpec.model_validate(row.definition)
    return {
        "id": row.id,
        "schema_id": row.schema_id,
        "version": row.version,
        "definition": row.definition,
        "json_schema": compile_schema(spec),
        "created_at": row.created_at,
    }


def schema_view(session, row):
    latest = session.scalar(
        select(SchemaVersion)
        .where(SchemaVersion.schema_id == row.id)
        .order_by(SchemaVersion.version.desc())
        .limit(1)
    )
    return {
        "id": row.id,
        "name": row.name,
        "archived": row.archived,
        "latest": version_view(latest),
    }


def document_view(row):
    return {
        "id": row.id,
        "name": row.name,
        "text": row.text,
        "pages": row.pages,
        "metadata": row.meta,
        "created_at": row.created_at,
    }


def job_summary(job, name=None):
    return {
        "id": job.id,
        "document_id": job.document_id,
        "schema_version_id": job.schema_version_id,
        "parent_id": job.parent_id,
        "method": job.method,
        "provider": job.provider,
        "status": job.status,
        "review_status": job.review_status,
        "revision": job.revision,
        "created_at": job.created_at,
        "duration_ms": job.original["duration_ms"],
        "document_name": name,
    }


def result_view(snapshot):
    return {
        **snapshot,
        "record_json": json.dumps(snapshot["values"], ensure_ascii=False, indent=2),
        "fields": {
            name: {
                **field,
                "value_text": json.dumps(field["value"], ensure_ascii=False)
                if isinstance(field["value"], (int, Decimal, float, list, dict))
                and not isinstance(field["value"], bool)
                else None,
            }
            for name, field in snapshot["fields"].items()
        },
    }


def job_view(session, job):
    doc = required(session, Document, job.document_id)
    return {
        **job_summary(job, doc.name),
        "original": result_view(job.original),
        "current": result_view(job.current),
        "document": document_view(doc),
        "schema": version_view(required(session, SchemaVersion, job.schema_version_id)),
    }


def add_version(session, schema_id, spec, number):
    row = SchemaVersion(
        schema_id=schema_id, version=number, definition=spec.model_dump(mode="json")
    )
    session.add(row)
    session.flush()
    return row


def add_schema(session, spec):
    row = Schema(name=spec.name)
    session.add(row)
    session.flush()
    add_version(session, row.id, spec, 1)
    return schema_view(session, row)


def init_templates(bind):
    with TEMPLATE_LOCK, transaction(bind) as session:
        for key, spec in TEMPLATES.items():
            schema = session.get(Schema, key)
            if schema is None:
                session.add(Schema(id=key, name=spec.name))
                session.flush()
                add_version(session, key, spec, 1)


def execute(bind, payload, parent_id=None):
    with transaction(bind) as session:
        version = required(session, SchemaVersion, payload.version_id)
        saved = required(session, Document, payload.document_id)
        spec, text, pages = (
            SchemaSpec.model_validate(version.definition),
            saved.text,
            saved.pages,
        )
    if not JOB_LIMIT.acquire(blocking=False):
        raise HTTPException(429, "Extraction slots are busy")
    try:
        result = extract(text, spec, pages, payload.method, payload.provider)
    finally:
        JOB_LIMIT.release()
    with transaction(bind) as session:
        row = Job(
            schema_version_id=payload.version_id,
            document_id=payload.document_id,
            parent_id=parent_id,
            method=payload.method,
            provider=payload.provider if payload.method in {"llm", "hybrid"} else None,
            status=result["status"],
            review_status=result["review_status"],
            original=result,
            current=result,
        )
        session.add(row)
        session.flush()
        return job_view(session, row)


def csv_text(value):
    if value is None:
        return ""
    if isinstance(value, str):
        trimmed = value.lstrip()
        return (
            "'" + value
            if value[:1] in {"\t", "\r", "\n"} or trimmed[:1] in {"=", "+", "-", "@"}
            else value
        )
    return json.dumps(value, ensure_ascii=False)


def do_review(session, job, payload):
    if payload.revision != job.revision:
        raise HTTPException(409, "This record changed. Reload it before reviewing")
    current = deepcopy(job.current)
    fields = current["fields"]
    version = required(session, SchemaVersion, job.schema_version_id)
    spec = SchemaSpec.model_validate(version.definition)
    name = payload.field
    before = deepcopy(fields.get(name))
    action = payload.action
    if action not in {"approve_record", "comment"} and name not in fields:
        raise HTTPException(422, "Select an existing field")
    if (
        action in {"correct", "reject", "missing", "not_applicable", "comment"}
        and not payload.reason.strip()
    ):
        raise HTTPException(422, "Enter a review reason or comment")
    if action == "correct":
        doc = required(session, Document, job.document_id)
        field = next(f for f in spec.fields if f.name == name)
        start, end = payload.start, payload.end
        if (
            (start is None) != (end is None)
            or start is not None
            and not start < end <= len(doc.text)
        ):
            raise HTTPException(422, "Evidence offsets are out of bounds")
        if start is None and isinstance(payload.value, str) and payload.value:
            found = doc.text.find(payload.value)
            if found >= 0 and doc.text.find(payload.value, found + 1) == -1:
                start, end = found, found + len(payload.value)
        item = {
            "raw": payload.value,
            "start": start,
            "end": end,
            "method": "human",
            "quote": doc.text[start:end] if start is not None else None,
        }
        updated = assess(
            doc.text,
            SchemaSpec(name=spec.name, fields=[field]),
            {name: [item]},
            doc.pages,
        )[name]
        if updated["status"] in {"invalid", "ambiguous", "missing"}:
            raise HTTPException(
                422,
                (updated["evidence"] or {}).get("error") or "Correction needs a value",
            )
        updated["status"] = "human_corrected"
        updated["candidates"] = before["candidates"] + updated["candidates"]
        fields[name] = updated
    if action == "approve":
        if (
            before["value"] is None
            or not before["schema_valid"]
            or not before["business_valid"]
        ):
            raise HTTPException(
                422, "Resolve missing or invalid values before approving"
            )
        fields[name]["status"] = "human_verified"
    if action in {"reject", "missing", "not_applicable"}:
        fields[name].update(
            value=None,
            status={
                "reject": "rejected",
                "missing": "missing",
                "not_applicable": "not_applicable",
            }[action],
        )
    current["values"], current["issues"] = refresh(spec, fields)
    blockers = [i for i in current["issues"] if i["severity"] == "error"]
    if action == "approve_record":
        pending = [
            f
            for f in fields.values()
            if f["status"] in {"unsupported", "conflicting", "invalid", "ambiguous"}
        ]
        if blockers or pending:
            raise HTTPException(
                422,
                "Resolve validation issues and uncertain fields before approving the record",
            )
        current["review_status"] = "approved"
    elif action != "comment":
        current["review_status"] = "needs_review" if current["issues"] else "ready"
    job.revision += 1
    job.current = current
    job.review_status = current["review_status"]
    session.add(
        ReviewAction(
            job_id=job.id,
            field=name,
            revision=job.revision,
            action=action,
            detail={
                "before": before,
                "after": fields.get(name),
                "reason": payload.reason,
                "reviewer": payload.reviewer,
            },
        )
    )
    session.flush()
    return job_view(session, job)


def create_app(bind=engine):
    app = FastAPI(title="ExtractAI", version="0.1.0", default_response_class=Json)
    app.add_middleware(LimitBody)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Content-Type"],
    )
    api = APIRouter(prefix="/api/v1")

    @app.exception_handler(RequestValidationError)
    async def invalid_payload(_request: Request, error: RequestValidationError):
        return problem(
            422,
            "; ".join(
                f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in error.errors()
            )[:1600],
        )

    @app.exception_handler(InputError)
    async def input_error(_request: Request, error):
        return problem(422, str(error))

    @app.exception_handler(ProviderError)
    async def provider_error(_request: Request, error):
        return problem(503, str(error))

    @app.exception_handler(StaleDataError)
    @app.exception_handler(IntegrityError)
    async def conflict(_request: Request, _error):
        return problem(409, "Conflicting update or referenced record. Reload and retry")

    @app.exception_handler(SQLAlchemyError)
    async def database_error(_request: Request, _error):
        return problem(
            503, "Database unavailable. Check that migrations have been applied"
        )

    @api.get("/health")
    def health():
        with transaction(bind) as session:
            session.scalar(select(func.count()).select_from(Schema))
        return {"status": "ok"}

    @api.get("/providers")
    def providers():
        model = os.getenv("EXTRACTAI_OLLAMA_MODEL")
        return [
            {"id": "mock", "model": "deterministic-mock", "configured": True},
            {"id": "ollama", "model": model, "configured": bool(model)},
        ]

    @api.get("/providers/{provider}/models")
    def models(provider: Provider):
        return [
            entry["model"]
            for entry in providers()
            if entry["id"] == provider and entry["configured"]
        ]

    @api.get("/templates")
    def templates():
        init_templates(bind)
        with transaction(bind) as session:
            return [
                {
                    **schema_view(session, required(session, Schema, key)),
                    "sample": SAMPLES[key],
                }
                for key in TEMPLATES
            ]

    @api.get("/templates/{key}")
    def template(key: str):
        if key not in TEMPLATES:
            raise HTTPException(404, "Unknown template")
        return next(row for row in templates() if row["id"] == key)

    @api.get("/schemas")
    def schemas(offset: Page = 0, limit: PageSize = 50):
        init_templates(bind)
        with transaction(bind) as session:
            return [
                schema_view(session, row)
                for row in session.scalars(
                    select(Schema)
                    .where(Schema.archived.is_(False))
                    .order_by(Schema.created_at, Schema.id)
                    .offset(offset)
                    .limit(limit)
                )
            ]

    @api.post("/schemas", status_code=201)
    def create_schema(spec: SchemaSpec):
        with transaction(bind) as session:
            return add_schema(session, spec)

    @api.post("/schemas/import", status_code=201)
    def imported(body: dict):
        try:
            spec = import_schema(body)
        except (ValueError, TypeError, InvalidOperation) as error:
            raise HTTPException(422, str(error)[:1000]) from error
        return create_schema(spec)

    @api.post("/schemas/validate")
    def preview(spec: SchemaSpec):
        return Json(compile_schema(spec))

    @api.get("/schemas/{key}")
    def get_schema(key: str):
        with transaction(bind) as session:
            return schema_view(session, required(session, Schema, key))

    @api.get("/schemas/{key}/versions")
    def versions(key: str):
        with transaction(bind) as session:
            required(session, Schema, key)
            return [
                version_view(row)
                for row in session.scalars(
                    select(SchemaVersion)
                    .where(SchemaVersion.schema_id == key)
                    .order_by(SchemaVersion.version.desc())
                )
            ]

    @api.post("/schemas/{key}/versions", status_code=201)
    def create_version(key: str, spec: SchemaSpec):
        with transaction(bind) as session:
            row = required(session, Schema, key)
            if row.archived or key in TEMPLATES:
                raise HTTPException(
                    409, "Duplicate a template before editing, or use an active schema"
                )
            number = session.scalar(
                select(func.max(SchemaVersion.version)).where(
                    SchemaVersion.schema_id == key
                )
            )
            row.name = spec.name
            add_version(session, key, spec, number + 1)
            return schema_view(session, row)

    @api.post("/schemas/{key}/duplicate", status_code=201)
    def duplicate(key: str):
        with transaction(bind) as session:
            source = schema_view(session, required(session, Schema, key))["latest"][
                "definition"
            ]
            return add_schema(
                session,
                SchemaSpec.model_validate(
                    {**source, "name": source["name"][:113] + " copy"}
                ),
            )

    @api.delete("/schemas/{key}", status_code=204)
    def archive(key: str):
        with transaction(bind) as session:
            if key in TEMPLATES:
                raise HTTPException(409, "Built-in templates are always available")
            required(session, Schema, key).archived = True
        return Response(status_code=204)

    def save_document(name, text, pages, kind, size, duration):
        with transaction(bind) as session:
            doc = Document(
                name=name,
                text=text,
                pages=pages,
                meta={
                    "type": kind,
                    "characters": len(text),
                    "token_estimate": math.ceil(len(text) / 4),
                    "page_count": len(pages),
                    "bytes": size,
                    "parse_ms": round(duration * 1000, 3),
                    "status": "ready",
                },
            )
            session.add(doc)
            session.flush()
            return document_view(doc)

    @api.post("/documents/text", status_code=201)
    def text_document(body: TextInput):
        start = time.perf_counter()
        text, pages = ingest_text(body.text)
        return save_document(
            "Pasted text",
            text,
            pages,
            "text",
            len(text.encode()),
            time.perf_counter() - start,
        )

    @api.post("/documents", status_code=201)
    def upload(file: Annotated[UploadFile, File()]):
        filename = Path((file.filename or "").replace("\\", "/")).name
        data = file.file.read(MAX_UPLOAD + 1)
        mark = time.perf_counter()
        text, pages = ingest_file(filename, data)
        return save_document(
            filename[:180],
            text,
            pages,
            filename.rsplit(".", 1)[-1].lower(),
            len(data),
            time.perf_counter() - mark,
        )

    @api.get("/documents/{key}")
    def get_document(key: str):
        with transaction(bind) as session:
            return document_view(required(session, Document, key))

    @api.delete("/documents/{key}", status_code=204)
    def delete_document(key: str):
        with transaction(bind) as session:
            session.delete(required(session, Document, key))
        return Response(status_code=204)

    @api.post("/ner/analyze")
    def analyze(body: TextInput):
        text, _ = ingest_text(body.text)
        if not JOB_LIMIT.acquire(blocking=False):
            raise HTTPException(429, "Extraction slots are busy")
        try:
            return {"entities": ner_entities(text)}
        finally:
            JOB_LIMIT.release()

    @api.post("/extractions", status_code=201)
    def run(body: ExtractionInput):
        return Json(execute(bind, body), status_code=201)

    @api.post("/extractions/compare", status_code=201)
    def compare(body: CompareInput):
        if body.compare_with == body.method:
            raise HTTPException(422, "Select two different methods")
        return Json(
            [
                execute(bind, body),
                execute(bind, body.model_copy(update={"method": body.compare_with})),
            ],
            status_code=201,
        )

    @api.get("/extractions")
    def history(
        offset: Page = 0,
        limit: PageSize = 30,
        search: Annotated[str, Query(max_length=100)] = "",
        method: Method | None = None,
        review: str | None = None,
        schema_id: str | None = None,
    ):
        query = select(Job, Document.name).join(Document)
        if search:
            query = query.where(Document.name.icontains(search, autoescape=True))
        if method:
            query = query.where(Job.method == method)
        if review:
            query = query.where(Job.review_status == review)
        if schema_id:
            query = query.join(SchemaVersion).where(
                SchemaVersion.schema_id == schema_id
            )
        with transaction(bind) as session:
            return [
                job_summary(row, name)
                for row, name in session.execute(
                    query.order_by(Job.created_at.desc(), Job.id.desc())
                    .offset(offset)
                    .limit(limit)
                )
            ]

    @api.get("/reviews/queue")
    def queue(offset: Page = 0, limit: PageSize = 30):
        return history(offset=offset, limit=limit, review="needs_review")

    def load_job(key: str):
        with transaction(bind) as session:
            return job_view(session, required(session, Job, key))

    @api.get("/extractions/{key}")
    def get_job(key: str):
        return Json(load_job(key))

    @api.get("/extractions/{key}/fields")
    def get_fields(key: str):
        return Json(load_job(key)["current"]["fields"])

    @api.get("/extractions/{key}/issues")
    def get_issues(key: str):
        return load_job(key)["current"]["issues"]

    @api.delete("/extractions/{key}", status_code=204)
    def delete_job(key: str):
        with transaction(bind) as session:
            session.delete(required(session, Job, key))
        return Response(status_code=204)

    @api.post("/extractions/{key}/retry", status_code=201)
    def retry(key: str):
        with transaction(bind) as session:
            job = required(session, Job, key)
            body = ExtractionInput(
                document_id=job.document_id,
                version_id=job.schema_version_id,
                method=job.method,
                provider=job.provider or "mock",
            )
        return Json(execute(bind, body, parent_id=key), status_code=201)

    @api.post("/extractions/{key}/validate")
    def revalidate(key: str):
        with transaction(bind) as session:
            job = required(session, Job, key)
            version = required(session, SchemaVersion, job.schema_version_id)
            spec = SchemaSpec.model_validate(version.definition)
            values, issues = refresh(spec, deepcopy(job.current["fields"]))
            return {"values": values, "issues": issues}

    @api.post("/extractions/{key}/review")
    def review_record(key: str, body: ReviewInput):
        with transaction(bind) as session:
            return do_review(session, required(session, Job, key), body)

    @api.patch("/extractions/{key}/fields/{field}")
    def review_field(key: str, field: str, body: ReviewInput):
        return review_record(key, body.model_copy(update={"field": field}))

    @api.get("/extractions/{key}/review-history")
    def review_history(key: str):
        with transaction(bind) as session:
            required(session, Job, key)
            rows = session.scalars(
                select(ReviewAction)
                .where(ReviewAction.job_id == key)
                .order_by(ReviewAction.revision.desc())
                .limit(200)
            )
            return [
                {
                    "id": row.id,
                    "revision": row.revision,
                    "field": row.field,
                    "action": row.action,
                    "created_at": row.created_at,
                    **row.detail,
                }
                for row in rows
            ]

    @api.get("/extractions/{key}/export")
    def export(
        key: str,
        format: Literal["json", "csv"] = "json",
        variant: Literal["raw", "normalized", "reviewed"] = "reviewed",
    ):
        job = load_job(key)
        base = job["current"] if variant == "reviewed" else job["original"]
        if variant == "reviewed" and job["review_status"] != "approved":
            raise HTTPException(
                409, "Approve the record before exporting reviewed data"
            )
        values = (
            {n: f["raw"] for n, f in base["fields"].items()}
            if variant == "raw"
            else base["values"]
        )
        headers = {
            "Content-Disposition": f'attachment; filename="extractai-{key[:10]}-{variant}.{format}"'
        }
        if format == "json":
            return Json(
                {
                    "variant": variant,
                    "review_status": job["review_status"],
                    "values": values,
                    "issues": base["issues"],
                },
                headers=headers,
            )
        output = io.StringIO(newline="")
        ordered = [f["name"] for f in job["schema"]["definition"]["fields"]]
        writer = csv.writer(output)
        writer.writerow(ordered)
        writer.writerow([csv_text(values.get(field)) for field in ordered])
        return StreamingResponse(
            iter([output.getvalue()]), media_type="text/csv", headers=headers
        )

    @api.get("/evaluations/datasets")
    def datasets():
        return [{"id": DATASET, "count": len(cases()), "categories": list(TEMPLATES)}]

    @api.post("/evaluations/run", status_code=201)
    def evaluate(body: EvaluationInput):
        if not JOB_LIMIT.acquire(blocking=False):
            raise HTTPException(429, "Extraction slots are busy")
        try:
            result = evaluation(body.method, body.provider, body.category)
        finally:
            JOB_LIMIT.release()
        details = result.pop("details")
        with transaction(bind) as session:
            row = EvaluationRun(
                dataset=DATASET,
                method=body.method,
                provider=result["provider"],
                metrics=result,
                schemas={
                    k: spec.model_dump(mode="json")
                    for k, spec in TEMPLATES.items()
                    if body.category is None or k == body.category
                },
            )
            session.add(row)
            session.flush()
            session.add_all(
                EvaluationResult(run_id=row.id, case_id=case["case_id"], detail=case)
                for case in details
            )
            return {"id": row.id, **result, "details": details}

    @api.get("/evaluations/{key}")
    def get_evaluation(key: str):
        with transaction(bind) as session:
            row = required(session, EvaluationRun, key)
            details = session.scalars(
                select(EvaluationResult)
                .where(EvaluationResult.run_id == key)
                .order_by(EvaluationResult.case_id)
            )
            return {
                "id": row.id,
                **row.metrics,
                "details": [entry.detail for entry in details],
            }

    app.include_router(api)
    if os.getenv("EXTRACTAI_SERVE_FRONTEND") == "1":
        dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
        app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")
    return app


app = create_app()
