"""Calendar rules for event creation, review, graph filtering and linting.

Labels and sort keys are deliberately separate. A relative label has no calendar
position until an author accepts a suggestion or enters an absolute date.
"""

from __future__ import annotations

import calendar
import hashlib
import json
import re
import unicodedata
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from fastapi import HTTPException

from app.models import Event
from app.schemas import ReviewDecision

_ABSOLUTE = re.compile(
    r"(?P<bc>公元前|前|-)?\s*(?P<year>\d{1,5})\s*"
    r"(?:年|[-/.](?=\d)|$)\s*(?:(?P<month>\d{1,2})(?:月|[-/.](?=\d)|$)"
    r"\s*(?:(?P<day>\d{1,2})[日号]?)?)?"
)
_RELATIVE = re.compile(
    r"(?P<prefix>之后|以前|之前|以后|后|前)?\s*"
    r"(?P<count>[零〇一二两三四五六七八九十百千\d]+)\s*(?P<unit>年|个月|月|周|天|日)"
    r"\s*(?P<suffix>之后|以前|之前|以后|后|前)?"
)
_SHORT = {
    "次年": (1, "年"),
    "翌年": (1, "年"),
    "翌日": (1, "天"),
    "次日": (1, "天"),
    "次月": (1, "月"),
    "前一天": (-1, "天"),
}
_UNKNOWN = {"", "未知", "不详", "待定", "unknown", "n/a", "none"}


@dataclass(frozen=True)
class CalendarDate:
    year: int
    month: int = 0
    day: int = 0

    @property
    def order(self) -> int:
        return self.year * 10000 + self.month * 100 + self.day

    @property
    def label(self) -> str:
        label = str(self.year)
        if self.month:
            label += f"-{self.month:02}"
        if self.day:
            label += f"-{self.day:02}"
        return label

    @property
    def end(self) -> int:
        month = self.month or 12
        day = self.day or calendar.monthrange(self.year, month)[1]
        return self.year * 10000 + month * 100 + day


def parse_date(value: str | None) -> CalendarDate | None:
    normalized = unicodedata.normalize("NFKC", value or "").strip()
    match = _ABSOLUTE.fullmatch(normalized)
    if not match:
        return None
    year = int(match["year"]) * (-1 if match["bc"] else 1)
    month, day = int(match["month"] or 0), int(match["day"] or 0)
    if match["month"] and not 1 <= month <= 12:
        return None
    if match["day"] and not 1 <= day <= calendar.monthrange(year, month)[1]:
        return None
    return CalendarDate(year, month, day)


def order_for(label: str) -> int:
    absolute = parse_date(label)
    return absolute.order if absolute else 0


def calendar_sort_key(label: str, stored_order: int, created_at, key: str) -> tuple:
    parsed = parse_date(label)
    order = stored_order or (parsed.order if parsed else 0)
    return (not order and not parsed, order, str(created_at or ""), key)


def event_sort_key(event: Any) -> tuple:
    return calendar_sort_key(event.date, event.date_order, event.created_at, event.id)


def _number(value: str) -> int | None:
    if value.isdecimal():
        return int(value) if len(value) <= 4 else None
    digits = {c: i for i, c in enumerate("零一二三四五六七八九")} | {"两": 2, "〇": 0}
    units = {"十": 10, "百": 100, "千": 1000}
    amount = digit = 0
    for c in value:
        if c in digits:
            digit = 10 * digit + digits[c]
        elif c in units:
            amount += max(digit, 1) * units[c]
            digit = 0
        else:
            return None
        if amount + digit > 9999:
            return None
    return amount + digit


def offset_in(label: str) -> tuple[int, str] | None:
    if parse_date(label) or re.match(r"^\d{4,5}(?:年|[-./])", label):
        return None
    for part, delta in _SHORT.items():
        if part in label:
            return delta
    for match in _RELATIVE.finditer(unicodedata.normalize("NFKC", label)):
        direction = match["prefix"] or match["suffix"]
        if not direction:
            continue
        count = _number(match["count"])
        # A full absolute year followed by 之前/之后 denotes a boundary, not an offset.
        if count is None or (
            not match["prefix"] and match["unit"] == "年" and len(match["count"]) >= 4 and match["count"].isdecimal()
        ):
            return None
        return (-count if "前" in direction else count, match["unit"].replace("个", ""))
    return None


def shift(base: CalendarDate, offset: tuple[int, str] | None) -> CalendarDate | None:
    if offset is None:
        return None
    amount, unit = offset
    if unit in ("年", "月"):
        if unit == "月" and not base.month:
            return None
        year, month = base.year, base.month
        if unit == "年":
            year += amount
        else:
            year_delta, month_index = divmod(base.month - 1 + amount, 12)
            year += year_delta
            month = month_index + 1
        if abs(year) > 99999:
            return None
        day = min(base.day, calendar.monthrange(year, month)[1]) if base.day else 0
        return CalendarDate(year, month, day)
    if not base.day or not 1 <= base.year <= 9999:
        return None
    try:
        result = date(base.year, base.month, base.day) + timedelta(days=amount * (7 if unit == "周" else 1))
        return CalendarDate(result.year, result.month, result.day)
    except OverflowError:
        return None


def review_state(event: Event) -> dict:
    state = (event.meta or {}).get("time_review")
    return state if isinstance(state, dict) else {}


def _expression(event: Event) -> str:
    label = review_state(event).get("original_date", event.date)
    if not isinstance(label, str) or parse_date(label):
        return ""
    if label.strip().lower() in _UNKNOWN:
        label = event.date_context or ""
    if offset_in(label) or re.search(r"(?:之后|以前|之前|以后|[前后])$", label.strip()):
        return label
    return ""


def _suggest_anchor(event: Event, expression: str, anchors: list[Event]) -> tuple[Event | None, str]:
    context = f"{expression} {event.date_context or ''}"
    named = [item for item in anchors if item.title in context]
    if named:
        longest = max(len(item.title) for item in named)
        exact = [item for item in named if len(item.title) == longest]
        if len(exact) == 1:
            return exact[0], "时间表述提及同名事件"
        return None, "同名锚点不唯一，请选择"
    if event.source_document_id:
        same = [item for item in anchors if item.source_document_id == event.source_document_id]
        previous = [
            item
            for item in same
            if isinstance(item.meta.get("source_order"), int)
            and isinstance(event.meta.get("source_order"), int)
            and item.meta["source_order"] < event.meta.get("source_order", -1)
            and item.meta.get("sequence") == event.meta.get("sequence")
            and item.meta.get("sequence")
        ]
        if previous:
            return max(previous, key=lambda item: item.meta["source_order"]), "同一篇来源中前一个有明确日期的事件"
        if len(same) == 1:
            return same[0], "同一篇来源只有一个明确日期"
    return None, "没有唯一锚点，请选择事件或手动输入日期"


def stale_anchors(index: dict[str, Event]) -> set[str]:
    """Do not let a changed, deleted or circular anchor propagate more dates."""
    checked, stale = set(), set()
    for start in index:
        path = set()
        key = start
        while key not in checked:
            if key in path:
                stale.update(path)
                break
            path.add(key)
            state = review_state(index[key])
            anchor_id = state.get("anchor_id")
            if state.get("status") != "confirmed":
                break
            if not anchor_id and not state.get("anchor_date"):
                break
            anchor = index.get(anchor_id)
            if not anchor or anchor.date != state.get("anchor_date"):
                stale.update(path)
                break
            key = anchor.id
        if key in stale:
            stale.update(path)
        checked.update(path)
    return stale


def build_queue(events: list[Event]) -> list[dict]:
    index = {item.id: item for item in events if parse_date(item.date)}
    stale = stale_anchors(index)
    dated = [item for item in index.values() if item.id not in stale]
    revisions = json.dumps(
        sorted(
            (
                item.id,
                item.title,
                item.date,
                item.id in stale,
                item.source_document_id,
                item.meta.get("source_order"),
                item.meta.get("sequence"),
            )
            for item in index.values()
        ),
        ensure_ascii=False,
    )
    digest = hashlib.sha256(revisions.encode()).hexdigest()
    queue = []
    for event in events:
        state = review_state(event)
        expression = _expression(event)
        if not expression:
            continue
        status = state.get("status", "pending")
        if status == "confirmed":
            anchor = index.get(state.get("anchor_id"))
            reason = "人工指定日期" if not state.get("anchor_id") else "已按锚点确认"
            if event.id in stale:
                status, reason = "stale", "锚点已变更、删除或需要复核，原确认日期暂时保留"
                if anchor and anchor.id in stale:
                    anchor = None
        else:
            anchor, reason = _suggest_anchor(event, expression, dated)
        offset = offset_in(expression)
        base = parse_date(anchor.date) if anchor else None
        suggested = shift(base, offset) if base else None
        if anchor and not suggested and status == "pending":
            reason += "，缺少足够精度或偏移量，请手动输入日期"
        version = json.dumps(
            [event.id, event.date, event.date_context, event.source_document_id, state, digest], sort_keys=True
        )
        queue.append(
            {
                "id": event.id,
                "title": event.title,
                "expression": expression,
                "status": status,
                "date": event.date,
                "date_context": event.date_context,
                "source_document_id": event.source_document_id,
                "anchor_id": anchor.id if anchor else None,
                "anchor_title": anchor.title if anchor else None,
                "anchor_date": anchor.date if anchor else None,
                "suggested_date": suggested.label if suggested else None,
                "reason": reason,
                "revision": hashlib.sha256(version.encode()).hexdigest(),
            }
        )
    return sorted(queue, key=lambda item: item["status"] not in {"pending", "stale"})


def proposed_date(events: list[Event], event: Event, anchor_id: str | None) -> CalendarDate | None:
    index = {item.id: item for item in events}
    anchor = index.get(anchor_id)
    if not anchor or not (base := parse_date(anchor.date)):
        raise HTTPException(422, "请选择本世界有明确日期的锚点")
    if anchor.id in stale_anchors({item.id: item for item in events if parse_date(item.date)}):
        raise HTTPException(422, "该锚点依赖的时间已经变化，请先复核锚点")
    cursor = anchor
    visited = {event.id}
    while cursor:
        if cursor.id in visited:
            raise HTTPException(422, "不能构成循环时间引用")
        visited.add(cursor.id)
        cursor = index.get(review_state(cursor).get("anchor_id"))
    return shift(base, offset_in(_expression(event)))


def apply_decision(events: list[Event], event: Event, decision: ReviewDecision):
    row = next((item for item in build_queue(events) if item["id"] == event.id), None)
    if not row or row["revision"] != decision.revision:
        raise HTTPException(409, "时间线已有变更，请刷新后重新核对")
    state = review_state(event)
    original = state.get("original_date", event.date)
    order = state.get("original_order", event.date_order)
    meta = {key: value for key, value in event.meta.items() if key != "time_review"}
    if decision.action == "reopen":
        event.date, event.date_order, event.meta = original, order, meta
        return
    record = {"original_date": original, "original_order": order, "status": "dismissed"}
    if decision.action == "dismiss":
        event.date, event.date_order = original, order
    else:
        result = None
        if decision.anchor_id:
            result = proposed_date(events, event, decision.anchor_id)
            anchor = next(item for item in events if item.id == decision.anchor_id)
            record.update(anchor_id=anchor.id, anchor_date=anchor.date)
        if decision.date:
            result = parse_date(decision.date)
        if result is None:
            raise HTTPException(422, "请提供可推算的锚点或明确的年月日")
        event.date, event.date_order = result.label, result.order
        record.update(status="confirmed", manual=bool(decision.date))
    event.meta = {**meta, "time_review": record}
