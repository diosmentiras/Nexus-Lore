"""Generate a static, relative-link wiki from one world. Never serialize raw ORM records."""

from collections import defaultdict
from html import escape
from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from app.services.chronology import calendar_sort_key
from app.services.records import document_ids, public_url

ASSETS = Path(__file__).with_name("wiki_assets")
TYPES = {
    "character": "人物",
    "faction": "势力",
    "location": "地点",
    "item": "物品",
    "event": "事件",
    "containment": "异常",
    "world": "世界档案",
}
RELATIONS = {
    "ally": "同盟",
    "hostile": "敌对",
    "neutral": "中立",
    "member": "隶属",
    "owns": "拥有",
    "located_at": "位于",
    "other": "关联",
}
PROFILE = {
    "aliases": "别名",
    "role": "身份",
    "appearance": "外貌",
    "personality": "性格",
    "motivation": "动机",
    "conflict": "内在冲突",
    "abilities": "能力与局限",
    "voice": "说话方式",
    "arc": "人物弧光",
}


def e(value) -> str:
    return escape(str(value)) if value is not None else ""


def link(href: str, title) -> str:
    return f'<a href="{e(href)}" rel="noreferrer">{e(title)}</a>'


def badges(values) -> str:
    return "".join(f'<span class="tag">{e(value)}</span>' for value in values)


def section(title, body):
    return f"<section><h2>{e(title)}</h2>{body}</section>" if body else ""


def search_field(placeholder: str):
    return f'<input hidden type="search" placeholder="{e(placeholder)}" aria-label="{e(placeholder)}"><p id="empty" hidden>没有匹配的记录</p>'


def page(name: str, title: str, body: str) -> str:
    nav = "".join(
        link(path, text)
        for path, text in (
            ("index.html", "设定索引"),
            ("chronicle.html", "时间线"),
            ("relations.html", "关系"),
            ("sources.html", "来源"),
        )
    )
    return f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'self'; script-src 'self'; base-uri 'none'; form-action 'none'">
<title>{e(title)} · {e(name)}</title><link rel="stylesheet" href="style.css"><script defer src="filter.js"></script></head>
<body><header>{link("index.html", name)}<nav>{nav}</nav></header>
<main><small>NEXUS / LORE</small><h1>{e(title)}</h1>{body}</main>
<footer>由 Nexus-Lore 生成 · {link("index.html", "返回索引")}</footer></body></html>"""


def render_wiki(archive: dict, world_id: str) -> dict[str, str]:
    world = next(row for row in archive["worlds"] if row["id"] == world_id)
    name = world["name"]
    entities = sorted(
        [row for row in archive["entities"] if row["world_id"] == world_id],
        key=lambda row: (row["entity_type"], row["name"], row["id"]),
    )
    docs = {row["id"]: row for row in archive["documents"] if row["world_id"] == world_id}
    events = sorted(
        [row for row in archive["events"] if row["world_id"] == world_id],
        key=lambda row: calendar_sort_key(row["date"], row["date_order"], row.get("created_at"), row["id"]),
    )
    # Generated paths can't be controlled by titles, slugs or imported IDs.
    paths = {item["id"]: f"lore-{i:04}.html" for i, item in enumerate(entities, 1)}
    labels = {item["id"]: link(paths[item["id"]], item["name"]) for item in entities}
    sources = {key: f"source-{i}" for i, key in enumerate(docs, 1)}
    pages = {asset: (ASSETS / asset).read_text(encoding="utf-8") for asset in ("style.css", "filter.js")}
    pages[".nojekyll"] = ""

    def citation(key):
        if key not in sources:
            return ""
        return link(f"sources.html#{sources[key]}", docs[key]["title"])

    def citations(keys):
        return " · ".join(citation(key) for key in dict.fromkeys(keys) if key in sources)

    cards, timeline, bibliography, edges = [], [], [], []
    connections, appearances = defaultdict(list), defaultdict(list)
    for key, doc in docs.items():
        url = public_url(doc.get("url"))
        title = link(url, doc["title"]) if url else e(doc["title"])
        bibliography.append(
            f'<article data-item id="{sources[key]}"><b>{title}</b> {e(doc.get("source_site"))}</article>'
        )

    for index, event in enumerate(events, 1):
        participants = " · ".join(labels[key] for key in event["entity_ids"] if key in labels)
        timeline.append(
            f'<article data-item id="event-{index}"><time>{e(event["date"])}</time>'
            f"<h2>{e(event['title'])}</h2><p>{e(event['description'])}</p>"
            f"<div>{participants}</div>{badges(event['tags'])} {citation(event.get('source_document_id'))}</article>"
        )
        for key in event["entity_ids"]:
            appearances[key].append(
                f"<p>{e(event['date'])} · {link(f'chronicle.html#event-{index}', event['title'])}</p>"
            )

    memberships = set()
    for row in archive["relations"]:
        a, b = row["source_id"], row["target_id"]
        if row["world_id"] != world_id or a not in labels or b not in labels:
            continue
        if row["relation_type"] == "member":
            memberships.add((a, b))
        kind = RELATIONS.get(row["relation_type"], "关联")
        when = (
            f" · {e(row['date_start']) or '…'} – {e(row['date_end']) or '…'}"
            if row["date_start"] or row["date_end"]
            else ""
        )
        note = f" · {e(row['label'])}" if row["label"] else ""
        edge = f"<article data-item>{labels[a]} → {kind} → {labels[b]}{note}{when} {citation(row['source_document_id'])}</article>"
        edges.append(edge)
        connections[a].append(edge)
        connections[b].append(edge)
    for row in entities:
        a, b = row["id"], row.get("faction_id")
        if b in labels and (a, b) not in memberships:
            edge = f"<article data-item>{labels[a]} → 隶属 → {labels[b]}</article>"
            edges.append(edge)
            connections[a].append(edge)
            connections[b].append(edge)

    for row in entities:
        key, meta = row["id"], row["meta"]
        tags = badges(row["tags"])
        kind = TYPES.get(row["entity_type"], "设定")
        summary = f"<p>{e(row['summary'])}</p>" if row["summary"] else ""
        cards.append(f"<article data-item><small>{kind}</small><h2>{labels[key]}</h2>{summary}{tags}</article>")
        profile = meta.get("character")
        fields = "".join(
            f"<dt>{label}</dt><dd>{e(profile[field])}</dd>"
            for field, label in PROFILE.items()
            if isinstance(profile, dict) and isinstance(profile.get(field), str) and profile[field]
        )
        references = sorted(document_ids(row.get("source_document_id"), meta))
        body = f"<div>{kind} · {e(row.get('date'))} {tags}</div>{summary}"
        body += section("人物小传", f"<dl>{fields}</dl>" if fields else "")
        body += section("档案", f"<p>{e(row['background'])}</p>" if row["background"] else "")
        body += section("关联设定", "".join(connections[key]))
        body += section("参与事件", "".join(appearances[key]))
        body += section("资料来源", citations(references))
        pages[paths[key]] = page(name, row["name"], body)

    home = f"<p>{e(world.get('description'))}</p><p>{len(entities)} 项设定 · {len(events)} 个事件 · {len(edges)} 条关系</p>"
    home += search_field("搜索名称、摘要或标签") + '<div class="cards">' + "".join(cards) + "</div>"
    pages["index.html"] = page(name, name, home)
    for path, title, rows in (
        ("chronicle", "时间线", timeline),
        ("relations", "关系", edges),
        ("sources", "来源", bibliography),
    ):
        contents = search_field(f"搜索{title}") + "".join(rows) if rows else "<p>暂无记录</p>"
        pages[f"{path}.html"] = page(name, title, contents)
    return pages


def wiki_zip(archive: dict, world_id: str) -> bytes:
    output = BytesIO()
    with ZipFile(output, "w", compression=ZIP_DEFLATED) as file:
        for path, content in render_wiki(archive, world_id).items():
            file.writestr(path, content)
    return output.getvalue()
