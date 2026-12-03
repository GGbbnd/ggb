#!/usr/bin/env python3
"""
构建抖音小游戏发布目录到 releases/douyin-minigame/，自动同步最新 3D 引擎包并校验 4MB 主包红线。
构建完成后可直接用「抖音开发者工具」导入 releases/douyin-minigame/ 目录预览与真机调试。
"""
import gzip
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parent.parent
SRC_WEB_BUNDLE = ROOT / "src" / "web" / "js" / "app.bundle.js"
SRC_MINIGAME = ROOT / "src" / "minigame"
SRC_MINIGAME_BUNDLE = SRC_MINIGAME / "core" / "app.bundle.js"
SRC_ASSETS = ROOT / "src" / "assets"
OUT_DIR = ROOT / "releases" / "douyin-minigame"

REQUIRED_FILES = ("game.js", "game.json", "project.config.json", "core/app.bundle.js")
MAIN_PKG_LIMIT_BYTES = 4 * 1024 * 1024  # 4 MB


def copy_tree_clean(src: Path, dst: Path) -> None:
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns(".gitkeep", "*.tmp", "__pycache__"))


def main() -> None:
    # 1. 自动同步最新 Web 实机 3D 引擎包到 src/minigame/core/app.bundle.js
    if not SRC_WEB_BUNDLE.exists():
        raise FileNotFoundError(f"未找到最新 3D 引擎包: {SRC_WEB_BUNDLE}")
    SRC_MINIGAME_BUNDLE.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(SRC_WEB_BUNDLE, SRC_MINIGAME_BUNDLE)
    print(f"[同步引擎] {SRC_WEB_BUNDLE.name} -> {SRC_MINIGAME_BUNDLE.relative_to(ROOT).as_posix()}")

    # 2. 校验抖音小游戏必填文件
    for req in REQUIRED_FILES:
        if not (SRC_MINIGAME / req).exists():
            raise FileNotFoundError(f"缺少抖音小游戏必填文件: {SRC_MINIGAME / req}")

    # 3. 拷贝至发布目录
    copy_tree_clean(SRC_MINIGAME, OUT_DIR)

    # 若 assets 目录存在实际资源文件，同步到输出目录
    if SRC_ASSETS.exists():
        asset_files = [p for p in SRC_ASSETS.rglob("*") if p.is_file() and p.name != ".gitkeep"]
        if asset_files:
            out_assets = OUT_DIR / "assets"
            for f in asset_files:
                rel = f.relative_to(SRC_ASSETS)
                target = out_assets / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(f, target)

    # 4. 统计包体（原始体积 + gzip 估算体积）
    all_files = [p for p in OUT_DIR.rglob("*") if p.is_file()]
    total_bytes = sum(p.stat().st_size for p in all_files)
    gzip_bytes = sum(len(gzip.compress(p.read_bytes(), compresslevel=6)) for p in all_files)
    total_kb = total_bytes / 1024
    total_mb = total_bytes / (1024 * 1024)
    gzip_kb = gzip_bytes / 1024

    print(f"[构建成功] 抖音小游戏产物目录: {OUT_DIR}")
    print(f"  - 文件数量 : {len(all_files)}")
    print(f"  - 原始体积 : {total_kb:.1f} KB ({total_mb:.2f} MB)")
    print(f"  - 压缩估算 : {gzip_kb:.1f} KB ({gzip_bytes / (1024 * 1024):.2f} MB)")
    if total_bytes <= MAIN_PKG_LIMIT_BYTES:
        print(f"  - 包体校验 : 通过（占用 {total_mb / 4 * 100:.1f}% / 4.00 MB 抖音主包上限）")
    else:
        print("  - 包体校验 : [警告] 超过 4.00 MB 主包上限，请拆分 subpackages 分包或迁移大资源到 CDN！")


if __name__ == "__main__":
    main()
