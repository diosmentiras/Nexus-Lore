from support import ApiTest

from app.services.chronology import offset_in, parse_date, shift


class WorkspaceTests(ApiTest):
    async def test_isolation_filters_and_removal(self):
        world = await self.add_world()
        doc = await self.post(
            "documents", title="序章", content="草稿", url="https://example.org/intro", world_id=world
        )
        faction = await self.add_person("灯塔", entity_type="faction", world_id=world)
        person = await self.add_person(
            world_id=world, faction_id=faction, tags=["a%b", "海上"], source_document_id=doc["id"]
        )
        event = await self.post(
            "events", world_id=world, title="初遇", date="1912年", entity_ids=[person, faction], tags=["风"]
        )
        other = await self.add_person()
        self.assertEqual(len(await self.get("entities")), 1)
        self.assertEqual(len(await self.get("entities", world_id=world, tag="a%b")), 1)
        self.assertEqual(len(await self.get("entities", world_id=world, tag="海")), 0)
        self.assertEqual(len(await self.get("events", world_id=world, entity_id=person, tag="风")), 1)
        graph = await self.get("relations/graph", world_id=world, include_documents=True)
        self.assertEqual({link["relation_type"] for link in graph["links"]}, {"member", "appears_in"})
        self.assertEqual(len(await self.get("entities/catalog", world_id=world)), 2)
        self.assertEqual(len(await self.get("documents/choices", world_id=world)), 1)
        self.assertEqual(len((await self.get("dashboard/overview"))["world_summaries"]), 2)
        for path in [f"entities/{person}", f"documents/{doc['id']}", f"events/{event['id']}"]:
            self.assertEqual((await self.client.get(path, params={"world_id": self.world})).status_code, 404)
            self.assertEqual((await self.client.delete(path, params={"world_id": self.world})).status_code, 404)
        for path, body in [
            ("entities", {"name": "新", "entity_type": "character", "faction_id": faction}),
            ("entities", {"name": "新", "entity_type": "character", "source_document_id": doc["id"]}),
            ("events", {"title": "新", "date": "3", "entity_ids": [person]}),
            ("relations", {"source_id": person, "target_id": faction, "relation_type": "other"}),
            ("relations", {"source_id": other, "target_id": person, "relation_type": "other"}),
        ]:
            result = await self.client.post(path, json={**body, "world_id": self.world})
            self.assertIn(result.status_code, (404, 422))
        self.assertEqual(
            (await self.client.patch(f"entities/{person}", json={"world_id": self.world})).status_code, 404
        )
        self.assertEqual((await self.client.patch(f"entities/{person}", json={"name": " "})).status_code, 422)
        self.assertEqual((await self.client.patch(f"entities/{person}", json={"tags": None})).status_code, 422)
        relation = await self.post(
            "relations", source_id=person, target_id=faction, relation_type="other", world_id=world
        )
        edited = await self.client.patch(f"relations/{relation['id']}", json={"label": "家人"})
        self.assertEqual(edited.json()["label"], "家人")
        self.assertEqual((await self.client.delete(f"entities/{faction}")).status_code, 204)
        self.assertEqual(await self.get("relations", world_id=world), [])
        self.assertIsNone((await self.get(f"entities/{person}"))["faction_id"])
        self.assertEqual((await self.get(f"events/{event['id']}"))["entity_ids"], [person])
        self.assertEqual((await self.client.delete(f"worlds/{world}")).status_code, 204)
        self.assertEqual((await self.client.get(f"entities/{person}")).status_code, 404)
        self.assertEqual((await self.client.get(f"entities/{other}")).status_code, 200)
        self.assertEqual((await self.client.delete(f"worlds/{self.world}")).status_code, 400)

    async def test_edit_source_and_conflict(self):
        data = {
            "title": "序章",
            "world_id": self.world,
            "url": "https://example.org/chapter",
            "content": "旧内容",
            "status": "analyzed",
        }
        doc = await self.post("documents", **data)
        self.assertEqual((await self.client.post("documents", json=data)).status_code, 409)
        result = await self.client.patch(f"documents/{doc['id']}", json={"content": "修改了"})
        self.assertEqual(result.json()["status"], "imported")
        self.assertNotEqual(doc["content_hash"], result.json()["content_hash"])
        self.assertEqual((await self.client.post("documents", json={**data, "url": "javascript:x"})).status_code, 422)
        self.assertEqual((await self.get("documents/catalog", world_id=self.world))["total"], 1)

    async def test_calendar_order_and_review(self):
        first = await self.post("events", title="集结", date="998年")
        later = await self.post("events", title="出海", date="集结三年后", date_context="原文时间")
        await self.post("events", title="归来", date="1002-02-05")
        self.assertEqual([item["title"] for item in await self.get("events")], ["集结", "归来", "出海"])
        self.assertEqual(len(await self.get("events", date_from="1002", date_to="1002")), 1)
        params = {"world_id": self.world}
        (item,) = await self.get("events/review", **params)
        self.assertEqual(item["suggested_date"], "1001")
        self.assertEqual((await self.get(f"events/{later['id']}"))["date_order"], 0)
        path = f"events/{later['id']}/review"
        confirm = {"action": "confirm", "anchor_id": first["id"], "revision": item["revision"]}
        response = await self.client.patch(path, params=params, json=confirm)
        self.assertEqual(response.json()["date_order"], 10010000)
        self.assertEqual((await self.client.patch(path, params=params, json=confirm)).status_code, 409)
        self.assertEqual([item["title"] for item in await self.get("events")], ["集结", "出海", "归来"])
        await self.client.patch(f"events/{first['id']}", json={"date": "997"})
        (stale,) = await self.get("events/review", **params)
        self.assertEqual(stale["status"], "stale")
        opened = await self.client.patch(path, params=params, json={"action": "reopen", "revision": stale["revision"]})
        self.assertEqual(opened.json()["date"], "集结三年后")
        self.assertEqual(opened.json()["date_context"], "原文时间")
        (pending,) = await self.get("events/review", **params)
        self.assertEqual(pending["suggested_date"], "1000")
        await self.client.patch(path, params=params, json={"action": "dismiss", "revision": pending["revision"]})
        self.assertEqual((await self.get("events/review", **params))[0]["status"], "dismissed")

    def test_dates_have_precision(self):
        self.assertEqual(parse_date("公元前 1200 年").year, -1200)
        self.assertEqual(shift(parse_date("2024年2月29日"), offset_in("一年后")).label, "2025-02-28")
        self.assertEqual(shift(parse_date("2024-01"), offset_in("三个月前")).label, "2023-10")
        self.assertEqual(shift(parse_date("2024-02-28"), offset_in("次日")).label, "2024-02-29")
        self.assertIsNone(shift(parse_date("2024"), offset_in("两周后")))
        self.assertIsNone(parse_date("2023-02-29"))
        self.assertIsNone(parse_date("三年后"))

    async def test_anchor_chain_requires_review_and_refuses_cycles(self):
        params = {"world_id": self.world}
        start = await self.post("events", title="启航", date="1888")
        middle = await self.post("events", title="返港", date="启航三年后")
        end = await self.post("events", title="建城", date="返港次年")

        async def confirm(item, anchor):
            queue = await self.get("events/review", **params)
            row = next(e for e in queue if e["id"] == item["id"])
            return await self.client.patch(
                f"events/{item['id']}/review",
                params=params,
                json={"action": "confirm", "revision": row["revision"], "anchor_id": anchor["id"]},
            )

        self.assertEqual((await confirm(middle, start)).json()["date"], "1891")
        self.assertEqual((await confirm(end, middle)).json()["date"], "1892")
        self.assertEqual((await confirm(middle, end)).status_code, 422)
        await self.client.patch(f"events/{start['id']}", json={"date": "1889"})
        queue = await self.get("events/review", **params)
        self.assertEqual([row["status"] for row in queue], ["stale", "stale"])
        self.assertEqual((await confirm(end, middle)).status_code, 422)
        self.assertEqual((await confirm(middle, start)).json()["date"], "1892")
        self.assertEqual((await confirm(end, middle)).json()["date"], "1893")
        self.assertIsNone(offset_in("1888年之前"))
        self.assertEqual(offset_in("100年后"), (100, "年"))

    async def test_dashboard_counts_faction_links_once(self):
        faction = await self.add_person("白帆", entity_type="faction")
        actor = await self.add_person("领航员", faction_id=faction)

        async def counts():
            stats = await self.get("dashboard", world_id=self.world)
            return stats["relations"], stats["implied_memberships"]

        self.assertEqual(await counts(), (0, 1))
        await self.post("relations", source_id=actor, target_id=faction, relation_type="member")
        self.assertEqual(await counts(), (1, 0))
        self.assertEqual((await self.get("dashboard", world_id=await self.add_world()))["implied_memberships"], 0)

    async def test_catalog_literal_body_search_scoping_and_excerpts(self):
        story = "前言" * 500 + "潮汐 100%_x[1] 然后回航" + "后记" * 500
        target = await self.post("documents", world_id=self.world, title="手稿", content=story)
        await self.post("documents", world_id=self.world, title="占位", status="missing", content=story)
        await self.post("documents", world_id=self.world, title="近似", content="潮汐 100aaax[1] 然后回航")
        await self.post("documents", world_id=await self.add_world(), title="外部", content=story)
        query = {"world_id": self.world, "search": "100%_X[1]"}
        self.assertEqual((await self.get("documents/catalog", **query))["items"], [])
        (item,) = (await self.get("documents/catalog", **query, search_content=True))["items"]
        self.assertEqual(item["id"], target["id"])
        self.assertIn("潮汐 100%_x[1]", item["match_excerpt"])
        self.assertLess(len(item["match_excerpt"]), 100)
        self.assertNotIn("content", item)
        self.assertEqual(
            (await self.get("documents/catalog", world_id=self.world, search_content=True, search="回航", page_size=1))[
                "total"
            ],
            2,
        )
        by_title = await self.get("documents/catalog", world_id=self.world, search_content=True, search="占位")
        self.assertIsNone(by_title["items"][0]["match_excerpt"])
