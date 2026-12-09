# -*- coding: utf-8 -*-
"""
Zero Breach (零点突击) Android APK Builder
Builds a signed standalone offline Android APK wrapping the single-file mobile HTML,
with crisp adaptive + legacy launcher icons exported from art/icons/app_icon_1024.png.
"""

import os
import shutil
import subprocess
import zipfile
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
ANDROID_SRC = ROOT / "src" / "android"
RES_DIR = ANDROID_SRC / "res"
JAVA_DIR = ANDROID_SRC / "java"
MANIFEST = ANDROID_SRC / "AndroidManifest.xml"
KEYSTORE = ANDROID_SRC / "zerobreach.keystore"
BUILD_DIR = ANDROID_SRC / "build"

ICON_SRC = ROOT / "art" / "icons" / "app_icon_1024.png"
MOBILE_HTML = ROOT / "releases" / "web" / "零点突击-手机单文件版.html"
OUT_DIR = ROOT / "releases" / "android"
OUT_APK = OUT_DIR / "零点突击.apk"
DESKTOP_APK = Path(os.environ.get("USERPROFILE", r"C:\Users\z2223")) / "Desktop" / "零点突击.apk"

TOOL_BASE = Path(r"E:\tools\android-build")
WORK_DIR = TOOL_BASE / "work"
JDK_HOME = Path(os.environ.get("JAVA_HOME") or (TOOL_BASE / "jdk-17"))
SDK_HOME = Path(os.environ.get("ANDROID_HOME") or (TOOL_BASE / "sdk"))
BUILD_TOOLS = SDK_HOME / "build-tools" / "34.0.0"
PLATFORM_JAR = SDK_HOME / "platforms" / "android-34" / "android.jar"

JAVAC = JDK_HOME / "bin" / "javac.exe"
KEYTOOL = JDK_HOME / "bin" / "keytool.exe"
AAPT2 = BUILD_TOOLS / "aapt2.exe"
D8 = BUILD_TOOLS / "d8.bat"
ZIPALIGN = BUILD_TOOLS / "zipalign.exe"
APKSIGNER = BUILD_TOOLS / "apksigner.bat"


def run_cmd(cmd, env=None):
    merged_env = os.environ.copy()
    merged_env["JAVA_HOME"] = str(JDK_HOME)
    if env:
        merged_env.update(env)
    print("+", " ".join(str(c) for c in cmd))
    subprocess.run([str(c) for c in cmd], check=True, env=merged_env)


def make_aa_rounded_mask(size: int, radius_ratio: float = 0.225) -> Image.Image:
    scale = 4
    hi = Image.new("L", (size * scale, size * scale), 0)
    draw = ImageDraw.Draw(hi)
    r = int(size * scale * radius_ratio)
    draw.rounded_rectangle((0, 0, size * scale - 1, size * scale - 1), radius=r, fill=255)
    return hi.resize((size, size), Image.LANCZOS)


def make_aa_circle_mask(size: int) -> Image.Image:
    scale = 4
    hi = Image.new("L", (size * scale, size * scale), 0)
    draw = ImageDraw.Draw(hi)
    draw.ellipse((0, 0, size * scale - 1, size * scale - 1), fill=255)
    return hi.resize((size, size), Image.LANCZOS)


def generate_icons():
    if not ICON_SRC.exists():
        raise FileNotFoundError(f"Missing icon source: {ICON_SRC}")
    base = Image.open(ICON_SRC).convert("RGBA")

    legacy_sizes = {
        "mipmap-mdpi": 48,
        "mipmap-hdpi": 72,
        "mipmap-xhdpi": 96,
        "mipmap-xxhdpi": 144,
        "mipmap-xxxhdpi": 192,
    }
    adaptive_sizes = {
        "mipmap-mdpi": 108,
        "mipmap-hdpi": 162,
        "mipmap-xhdpi": 216,
        "mipmap-xxhdpi": 324,
        "mipmap-xxxhdpi": 432,
    }

    for folder, px in legacy_sizes.items():
        d = RES_DIR / folder
        d.mkdir(parents=True, exist_ok=True)
        sq = base.resize((px, px), Image.LANCZOS)
        sq_rounded = sq.copy()
        sq_rounded.putalpha(make_aa_rounded_mask(px, 0.225))
        sq_rounded.save(d / "ic_launcher.png", "PNG")

        rnd = sq.copy()
        rnd.putalpha(make_aa_circle_mask(px))
        rnd.save(d / "ic_launcher_round.png", "PNG")

    for folder, px in adaptive_sizes.items():
        d = RES_DIR / folder
        d.mkdir(parents=True, exist_ok=True)
        fg = Image.new("RGBA", (px, px), (7, 11, 20, 0))
        inner_px = int(round(px * 0.72))
        inner = base.resize((inner_px, inner_px), Image.LANCZOS)
        inner.putalpha(make_aa_rounded_mask(inner_px, 0.22))
        offset = (px - inner_px) // 2
        fg.paste(inner, (offset, offset), inner)
        fg.save(d / "ic_launcher_foreground.png", "PNG")

    drawable_dir = RES_DIR / "drawable"
    drawable_dir.mkdir(parents=True, exist_ok=True)
    (drawable_dir / "ic_launcher_background.xml").write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="rectangle">\n'
        '    <solid android:color="#070B14" />\n'
        '</shape>\n',
        encoding="utf-8",
    )

    anydpi = RES_DIR / "mipmap-anydpi-v26"
    anydpi.mkdir(parents=True, exist_ok=True)
    adaptive_xml = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">\n'
        '    <background android:drawable="@drawable/ic_launcher_background" />\n'
        '    <foreground android:drawable="@mipmap/ic_launcher_foreground" />\n'
        '</adaptive-icon>\n'
    )
    (anydpi / "ic_launcher.xml").write_text(adaptive_xml, encoding="utf-8")
    (anydpi / "ic_launcher_round.xml").write_text(adaptive_xml, encoding="utf-8")
    print("[Android] Generated adaptive & legacy launcher icons cleanly.")


def ensure_keystore():
    if KEYSTORE.exists():
        return
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    tmp_ks = WORK_DIR / "zerobreach.keystore"
    if tmp_ks.exists():
        tmp_ks.unlink()
    run_cmd([
        KEYTOOL, "-genkeypair", "-v",
        "-keystore", tmp_ks,
        "-alias", "zerobreach",
        "-keyalg", "RSA",
        "-keysize", "2048",
        "-validity", "10000",
        "-storepass", "zerobreach2026",
        "-keypass", "zerobreach2026",
        "-dname", "CN=ZeroBreach, OU=GameStudio, O=ZeroBreach, L=Shanghai, S=Shanghai, C=CN",
    ])
    KEYSTORE.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(tmp_ks, KEYSTORE)


def build():
    for tool in (JAVAC, KEYTOOL, AAPT2, D8, ZIPALIGN, APKSIGNER, PLATFORM_JAR):
        if not tool.exists():
            raise FileNotFoundError(f"Missing Android build tool/jar: {tool}")
    if not MOBILE_HTML.exists():
        raise FileNotFoundError(f"Missing single-file HTML: {MOBILE_HTML}")

    generate_icons()

    if WORK_DIR.exists():
        shutil.rmtree(WORK_DIR)
    work_res = WORK_DIR / "res"
    work_java = WORK_DIR / "java"
    work_manifest = WORK_DIR / "AndroidManifest.xml"
    work_build = WORK_DIR / "build"
    assets_dir = work_build / "assets"
    gen_dir = work_build / "gen"
    classes_dir = work_build / "classes"
    dex_dir = work_build / "dex"
    for d in (WORK_DIR, work_build, assets_dir, gen_dir, classes_dir, dex_dir):
        d.mkdir(parents=True, exist_ok=True)

    shutil.copytree(RES_DIR, work_res)
    shutil.copytree(JAVA_DIR, work_java)
    shutil.copy2(MANIFEST, work_manifest)
    shutil.copy2(MOBILE_HTML, assets_dir / "index.html")

    res_zip = work_build / "res.zip"
    unaligned_apk = work_build / "unaligned.apk"
    aligned_apk = work_build / "aligned.apk"
    signed_apk = work_build / "signed.apk"

    run_cmd([AAPT2, "compile", "--dir", work_res, "-o", res_zip])
    run_cmd([
        AAPT2, "link",
        "-I", PLATFORM_JAR,
        "--manifest", work_manifest,
        "-A", assets_dir,
        "--auto-add-overlay",
        "--min-sdk-version", "24",
        "--target-sdk-version", "34",
        "--version-code", "1",
        "--version-name", "1.0.0",
        "--java", gen_dir,
        "-o", unaligned_apk,
        res_zip,
    ])

    java_files = list(work_java.rglob("*.java")) + list(gen_dir.rglob("*.java"))
    run_cmd([
        JAVAC, "--release", "8", "-encoding", "UTF-8",
        "-cp", PLATFORM_JAR,
        "-d", classes_dir,
        *java_files,
    ])

    class_files = list(classes_dir.rglob("*.class"))
    run_cmd([
        D8, "--min-api", "24",
        "--lib", PLATFORM_JAR,
        "--output", dex_dir,
        *class_files,
    ])

    dex_file = dex_dir / "classes.dex"
    if not dex_file.exists():
        raise RuntimeError("d8 did not produce classes.dex")
    with zipfile.ZipFile(unaligned_apk, "a", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.write(dex_file, "classes.dex")

    run_cmd([ZIPALIGN, "-f", "-p", "4", unaligned_apk, aligned_apk])

    ensure_keystore()
    work_keystore = WORK_DIR / "zerobreach.keystore"
    shutil.copy2(KEYSTORE, work_keystore)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    run_cmd([
        APKSIGNER, "sign",
        "--ks", work_keystore,
        "--ks-key-alias", "zerobreach",
        "--ks-pass", "pass:zerobreach2026",
        "--key-pass", "pass:zerobreach2026",
        "--out", signed_apk,
        aligned_apk,
    ])

    shutil.copy2(signed_apk, OUT_APK)
    shutil.copy2(signed_apk, DESKTOP_APK)
    print(f"[APK SUCCESS] {OUT_APK} ({OUT_APK.stat().st_size} bytes)")
    print(f"[DESKTOP COPY] {DESKTOP_APK} ({DESKTOP_APK.stat().st_size} bytes)")


if __name__ == "__main__":
    build()
