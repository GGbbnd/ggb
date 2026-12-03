#!/usr/bin/env python3
"""
一键将当前源代码、脚本、文档与软著草稿打包为带时间戳的 ZIP 快照，存放到 backups/snapshots/。
"""
from datetime import datetime
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parent.parent
SNAPSHOT_DIR = ROOT / "backups" / "snapshots"

INCLUDE_PATHS = [
    ROOT / "README.md",
    ROOT / ".gitignore",
    ROOT / "src",
    ROOT / "scripts",
    ROOT / "releases" / "copyright",
]


def main() -> None:
    SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    zip_path = SNAPSHOT_DIR / f"neon_rush_backup_{stamp}.zip"

    count = 0
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for item in INCLUDE_PATHS:
            if not item.exists():
                continue
            if item.is_file():
                zf.write(item, item.relative_to(ROOT))
                count += 1
            else:
                for p in sorted(item.rglob("*")):
                    if p.is_file() and "__pycache__" not in p.parts:
                        zf.write(p, p.relative_to(ROOT))
                        count += 1

    size_kb = zip_path.stat().st_size / 1024
    print(f"[备份完成] {zip_path}")
    print(f"  - 归档文件数: {count}")
    print(f"  - 压缩包大小: {size_kb:.1f} KB")


if __name__ == "__main__":
    main()
