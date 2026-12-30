import asyncio

from support import ApiTest


def example():
    return {
        "worlds": [{"id": "origin", "name": "雾中岛", "slug": "mist"}],
        "documents": [
            {
                "id": "d",
                "world_id": "origin",
                "title": "初航",
                "content": "航行记录",
                "url": "https://example.org/isle",
                "meta": {"mapped_entity_ids": ["p"]},
            }
        ],
        "entities": [
            {
                "id": "p",
                "world_id": "origin",
                "name": "黎明",
                "entity_type": "character",
                "tags": ["航行"],
                "summary": "新介绍",
                "source_document_id": "d",
                "faction_id": "f",
                "meta": {"stories": [{"document_id": "d"}], "profile": {"co_entities": [{"id": "f"}]}},
            },
            {"id": "f", "world_id": "origin", "name": "白帆", "entity_type": "faction"},
        ],
        "events": [{"id": "e", "world_id": "origin", "title": "离港", "date": "1888", "entity_ids": ["p", "f"]}],
        "relations": [{"id": "r", "world_id": "origin", "source_id": "p", "target_id": "f", "relation_type": "member"}],
    }


class TransferTests(ApiTest):
    async def asyncSetUp(self):
        await super().asyncSetUp()
        self.payload = {"world_id": self.world, "archive": example(), "strategy": "merge"}

    async def commit(self, **options):
        data = {**self.payload, **options}
        preview = await self.post("imports/preview", **data)
        return await self.post("imports/commit", **data, token=preview["token"])

    async def test_preview_remaps_and_exact_rollback(self):
        local = await self.add_person(summary="保留手稿", tags=["原有"])
        original = await self.get("export", world_id=self.world)
        report = await self.post("imports/preview", **self.payload)
        self.assertEqual(report["counts"]["entities"], {"updated": 1, "created": 1, "skipped": 0})
        self.assertEqual(original, await self.get("export", world_id=self.world))
        self.assertEqual(await self.get("imports", world_id=self.world), [])
        new = await self.post("imports/commit", token=report["token"], **self.payload)
        restored = await self.get("export", world_id=self.world)
        (doc,) = restored["documents"]
        person = next(row for row in restored["entities"] if row["id"] == local)
        self.assertEqual(person["tags"], ["原有", "航行"])
        self.assertEqual(person["summary"], "保留手稿")
        self.assertEqual(person["source_document_id"], doc["id"])
        self.assertEqual(person["meta"]["stories"][0]["document_id"], doc["id"])
        self.assertEqual(doc["meta"]["mapped_entity_ids"], [local])
        self.assertEqual(person["meta"]["profile"]["co_entities"][0]["id"], person["faction_id"])
        self.assertEqual(restored["events"][0]["entity_ids"], [local, person["faction_id"]])
        self.assertEqual(restored["relations"][0]["source_id"], local)
        self.assertEqual(restored["relations"][0]["target_id"], person["faction_id"])
        self.assertEqual(restored["events"][0]["date_order"], 18880000)
        self.assertIsNone((await self.commit())["batch_id"])
        path = f"imports/{new['batch_id']}/rollback"
        response = await self.client.post(path, params={"world_id": self.world})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(original, await self.get("export", world_id=self.world))
        self.assertEqual((await self.client.post(path, params={"world_id": self.world})).status_code, 409)
        self.assertTrue((await self.get("imports", world_id=self.world))[0]["rolled_back"])

    async def test_stale_preview_and_rollback_are_rejected(self):
        report = await self.post("imports/preview", **self.payload)
        await self.add_person("围观者")
        stale = await self.client.post("imports/commit", json={**self.payload, "token": report["token"]})
        self.assertEqual(stale.status_code, 409)
        self.assertEqual(len(await self.get("entities")), 1)
        commit = await self.commit()
        world = await self.add_world()
        path = f"imports/{commit['batch_id']}/rollback"
        self.assertEqual((await self.client.post(path, params={"world_id": world})).status_code, 404)
        await self.add_person("新来者")
        self.assertEqual((await self.client.post(path, params={"world_id": self.world})).status_code, 409)
        self.assertEqual(len(await self.get("entities")), 4)

    async def test_multiple_world_export_and_legacy_import(self):
        await self.add_person(summary="本地设定")
        await self.commit(strategy="skip")
        self.assertEqual((await self.get("entities", type="character"))[0]["summary"], "本地设定")
        await self.commit(strategy="overwrite", include_world=True)
        self.assertEqual((await self.get("entities", type="character"))[0]["summary"], "新介绍")
        self.assertEqual((await self.get(f"worlds/{self.world}"))["slug"], "default")
        self.assertEqual((await self.get(f"worlds/{self.world}"))["name"], "雾中岛")
        other = await self.add_world()
        archive = await self.get("export")
        self.assertNotIn("imports", archive)
        report = await self.commit(world_id=other, archive=archive, source_world_id=self.world)
        self.assertEqual(report["counts"]["entities"]["created"], 2)
        self.assertEqual(len(await self.get("entities", world_id=other)), 2)
        self.assertNotEqual(
            (await self.get("events", world_id=other))[0]["entity_ids"],
            (await self.get("events", world_id=self.world))[0]["entity_ids"],
        )

    async def test_reject_dangling_malformed_and_duplicate_rows(self):
        for kind, key, value in [
            ("entities", "faction_id", "p"),
            ("relations", "target_id", "p"),
            ("events", "entity_ids", ["absent"]),
            ("events", "meta", {"time_review": {"anchor_id": [], "status": "confirmed"}}),
            ("documents", "url", "javascript:x"),
            ("entities", "world_id", "absent"),
            ("entities", "id", "f"),
        ]:
            bad = example()
            bad[kind][0][key] = value
            res = await self.client.post("imports/preview", json={**self.payload, "archive": bad})
            self.assertEqual(res.status_code, 422, (kind, key, res.text))
        self.assertEqual(await self.get("entities"), [])

    async def test_portable_timestamps_and_undo_chain(self):
        archive = example()
        archive["entities"][0].update(created_at="2011-01-01T08:00:00+08:00", updated_at="2014-02-02T09:00:00+08:00")
        first = await self.commit(archive=archive)
        base = await self.get("export")
        row = next(e for e in base["entities"] if e["name"] == "黎明")
        self.assertTrue(row["created_at"].startswith("2011-01-01T00:00:00"))
        self.assertTrue(row["updated_at"].startswith("2014-02-02T01:00:00"))
        archive["entities"][0]["summary"] = "重新修订"
        second = await self.commit(archive=archive, strategy="overwrite")
        batches = await self.get("imports", world_id=self.world)
        self.assertEqual([b["id"] for b in batches], [second["batch_id"], first["batch_id"]])
        await self.post(f"imports/{second['batch_id']}/rollback?world_id={self.world}")
        self.assertEqual(base, await self.get("export"))
        await self.post(f"imports/{first['batch_id']}/rollback?world_id={self.world}")
        self.assertEqual(await self.get("entities"), [])

    async def test_corresponding_documents_can_swap_urls_and_undo(self):
        for name in ["east", "west"]:
            await self.post(
                "documents", world_id=self.world, title=name, url="https://example.org/" + name, content=name
            )
        old = await self.get("export", world_id=self.world)
        swapped = await self.get("export", world_id=self.world)
        d1, d2 = swapped["documents"]
        d1["url"], d2["url"] = d2["url"], d1["url"]
        batch = await self.commit(archive=swapped, strategy="overwrite")
        saved = await self.get("export", world_id=self.world)
        self.assertEqual(
            [(d["id"], d["url"]) for d in saved["documents"]], [(d["id"], d["url"]) for d in swapped["documents"]]
        )
        await self.post(f"imports/{batch['batch_id']}/rollback?world_id={self.world}")
        self.assertEqual(old, await self.get("export", world_id=self.world))


class ConcurrentTransferTests(ApiTest):
    # Two different SQLite connections are necessary to test the write lock.
    file_backed = True

    async def test_exactly_one_client_can_commit_the_same_preview(self):
        body = {"world_id": self.world, "archive": example(), "strategy": "merge"}
        report = await self.post("imports/preview", **body)
        body["token"] = report["token"]
        results = await asyncio.gather(*(self.client.post("imports/commit", json=body) for _ in range(2)))
        self.assertEqual(sorted(result.status_code for result in results), [200, 409])
        (batch,) = await self.get("imports", world_id=self.world)
        self.assertEqual(len(await self.get("entities")), 2)
        self.assertEqual(len(await self.get("documents")), 1)
        path = f"imports/{batch['id']}/rollback"
        responses = await asyncio.gather(*(self.client.post(path, params={"world_id": self.world}) for _ in range(2)))
        self.assertEqual(sorted(result.status_code for result in responses), [200, 409])
        self.assertFalse(await self.get("entities"))
        self.assertFalse(await self.get("documents"))
