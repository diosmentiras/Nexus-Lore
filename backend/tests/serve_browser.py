"""Disposable browser-test server. Its fake provider never sends text to a network."""

import asyncio
import json
import os
import sys
import tempfile
from pathlib import Path

import uvicorn


async def tokens(text, _types):
    yield "{"
    if "等待取消" in text:
        await asyncio.sleep(60)
    result = {
        "entities": [
            {"name": "林清", "entity_type": "character", "faction": "白帆会", "summary": "领航员"},
            {"name": "白帆会", "entity_type": "faction"},
        ],
        "events": [{"title": "加入白帆会", "date": "1888", "entities": ["林清"]}],
    }
    yield json.dumps(result, ensure_ascii=False)[1:]


def main():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    with tempfile.TemporaryDirectory(prefix="nexus-browser-") as folder:
        os.environ.update(
            DATABASE_URL=f"sqlite+aiosqlite:///{Path(folder).as_posix()}/test.db",
            AI_PROVIDER="ollama",
            AI_API_KEY="",
            AI_ENDPOINT="http://127.0.0.1:1",
            AI_MODEL="test",
        )
        from app.main import app
        from app.services.ai_service import ai_service

        ai_service.stream_tokens = tokens
        uvicorn.run(app, host="127.0.0.1", port=8199, log_level="warning")


if __name__ == "__main__":
    main()
