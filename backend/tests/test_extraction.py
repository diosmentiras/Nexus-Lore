import asyncio
import json
from unittest.mock import patch

import httpx
from support import ApiTest

from app.api.extract import jobs
from app.services.ai_service import AiService, ProviderError, ai_service, decode_stream, parse_result
from app.services.extraction_service import chunks

STORY = "1888年，黎明加入灯塔。三年后她出海。"
FACTS = {
    "entities": [
        {
            "name": "黎明",
            "entity_type": "character",
            "faction": "灯塔",
            "summary": "新介绍",
            "tags": ["航行"],
            "relations": [{"target": "灯塔", "relation_type": "member", "label": "领航员"}],
        },
        {"name": "灯塔", "entity_type": "faction"},
    ],
    "events": [
        {"title": "加入灯塔", "date": "1888 年", "entities": ["黎明", "灯塔"]},
        {"title": "出海", "date": "三年后", "date_context": "加入灯塔", "entities": ["黎明"]},
    ],
}


async def lines(*pieces):
    for piece in pieces:
        yield piece


async def provider(text, types):
    raw = json.dumps(FACTS, ensure_ascii=False)
    for i in range(0, len(raw), 23):
        yield raw[i : i + 23]


def frames(response):
    items = []
    for item in response.text.strip().split("\n\n"):
        if not item.startswith("event:"):
            continue
        event, data = item.split("\n")
        items.append((event[7:], json.loads(data[6:])))
    return items


class ExtractionTests(ApiTest):
    async def test_real_wire_formats_do_not_expose_thinking(self):
        ollama = lines('{"message":{"thinking":"hidden","content":"abc"}}', '{"done":true,"message":{"content":"def"}}')
        self.assertEqual([token async for token in decode_stream(ollama, True)], ["abc", "def"])
        openai = lines(
            ": ping",
            'data: {"choices":[{"delta":{"reasoning_content":"hidden"}}]}',
            'data: {"choices":[{"delta":{"content":"甲"}}]}',
            "",
            "data: [DONE]",
        )
        self.assertEqual([token async for token in decode_stream(openai, False)], ["甲"])
        with self.assertRaises(ProviderError):
            _ = [token async for token in decode_stream(lines('{"message":{"content":"partial"}}'), True)]
        with self.assertRaises(ProviderError):
            parse_result("{invalid}")
        with self.assertRaises(ProviderError):
            parse_result("{}")
        self.assertEqual(parse_result('```json\n{"events":[]}\n```')["entities"], [])
        self.assertEqual("".join(chunks(STORY * 400)), STORY * 400)
        service = AiService()
        service.provider, service.api_key = "openai", None
        self.assertFalse((await service.test_connection())["ok"])

    async def test_preview_no_write_then_merge_idempotent_and_reversible(self):
        person = await self.add_person(summary="作者原稿")
        body = {"world_id": self.world, "text": STORY}
        original = await self.get("export", world_id=self.world)
        with patch.object(ai_service, "stream_tokens", provider):
            response = await self.client.post("extract/stream", json=body)
        self.assertTrue(response.headers["content-type"].startswith("text/event-stream"))
        packets = frames(response)
        self.assertEqual([packets[0][0], packets[1][0], packets[-1][0]], ["start", "chunk", "preview"])
        self.assertGreater(len([key for key, _ in packets if key == "token"]), 5)
        self.assertEqual(original, await self.get("export", world_id=self.world))
        self.assertFalse(jobs)
        request = {**body, "result": packets[-1][1], "source_title": "新航路"}
        result = await self.post("extract/commit", **request)
        self.assertTrue(result["batch_id"])
        self.assertEqual(result["events"][1]["entity_ids"], [person])
        self.assertEqual((await self.get("documents"))[0]["status"], "analyzed")
        self.assertEqual((await self.get("events/review", world_id=self.world))[0]["suggested_date"], "1891")
        self.assertEqual((await self.get(f"entities/{person}"))["summary"], "作者原稿")
        self.assertFalse((await self.get(f"entities/{person}"))["extracted_by_ai"])
        self.assertIsNone((await self.post("extract/commit", **request))["batch_id"])
        self.assertEqual(len(await self.get("events")), 2)
        self.assertEqual(len(await self.get("relations")), 1)
        self.assertEqual(len(await self.get("entities")), 2)
        self.assertEqual(len(await self.get("documents")), 1)
        response = await self.client.post(f"imports/{result['batch_id']}/rollback", params={"world_id": self.world})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(original, await self.get("export", world_id=self.world))

    async def test_cancel_interrupts_a_stalled_provider(self):
        waiting = asyncio.Event()
        closed = asyncio.Event()

        async def stalled(*args):
            try:
                yield "{"
                waiting.set()
                await asyncio.Event().wait()
            finally:
                closed.set()

        with patch.object(ai_service, "stream_tokens", stalled):
            response = asyncio.create_task(
                self.client.post("extract/stream", json={"world_id": self.world, "text": STORY})
            )
            await asyncio.wait_for(waiting.wait(), timeout=5)
            (task_id,) = jobs
            path = f"extract/tasks/{task_id}"
            self.assertEqual((await self.client.delete(path, params={"world_id": "other"})).status_code, 404)
            self.assertEqual((await self.client.delete(path, params={"world_id": self.world})).status_code, 204)
            packets = frames(await asyncio.wait_for(response, timeout=5))
        self.assertEqual(packets[-1][0], "cancelled")
        self.assertTrue(closed.is_set())
        self.assertFalse(jobs)
        self.assertFalse(await self.get("documents"))
        self.assertFalse(await self.get("entities"))

    async def test_errors_stale_sources_and_selection(self):
        document = await self.post("documents", title="草稿", world_id=self.world, content=STORY)
        body = {"world_id": self.world, "text": STORY, "source_document_id": document["id"]}
        with patch.object(ai_service, "stream_tokens", lambda *_: lines("bad json")):
            failure = frames(await self.client.post("extract/stream", json=body))
            self.assertEqual(failure[-1][0], "error")
            legacy = await self.client.post(f"documents/{document['id']}/analyze")
            self.assertEqual(legacy.status_code, 502)
        self.assertEqual((await self.get("documents"))[0]["status"], "imported")
        with patch.object(ai_service, "stream_tokens", provider):
            selected = frames(await self.client.post("extract/stream", json={**body, "types": ["character"]}))[-1][1]
            self.assertEqual(len(selected["entities"]), 1)
            self.assertEqual(selected["events"], [])
            self.assertEqual(
                (
                    await self.client.post("extract/stream", json={**body, "world_id": await self.add_world()})
                ).status_code,
                404,
            )
            await self.client.patch(f"documents/{document['id']}", json={"content": "已修改"})
            stale = await self.client.post("extract/commit", json={**body, "result": selected})
            self.assertEqual(stale.status_code, 409)
            self.assertFalse(await self.get("entities"))
            legacy = await self.post(f"documents/{document['id']}/analyze")
            self.assertEqual(len(legacy["events"]), 2)
            self.assertEqual((await self.get("documents"))[0]["status"], "analyzed")

    async def test_confirmed_time_survives_repeated_extraction_and_additional_sources(self):
        payload = {"world_id": self.world, "text": STORY}
        with patch.object(ai_service, "stream_tokens", provider):
            initial = await self.post("extract", **payload)
            (entry,) = await self.get("events/review", world_id=self.world)
            response = await self.client.patch(
                f"events/{entry['id']}/review",
                params={"world_id": self.world},
                json={"revision": entry["revision"], "action": "confirm", "anchor_id": entry["anchor_id"]},
            )
            self.assertEqual(response.json()["date"], "1891")
            backup = await self.get("export")
            self.assertIsNone((await self.post("extract", **payload))["batch_id"])
            self.assertEqual(backup, await self.get("export"))
            next_source = await self.post("extract", world_id=self.world, text="第二段" + STORY)
        for source in (initial, next_source):
            rows = await self.get(
                "entities/catalog", world_id=self.world, source_document_id=source["source_document_id"]
            )
            self.assertEqual({row["name"] for row in rows}, {"灯塔", "黎明"})
            self.assertTrue(all("meta" not in row for row in rows))
        graph = await self.get("relations/graph", world_id=self.world, include_documents=True)
        self.assertEqual(len([edge for edge in graph["links"] if edge["relation_type"] == "appears_in"]), 4)
        memberships = [edge for edge in graph["links"] if edge["relation_type"] == "member"]
        self.assertEqual(memberships[0]["relation_id"], (await self.get("relations"))[0]["id"])

    async def test_compatible_http_adapters(self):
        async_client = httpx.AsyncClient
        for vendor in ("openai", "deepseek"):
            service = AiService()
            service.provider, service.api_key, service.model = vendor, "fixture-only", "demo"
            service.endpoint = "https://example.invalid/v1"

            def handler(request):
                self.assertEqual(request.headers.get("Authorization"), "Bearer fixture-only")
                if request.url.path.endswith("/models"):
                    return httpx.Response(200, json={"data": [{"id": "demo"}]})
                self.assertEqual(request.url.path, "/v1/chat/completions")
                data = json.loads(request.content)
                self.assertIs(data["stream"], True)
                self.assertEqual(data["model"], "demo")
                self.assertEqual(data["response_format"], {"type": "json_object"})
                delta = {"choices": [{"delta": {"content": json.dumps(FACTS)}}]}
                return httpx.Response(200, text=f"data: {json.dumps(delta)}\n\ndata: [DONE]\n\n")

            def mock_client(**kwargs):
                return async_client(transport=httpx.MockTransport(handler), **kwargs)

            with patch("app.services.ai_service.httpx.AsyncClient", mock_client):
                self.assertTrue((await service.test_connection())["model_available"])
                self.assertEqual(await service.extract_lore(STORY, ["character", "event"]), FACTS)
        service.provider = "ollama"
        async with service._client(10) as client:
            self.assertNotIn("Authorization", client.headers)

    async def test_character_traits_and_verbatim_evidence(self):
        person = await self.add_person(meta={"character": {"role": "手写身份"}})
        story = "领航员黎明自称小黎，为了寻家登上甲板。"
        sample = {
            "entities": [
                {
                    "name": "黎明",
                    "entity_type": "character",
                    "character": {
                        "role": "领航员",
                        "aliases": ["小黎"],
                        "motivation": "寻家",
                        "voice": None,
                        "other": "skip",
                    },
                    "source_text": "领航员黎明自称小黎",
                },
                {"name": "登上甲板", "entity_type": "event"},
            ],
            "events": [{"title": "登上甲板", "date": "次日", "entities": ["黎明"], "source_text": "原文没有这句话"}],
        }
        with patch.object(ai_service, "stream_tokens", lambda *_: lines(json.dumps(sample))):
            response = await self.post("extract", world_id=self.world, text=story)
        self.assertEqual(len(response["entities"]), 1)
        self.assertIsNone(response["events"][0]["source_text"])
        saved = await self.get(f"entities/{person}", world_id=self.world)
        self.assertEqual(saved["meta"]["character"], {"aliases": "小黎", "role": "手写身份", "motivation": "寻家"})
        self.assertEqual(saved["source_text"], "领航员黎明自称小黎")
        self.assertEqual(saved["source_document_id"], response["source_document_id"])
        sample["entities"] = sample["entities"][:1]
        sample["entities"][0]["source_text"] = "她找到了船票"
        with patch.object(ai_service, "stream_tokens", lambda *_: lines(json.dumps(sample))):
            extra = await self.post("extract", world_id=self.world, text="黎明没有离开。她找到了船票。")
        saved = await self.get(f"entities/{person}", world_id=self.world)
        self.assertEqual(saved["meta"]["profile"]["evidence"][0]["document_id"], extra["source_document_id"])
        self.assertEqual(saved["meta"]["profile"]["evidence"][0]["excerpt"], "她找到了船票")
        self.assertEqual(saved["source_text"], "领航员黎明自称小黎")
