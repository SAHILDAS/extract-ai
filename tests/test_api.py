import asyncio

import httpx
import pymupdf
from alembic import command
from alembic.config import Config

from backend.extractai.api import create_app
from backend.extractai.db import make_engine
from backend.extractai.templates import SAMPLES


def test_end_to_end_workflow(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 'test.sqlite3'}"
    monkeypatch.setenv("EXTRACTAI_DATABASE_URL", url)
    command.upgrade(Config("alembic.ini"), "head")
    engine = make_engine(url)

    async def workflow():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=create_app(engine)),
            base_url="http://test.local",
        ) as client:
            templates = (await client.get("/api/v1/templates")).json()
            assert len(templates) == 3
            spec = {
                "name": "Test schema",
                "fields": [
                    {"name": "full_name", "required": True, "aliases": ["Name"]},
                    {"name": "unknown", "type": "string"},
                ],
            }
            r = await client.post("/api/v1/schemas", json=spec)
            assert r.status_code == 201, r.text
            schema = r.json()
            v1 = schema["latest"]["id"]
            r = await client.post(
                f"/api/v1/schemas/{schema['id']}/versions",
                json=dict(spec, name="Test schema 2"),
            )
            assert r.json()["latest"]["version"] == 2
            assert (
                await client.get(f"/api/v1/schemas/{schema['id']}/versions")
            ).json()[1]["id"] == v1
            with pymupdf.open() as pdf:
                pdf.new_page().insert_text((30, 30), "Name: +Mira Example")
                r = await client.post(
                    "/api/v1/documents",
                    files={"file": ("story.pdf", pdf.tobytes(), "application/pdf")},
                )
            assert r.status_code == 201, r.text
            document = r.json()
            assert document["metadata"]["page_count"] == 1
            base = {
                "document_id": document["id"],
                "version_id": v1,
                "method": "rules",
                "compare_with": "llm",
            }
            r = await client.post("/api/v1/extractions/compare", json=base)
            assert r.status_code == 201, r.text
            job, mock = r.json()
            assert mock["provider"] == "mock" and job["current"]["values"] == {
                "full_name": "+Mira Example"
            }
            assert job["current"]["fields"]["full_name"]["evidence"]["page"] == 1
            assert job["current"]["fields"]["unknown"]["status"] == "missing"
            prefix = f"/api/v1/extractions/{job['id']}"
            r = await client.post(
                f"{prefix}/review",
                json={
                    "action": "correct",
                    "field": "full_name",
                    "revision": 0,
                    "value": "=Mira Example",
                    "reason": "Synthetic review exercise",
                },
            )
            assert r.status_code == 200, r.text
            revised = r.json()
            assert revised["original"]["values"]["full_name"] == "+Mira Example"
            assert revised["current"]["values"]["full_name"] == "=Mira Example"
            stale = await client.post(
                f"{prefix}/review", json={"action": "approve_record", "revision": 0}
            )
            assert stale.status_code == 409
            approved = await client.post(
                f"{prefix}/review", json={"action": "approve_record", "revision": 1}
            )
            assert approved.json()["review_status"] == "approved", approved.text
            audit = (await client.get(f"{prefix}/review-history")).json()
            assert [event["action"] for event in audit] == ["approve_record", "correct"]
            assert (await client.get(f"{prefix}/export")).json()["values"][
                "full_name"
            ] == "=Mira Example"
            assert (
                "'=Mira Example"
                in (await client.get(f"{prefix}/export?format=csv")).text
            )
            assert (
                await client.delete(f"/api/v1/documents/{document['id']}")
            ).status_code == 409
            rerun = await client.post(f"{prefix}/retry", json={})
            assert rerun.status_code == 201 and rerun.json()["parent_id"] == job["id"]
            measured = await client.post(
                "/api/v1/evaluations/run", json={"method": "rules"}
            )
            assert measured.status_code == 201 and measured.json()["count"] >= 20
            evaluation_id = measured.json()["id"]
            assert (
                len(
                    (await client.get(f"/api/v1/evaluations/{evaluation_id}")).json()[
                        "details"
                    ]
                )
                >= 20
            )
            return job["id"]

    job_id = asyncio.run(workflow())
    engine.dispose()

    async def restarted():
        new_engine = make_engine(url)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=create_app(new_engine)),
            base_url="http://test.local",
        ) as client:
            job = (await client.get(f"/api/v1/extractions/{job_id}")).json()
            assert job["review_status"] == "approved"
            assert job["original"]["values"]["full_name"] == "+Mira Example"
            r = await client.post(
                "/api/v1/documents/text", json={"text": SAMPLES["contact"]}
            )
            assert r.status_code == 201
            r = await client.post("/api/v1/documents/text", json={"text": " "})
            assert r.status_code == 422
            r = await client.post(
                "/api/v1/documents/text", content=b"x" * (6 * 1024 * 1024)
            )
            assert r.status_code == 413
        new_engine.dispose()

    asyncio.run(restarted())
