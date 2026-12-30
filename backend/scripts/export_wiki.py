"""Render one world from an exported Nexus-Lore backup without a database or model."""

import argparse
import sys
from pathlib import Path

from pydantic import ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.schemas.transfer import Archive
from app.services.wiki import render_wiki


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("backup", type=Path)
    parser.add_argument("--world", help="World ID or slug, required for multi-world exports")
    parser.add_argument("--out", type=Path, default=Path("wiki-site"))
    options = parser.parse_args()
    try:
        archive = Archive.model_validate_json(options.backup.read_text(encoding="utf-8-sig")).model_dump(mode="json")
    except (OSError, UnicodeError, ValidationError) as exc:
        if isinstance(exc, ValidationError):
            first = exc.errors(include_input=False)[0]
            parser.error(f"备份格式有误，位置 {first['loc']}，{first['msg']}")
        parser.error(f"无法读取备份文件 {options.backup}")
    if len({row["id"] for row in archive["worlds"]}) != len(archive["worlds"]):
        parser.error("备份中有重复的世界 ID")
    matches = [row for row in archive["worlds"] if not options.world or options.world in (row["id"], row["slug"])]
    if len(matches) != 1:
        parser.error("请用 --world 指定唯一的世界 ID 或 slug")
    if options.out.is_symlink() or (options.out.exists() and (not options.out.is_dir() or any(options.out.iterdir()))):
        parser.error("输出目录必须为空，防止混入旧世界的页面")
    pages = render_wiki(archive, matches[0]["id"])
    options.out.mkdir(parents=True, exist_ok=True)
    for filename, content in pages.items():
        (options.out / filename).write_text(content, encoding="utf-8")
    print(f"{len(pages)} files -> {options.out / 'index.html'}")


if __name__ == "__main__":
    main()
