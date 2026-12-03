#!/usr/bin/env python3
"""
软著申报源程序文档一键导出工具：
- 自动读取剥离 Three.js 引擎后的自研游戏代码（src/web/js/game.only.reference.js）
- 合并 src/minigame/ 下的抖音小游戏自研脚本
- 清理历史无关英文代号，按中国版权保护中心规范排版（每页 >= 50 行，取前 30 页 + 后 30 页 = 60 页）
- 输出 TXT 文本与可直接用 Edge/Chrome「打印 -> 另存为 PDF」的带页眉页码 HTML 文件
"""
import argparse
import html
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "releases" / "copyright"

LINES_PER_PAGE = 52
HALF_PAGES = 30
MAX_LINE_CHARS = 95


def clean_line(line: str) -> str:
    # 替换历史遗留的无关代号，避免与软著申报名称冲突
    line = re.sub(r"SALTLINE", "NEONRUSH", line)
    line = re.sub(r"saltline", "neonrush", line, flags=re.IGNORECASE)
    return line.rstrip()


def wrap_code_lines(text: str) -> list[str]:
    result: list[str] = []
    for raw in text.splitlines():
        line = clean_line(raw)
        if not line.strip():
            continue
        # 将超长压缩行按安全宽度拆行，保证打印时不截断
        while len(line) > MAX_LINE_CHARS:
            cut = line.rfind(";", 0, MAX_LINE_CHARS)
            if cut < 40:
                cut = line.rfind(",", 0, MAX_LINE_CHARS)
            if cut < 40:
                cut = line.rfind(" ", 0, MAX_LINE_CHARS)
            if cut < 40:
                cut = MAX_LINE_CHARS - 1
            result.append(line[: cut + 1])
            line = "  " + line[cut + 1 :].lstrip()
        if line.strip():
            result.append(line)
    return result


def collect_source_lines() -> list[str]:
    lines: list[str] = []
    minigame_files = [
        ROOT / "src" / "minigame" / "game.js",
        ROOT / "src" / "minigame" / "adapter" / "tt-adapter.js",
        ROOT / "src" / "minigame" / "core" / "bootstrap.js",
        ROOT / "src" / "minigame" / "ui" / "canvas-ui.js",
    ]
    for path in minigame_files:
        if path.exists():
            lines.append(f"// ===== {path.relative_to(ROOT).as_posix()} =====")
            lines.extend(wrap_code_lines(path.read_text(encoding="utf-8")))

    game_ref = ROOT / "src" / "web" / "js" / "game.only.reference.js"
    if game_ref.exists():
        lines.append("// ===== core/game-engine-and-campaign.js =====")
        lines.extend(wrap_code_lines(game_ref.read_text(encoding="utf-8")))

    return lines


def main() -> None:
    parser = argparse.ArgumentParser(description="导出软著申报源程序文档（前30页+后30页）")
    parser.add_argument("--name", default="零点突袭游戏软件", help="软著登记软件全称")
    parser.add_argument("--version", default="V1.0", help="软件版本号")
    args = parser.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    all_lines = collect_source_lines()
    if not all_lines:
        raise RuntimeError("未找到源码，请先运行 python scripts/extract_from_html.py")

    pages = [all_lines[i : i + LINES_PER_PAGE] for i in range(0, len(all_lines), LINES_PER_PAGE)]
    if len(pages) > HALF_PAGES * 2:
        selected = pages[:HALF_PAGES] + pages[-HALF_PAGES:]
    else:
        selected = pages

    header_title = f"{args.name} {args.version}"
    txt_path = OUT_DIR / f"{args.name}_{args.version}_源程序.txt"
    html_path = OUT_DIR / f"{args.name}_{args.version}_源程序_打印转PDF.html"

    # 输出纯文本版
    txt_blocks = []
    for idx, page in enumerate(selected, 1):
        txt_blocks.append(f"=== {header_title}    第 {idx} 页 / 共 {len(selected)} 页 ===\n" + "\n".join(page))
    txt_path.write_text("\n\n".join(txt_blocks) + "\n", encoding="utf-8")

    # 输出可直接用浏览器「打印 -> 另存为 PDF」的分页版 HTML
    page_divs = []
    for idx, page in enumerate(selected, 1):
        escaped = html.escape("\n".join(page))
        page_divs.append(
            f'<section class="page">'
            f'<header class="hdr"><span>{html.escape(header_title)}</span><span>第 {idx} 页 / 共 {len(selected)} 页</span></header>'
            f'<pre>{escaped}</pre>'
            f'</section>'
        )

    doc_html = f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<title>{html.escape(header_title)} - 源程序鉴别材料</title>
<style>
  @page {{ size: A4 portrait; margin: 12mm 14mm; }}
  body {{ margin: 0; font-family: "Consolas", "Courier New", "Microsoft YaHei", monospace; color: #111; background: #fff; }}
  .page {{ page-break-after: always; break-after: page; }}
  .page:last-child {{ page-break-after: auto; break-after: auto; }}
  .hdr {{ display: flex; justify-content: space-between; font-size: 9pt; border-bottom: 1px solid #444; padding-bottom: 3px; margin-bottom: 6px; }}
  pre {{ margin: 0; font-size: 7.4pt; line-height: 1.24; white-space: pre-wrap; word-break: break-all; }}
</style>
</head>
<body>
{"".join(page_divs)}
</body>
</html>
"""
    html_path.write_text(doc_html, encoding="utf-8")

    print(f"[导出完成] 总代码行数: {len(all_lines)}（共 {len(pages)} 页），已选取 {len(selected)} 页（每页 {LINES_PER_PAGE} 行）")
    print(f"  - 文本版       : {txt_path}")
    print(f"  - 打印转PDF版  : {html_path}")
    print("  提示：用 Edge/Chrome 打开上述 HTML，按 Ctrl+P -> 目标打印机选「另存为 PDF」-> 取消勾选浏览器默认页眉页脚 -> 保存即可。")


if __name__ == "__main__":
    main()
