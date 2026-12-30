from io import BytesIO
from zipfile import ZipFile

from bs4 import BeautifulSoup
from support import ApiTest

from app.models import Relation


class WikiAndLintTests(ApiTest):
    async def test_wiki_is_linked_scoped_and_has_no_raw_sources(self):
        other = await self.add_world()
        await self.add_person("PrivateWorld", world_id=other)
        doc = await self.post(
            "documents", title="旧档案", world_id=self.world, content="PrivateSourceBody", url="https://example.org/"
        )
        who = await self.add_person(
            "../../<script>alert(1)</script>",
            source_document_id=doc["id"],
            meta={"character": {"role": "医生"}, "profile": {"evidence": ["PrivateEvidence"]}},
        )
        friend = await self.add_person("同伴")
        await self.post("relations", source_id=who, target_id=friend, relation_type="ally")
        await self.post("events", title="入队", date="998", entity_ids=[who], source_text="SecretText")
        export = await self.client.get("export/wiki", params={"world_id": self.world})
        self.assertEqual(export.headers["content-type"], "application/zip")
        with ZipFile(BytesIO(export.content)) as site:
            self.assertIn("index.html", site.namelist())
            self.assertFalse(any("/" in name or ".." in name for name in site.namelist()))
            text = "".join(site.read(name).decode() for name in site.namelist())
            self.assertIn("医生", text)
            self.assertIn("入队", text)
            self.assertIn("同盟", text)
            self.assertIn("旧档案", text)
            self.assertIn("&lt;script&gt;", text)
            for secret in ("PrivateWorld", "PrivateSourceBody", "SecretText", "PrivateEvidence", "<script>alert"):
                self.assertNotIn(secret, text)
            for path in site.namelist():
                if not path.endswith(".html"):
                    continue
                html = BeautifulSoup(site.read(path).decode(), "html.parser")
                for a in html.select("[href], [src]"):
                    target = a.get("href") or a.get("src")
                    if not target.startswith("https://"):
                        file, _, anchor = target.partition("#")
                        self.assertIn(file, site.namelist())
                        if anchor:
                            self.assertIn(f'id="{anchor}"', site.read(file).decode())

    async def test_lint_reconciliation_and_multi_actor_death(self):
        actor = await self.add_person("林清")
        witness = await self.add_person("周泽")
        org = await self.add_person("海港", entity_type="location")
        await self.post("events", title="林清阵亡", date="2024年1月", entity_ids=[actor, witness, org])
        await self.post("events", title="船队启航", date="2024-02", entity_ids=[actor, witness, org])
        (issue,) = (await self.post("linter/run"))["issues"]
        self.assertEqual(issue["entity1_id"], actor)
        self.assertEqual((await self.post("linter/run"))["issues"][0]["id"], issue["id"])
        path = f"linter/issues/{issue['id']}"
        await self.client.patch(path, json={"resolved": True})
        self.assertFalse((await self.post("linter/run"))["issues"])
        self.assertEqual(len(await self.get("linter/issues", resolved=True)), 1)
        await self.client.patch(path, json={"resolved": False})
        self.assertEqual((await self.post("linter/run"))["summary"]["error"], 1)
        await self.client.delete(f"entities/{actor}")
        self.assertFalse(await self.get("linter/issues"))

    async def test_corrupted_legacy_relation_is_reported_without_disclosing_other_world(self):
        owner = await self.add_person("领航员")
        other = await self.add_world()
        stranger = await self.add_person("另一世界的姓名", world_id=other)
        async with self.sessions.begin() as db:
            db.add(Relation(source_id=owner, target_id=stranger, relation_type="other", world_id=self.world))
        result = await self.post(f"linter/run?world_id={self.world}")
        self.assertEqual(result["issues"][0]["issue_type"], "cross_world_relation")
        self.assertNotIn("另一世界的姓名", str(result))
        self.assertNotIn(stranger, str(result))
        self.assertFalse(await self.get("linter/issues", world_id=other))
