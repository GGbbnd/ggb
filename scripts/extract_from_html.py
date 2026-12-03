#!/usr/bin/env python3
"""
从 backups/original/ 中的原始单文件 HTML 自动拆离浏览器调试工程到 src/web/，
同时生成剥离 Three.js 第三方引擎后的纯业务代码参考文件 src/web/js/game.only.reference.js。
"""
from pathlib import Path
import re
import shutil

ROOT = Path(__file__).resolve().parent.parent
ORIGINAL_DIR = ROOT / "backups" / "original"
WEB_DIR = ROOT / "src" / "web"
RELEASE_WEB_DIR = ROOT / "releases" / "web"

GAME_CODE_MARKER = "var oi={min:new W(-60,0,-46)"


def find_source_html() -> Path:
    html_files = sorted(ORIGINAL_DIR.glob("*.html"))
    if not html_files:
        raise FileNotFoundError(f"未在 {ORIGINAL_DIR} 找到原始 HTML 文件")
    return html_files[0]


def main() -> None:
    src_html = find_source_html()
    raw = src_html.read_text(encoding="utf-8")

    style_match = re.search(r"<style>([\s\S]*?)</style>", raw)
    script_match = re.search(r"<script>([\s\S]*?)</script>", raw)
    if not style_match or not script_match:
        raise RuntimeError("未能匹配到 <style> 或 <script> 区块")

    css_text = style_match.group(1).strip() + "\n"
    js_text = script_match.group(1).strip() + "\n"

    # 构建外部引用的干净 index.html
    html_shell = raw[:style_match.start()] + '<link rel="stylesheet" href="./styles/ui.css">' + raw[style_match.end():script_match.start()] + '<script src="./js/app.bundle.js"></script>' + raw[script_match.end():]

    (WEB_DIR / "styles").mkdir(parents=True, exist_ok=True)
    (WEB_DIR / "js").mkdir(parents=True, exist_ok=True)
    RELEASE_WEB_DIR.mkdir(parents=True, exist_ok=True)

    (WEB_DIR / "index.html").write_text(html_shell, encoding="utf-8")
    (WEB_DIR / "styles" / "ui.css").write_text(css_text, encoding="utf-8")
    (WEB_DIR / "js" / "app.bundle.js").write_text(js_text, encoding="utf-8")

    # 剥离 Three.js 引擎，输出纯业务参考代码（用于后续重构和软著申报）
    marker_idx = js_text.find(GAME_CODE_MARKER)
    if marker_idx != -1:
        game_only = js_text[marker_idx:]
        (WEB_DIR / "js" / "game.only.reference.js").write_text(game_only, encoding="utf-8")
        engine_kb = marker_idx / 1024
        game_kb = len(game_only.encode("utf-8")) / 1024
    else:
        engine_kb = 0.0
        game_kb = len(js_text.encode("utf-8")) / 1024
        print("[警告] 未找到 Three.js 边界标记，跳过 game.only.reference.js 拆离")

    # 同步一份单文件可玩成品到 releases/web/
    shutil.copy2(src_html, RELEASE_WEB_DIR / src_html.name)

    print(f"[完成] 原始文件: {src_html.name}")
    print(f"  - 浏览器调试入口 : {WEB_DIR / 'index.html'}")
    print(f"  - CSS 样式表     : {WEB_DIR / 'styles' / 'ui.css'} ({len(css_text.encode('utf-8')) / 1024:.1f} KB)")
    print(f"  - 完整可运行 JS  : {WEB_DIR / 'js' / 'app.bundle.js'} ({len(js_text.encode('utf-8')) / 1024:.1f} KB)")
    if marker_idx != -1:
        print(f"  - Three.js 占比  : ~{engine_kb:.1f} KB")
        print(f"  - 自研业务参考JS : {WEB_DIR / 'js' / 'game.only.reference.js'} ({game_kb:.1f} KB)")
    print(f"  - 浏览器作品归档 : {RELEASE_WEB_DIR / src_html.name}")


if __name__ == "__main__":
    main()
