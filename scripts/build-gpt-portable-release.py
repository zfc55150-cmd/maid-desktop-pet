"""Build and smoke-test a reproducible GPT-Niang portable release ZIP from a verified portable base ZIP."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PRODUCT_ELEC = ROOT / "integrations" / "gpt-niang" / "product-electron"
PORTABLE_TEMPLATES = ROOT / "integrations" / "gpt-niang" / "portable"
PUBLIC_ASSETS = ROOT / "assets" / "portable-public"

PORTABLE_EXCLUSIONS = {
    "ANIMATION-LICENSE.md",
    "FONT-LICENSE.txt",
    "PORTABLE-README.md",
    "Start-GPT-Niang.cmd",
    "Stop-GPT-Niang.cmd",
    "Create-Desktop-Shortcut.cmd",
    "启动GPT娘 (Start GPT-Niang).cmd",
    "停止GPT娘 (Stop GPT-Niang).cmd",
    "创建桌面快捷方式 (Create Desktop Shortcut).cmd",
    "portable/bootstrap.cjs",
    "portable/create-shortcuts.vbs",
    "portable/launch.vbs",
    "portable/stop.vbs",
    "portable/stop.ps1",
    "package-manifest.json",
}

SMOKE_ARTIFACTS = [
    "test-state",
    "test-profile",
    "product-smoke.json",
    "product-test-status.json",
    "test-diagnostics.json",
    "last-exit.json",
    "test-main-exception.json",
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def build_gpt_portable_release(base_zip: Path, new_version: str, new_tag: str, output_dir: Path, force: bool = False, media_source: Path | None = None) -> Path:
    if not re.fullmatch(r"\d+\.\d+\.\d+-electron(?:\.\d+)?", new_version):
        raise ValueError(f"Invalid GPT-Niang version format: {new_version}")
    if not re.fullmatch(r"v\d+\.\d+\.\d+", new_tag):
        raise ValueError(f"Invalid release tag format: {new_tag}")

    new_folder = f"GPTNiang-v{new_version}-win-x64"
    output_dir.mkdir(parents=True, exist_ok=True)
    out_zip = output_dir / f"{new_folder}.zip"
    if out_zip.exists():
        if not force:
            raise FileExistsError(f"Output archive already exists: {out_zip}")
        out_zip.unlink()

    with tempfile.TemporaryDirectory(prefix="gpt-portable-build-") as tmp_dir:
        unpack_parent = Path(tmp_dir)
        print("1. Extracting portable base:", base_zip)
        with zipfile.ZipFile(base_zip, "r") as zf:
            zf.extractall(unpack_parent)
        extracted_roots = [p for p in unpack_parent.iterdir() if p.is_dir()]
        if len(extracted_roots) != 1:
            raise RuntimeError(f"Expected 1 root folder in {base_zip}, got {len(extracted_roots)}")
        unpacked = unpack_parent / new_folder
        if extracted_roots[0] != unpacked:
            extracted_roots[0].rename(unpacked)

        old_prod = json.loads((unpacked / "product.json").read_text(encoding="utf-8-sig"))
        old_version = str(old_prod.get("version", ""))
        old_tag = str(old_prod.get("releaseTag", ""))

        print("2. Overlaying app/ and runtime/ code...")
        shutil.rmtree(unpacked / "app")
        shutil.copytree(PRODUCT_ELEC / "app", unpacked / "app")
        for svc in ["control.mjs", "release-notice.cjs", "update.mjs"]:
            shutil.copy2(PRODUCT_ELEC / "services" / svc, unpacked / "runtime" / svc)

        if media_source is not None:
            src_media_dir = media_source / "media"
            webms = sorted(src_media_dir.glob("*.webm"))
            if len(webms) != 59:
                raise RuntimeError(f"Expected 59 .webm clips in {src_media_dir}, got {len(webms)}")
            print(f"2b. Overlaying {len(webms)} HD media clips from {media_source}...")
            for wf in webms:
                shutil.copy2(wf, unpacked / "media" / wf.name)
            shutil.copy2(media_source / "hit-masks.json", unpacked / "hit-masks.json")
            front_png = media_source / "assets" / "frontidle.png"
            if front_png.is_file():
                shutil.copy2(front_png, unpacked / "assets" / "frontidle.png")

        print("3. Installing silent launchers and redistributable public assets...")
        shutil.copy2(PORTABLE_TEMPLATES / "bootstrap.cjs", unpacked / "portable" / "bootstrap.cjs")
        shutil.copy2(PORTABLE_TEMPLATES / "create-shortcuts.vbs", unpacked / "portable" / "create-shortcuts.vbs")
        shutil.copy2(PORTABLE_TEMPLATES / "launch.vbs", unpacked / "portable" / "launch.vbs")
        shutil.copy2(PORTABLE_TEMPLATES / "stop.vbs", unpacked / "portable" / "stop.vbs")
        shutil.copy2(PORTABLE_TEMPLATES / "Start-GPT-Niang.cmd", unpacked / "Start-GPT-Niang.cmd")
        shutil.copy2(PORTABLE_TEMPLATES / "Start-GPT-Niang.cmd", unpacked / "启动GPT娘 (Start GPT-Niang).cmd")
        shutil.copy2(PORTABLE_TEMPLATES / "Stop-GPT-Niang.cmd", unpacked / "Stop-GPT-Niang.cmd")
        shutil.copy2(PORTABLE_TEMPLATES / "Stop-GPT-Niang.cmd", unpacked / "停止GPT娘 (Stop GPT-Niang).cmd")
        shutil.copy2(PORTABLE_TEMPLATES / "Create-Desktop-Shortcut.cmd", unpacked / "Create-Desktop-Shortcut.cmd")
        shutil.copy2(PORTABLE_TEMPLATES / "Create-Desktop-Shortcut.cmd", unpacked / "创建桌面快捷方式 (Create Desktop Shortcut).cmd")

        icons_dir = unpacked / "icons"
        icons_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(PUBLIC_ASSETS / "icons" / "gpt-start.ico", icons_dir / "gpt-start.ico")
        shutil.copy2(PUBLIC_ASSETS / "icons" / "gpt-stop.ico", icons_dir / "gpt-stop.ico")

        hover_dir = unpacked / "assets" / "identity-hover"
        hover_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(PUBLIC_ASSETS / "Xiaolai-Regular.ttf", hover_dir / "hover-font.ttf")
        shutil.copy2(PUBLIC_ASSETS / "FONT-LICENSE.txt", unpacked / "FONT-LICENSE.txt")
        shutil.copy2(PUBLIC_ASSETS / "cursor-grab.cur", hover_dir / "cursor-grab.cur")
        shutil.copy2(PUBLIC_ASSETS / "cursor-grabbing.cur", hover_dir / "cursor-grabbing.cur")
        shutil.copy2(PUBLIC_ASSETS / "press.wav", unpacked / "assets" / "press.wav")
        shutil.copy2(PUBLIC_ASSETS / "release.wav", unpacked / "assets" / "release.wav")

        print("4. Updating package.json, product.json, PORTABLE-README.md...")
        pkg_path = unpacked / "package.json"
        pkg = json.loads(pkg_path.read_text(encoding="utf-8-sig"))
        pkg["version"] = new_version
        pkg["releaseTag"] = new_tag
        pkg_path.write_text(json.dumps(pkg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        prod_path = unpacked / "product.json"
        old_prod["version"] = new_version
        old_prod["releaseTag"] = new_tag
        prod_path.write_text(json.dumps(old_prod, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        readme_path = unpacked / "PORTABLE-README.md"
        readme_text = readme_path.read_text(encoding="utf-8")
        if old_tag:
            readme_text = readme_text.replace(old_tag, new_tag)
        if old_version:
            readme_text = readme_text.replace(old_version, new_version)
        readme_path.write_text(readme_text, encoding="utf-8")

        print("5. Regenerating package-manifest.json...")
        pm_path = unpacked / "package-manifest.json"
        pm = json.loads(pm_path.read_text(encoding="utf-8-sig"))
        pm["version"] = new_version
        pm["releaseTag"] = new_tag
        if old_version:
            pm["baseline"] = old_version

        new_files = []
        for p in sorted(unpacked.rglob("*")):
            if not p.is_file():
                continue
            rel = p.relative_to(unpacked).as_posix()
            if rel in PORTABLE_EXCLUSIONS:
                continue
            new_files.append({"path": rel, "bytes": p.stat().st_size, "sha256": sha256_file(p)})
        pm["files"] = new_files
        pm_path.write_text(json.dumps(pm, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        print("6. Running package-doctor.cjs...")
        node_exe = unpacked / "node" / "node.exe"
        doc = subprocess.run(
            [str(node_exe), str(unpacked / "app" / "package-doctor.cjs"), str(unpacked)],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        print("   package-doctor:", doc.stdout.strip())
        if doc.returncode != 0:
            raise RuntimeError(f"package-doctor failed: {doc.stderr}")

        print("7. Running isolated Electron --test-only --smoke...")
        elec_exe = unpacked / "electron" / "electron.exe"
        smk = subprocess.run(
            [str(elec_exe), str(unpacked / "app" / "main.cjs"), str(unpacked), "--test-only", "--smoke"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=240,
        )
        if smk.returncode != 0:
            raise RuntimeError(f"Electron smoke failed ({smk.returncode}): {smk.stdout}\n{smk.stderr}")
        smoke_json = json.loads((unpacked / "product-smoke.json").read_text(encoding="utf-8"))
        print(f"   smoke ok={smoke_json.get('ok')} checks={len(smoke_json.get('checks', []))}")
        if not smoke_json.get("ok"):
            raise RuntimeError(f"Smoke checks failed: {smoke_json}")

        print("8. Cleaning smoke artifacts & verifying post-clean integrity...")
        for name in SMOKE_ARTIFACTS:
            target = unpacked / name
            if target.is_dir():
                shutil.rmtree(target)
            elif target.is_file():
                target.unlink()
        for preview in unpacked.glob("*-preview.png"):
            preview.unlink()

        doc2 = subprocess.run(
            [str(node_exe), str(unpacked / "app" / "package-doctor.cjs"), str(unpacked)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=True,
        )
        print("   post-clean package-doctor:", doc2.stdout.strip())

        print("9. Packing ZIP:", out_zip)
        entry_count = 0
        with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
            for p in sorted(unpacked.rglob("*")):
                if p.is_file():
                    arcname = f"{new_folder}/{p.relative_to(unpacked).as_posix()}"
                    zf.write(p, arcname)
                    entry_count += 1

        print(json.dumps({
            "archive": str(out_zip.resolve()),
            "bytes": out_zip.stat().st_size,
            "mib": round(out_zip.stat().st_size / (1024 * 1024), 2),
            "sha256": sha256_file(out_zip),
            "manifestFiles": len(new_files),
            "entries": entry_count,
        }, ensure_ascii=False))
    return out_zip


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True, type=Path)
    parser.add_argument("--version", required=True, help="Target GPT-Niang version (e.g. 0.8.45-electron)")
    parser.add_argument("--tag", required=True, help="Release tag (e.g. v1.0.12)")
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--media-source", type=Path, default=None, help="Optional installed/staged version dir to sync 59 media/*.webm, hit-masks.json, and assets/frontidle.png")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    build_gpt_portable_release(args.base, args.version, args.tag, args.out, force=args.force, media_source=args.media_source)


if __name__ == "__main__":
    main()
