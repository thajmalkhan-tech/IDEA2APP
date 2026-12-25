import re
import shutil
import zipfile
from pathlib import Path
from typing import Dict, List, Tuple
from config import UPLOADS_DIR
from utils.file_utils import read_project_files

IGNORED_DIRS = {
    "node_modules",
    "__pycache__",
    ".git",
    ".venv",
    "venv",
    ".next",
    "dist",
    "build",
    "target",
    "__MACOSX",
}


def _has_ignored_dir(rel_path: str) -> bool:
    parts = set(Path(rel_path).parts)
    return bool(parts & IGNORED_DIRS)


def validate_and_extract_zip(uploaded_bytes: bytes, upload_name: str, target_dir: Path) -> Tuple[bool, str, List[str]]:
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", upload_name or "uploaded_project.zip")
    archive_path = UPLOADS_DIR / safe_name
    archive_path.write_bytes(uploaded_bytes)

    if target_dir.exists():
        shutil.rmtree(target_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    resolved_target = target_dir.resolve()

    warnings: List[str] = []
    skipped_ignored = False

    try:
        with zipfile.ZipFile(archive_path, "r") as zf:
            for info in zf.infolist():
                member_name = info.filename.replace("\\", "/")
                if member_name.startswith("/") or ".." in Path(member_name).parts:
                    return False, f"Unsafe path blocked in ZIP: {info.filename}", warnings

                if _has_ignored_dir(member_name):
                    skipped_ignored = True
                    continue

                if ((info.external_attr >> 16) & 0o170000) == 0o120000:
                    return False, f"Symlink entry blocked in ZIP: {info.filename}", warnings

                out_path = (target_dir / member_name).resolve()
                if out_path == resolved_target or not out_path.is_relative_to(resolved_target):
                    return False, f"Path traversal attempt blocked: {info.filename}", warnings

                if info.is_dir():
                    out_path.mkdir(parents=True, exist_ok=True)
                else:
                    out_path.parent.mkdir(parents=True, exist_ok=True)
                    with zf.open(info, "r") as src, open(out_path, "wb") as dst:
                        dst.write(src.read())
    except zipfile.BadZipFile:
        return False, "Invalid or corrupted ZIP archive.", warnings

    if skipped_ignored:
        warnings.append("Skipped dependency/build folders (such as node_modules, dist, build, target, .git, or __pycache__).")

    entries = [p for p in target_dir.iterdir() if p.name not in IGNORED_DIRS]
    if len(entries) == 1 and entries[0].is_dir():
        wrapper = entries[0]
        for child in list(wrapper.iterdir()):
            dest = target_dir / child.name
            if not dest.exists():
                child.rename(dest)
        try:
            wrapper.rmdir()
        except OSError:
            pass
        warnings.append(f"Unwrapped single root folder '{wrapper.name}'.")

    return True, f"Extracted cleanly to {target_dir.name}", warnings


def _detect_stacks(paths: List[str]) -> List[str]:
    lowered = [p.lower() for p in paths]
    stacks: List[str] = []

    if any(p == "package.json" or p.endswith("/package.json") for p in lowered):
        stacks.append("Node/npm")
    if any(
        p.endswith((".java", ".kt", "pom.xml", "build.gradle", "build.gradle.kts"))
        for p in lowered
    ):
        stacks.append("Java/JVM")
    if any(p == "app.py" or p.endswith("/app.py") for p in lowered):
        stacks.append("Python/Flask")
    elif any(p.endswith(".py") for p in lowered):
        stacks.append("Python")
    if any(p.endswith((".html", ".htm")) for p in lowered):
        stacks.append("Static HTML")

    return stacks or ["General/Mixed"]


def inspect_extracted_project(project_dir: Path) -> Dict[str, object]:
    all_read = read_project_files(project_dir)
    files_map = {k: v for k, v in all_read.items() if not _has_ignored_dir(k)}
    paths = sorted(files_map.keys())
    routes: List[str] = []
    for rel_path, content in files_map.items():
        if rel_path.endswith(".py"):
            for match in re.findall(r"""@app\.route\(\s*['"]([^'"]+)['"]""", content):
                routes.append(f"{rel_path}: {match}")

    has_app = "app.py" in paths or any(p.endswith("/app.py") for p in paths)
    has_reqs = "requirements.txt" in paths or any(p.endswith("/requirements.txt") for p in paths)
    has_package_json = "package.json" in paths or any(p.endswith("/package.json") for p in paths)
    has_java = any(
        p.lower().endswith((".java", "pom.xml", "build.gradle", "build.gradle.kts"))
        for p in paths
    )
    detected_stacks = _detect_stacks(paths)

    summary_lines = [
        f"Total files: {len(paths)}",
        f"Detected stacks: {', '.join(detected_stacks)}",
        f"Has app.py: {has_app}",
        f"Has requirements.txt: {has_reqs}",
        f"Has package.json: {has_package_json}",
        f"Has Java/build files: {has_java}",
        f"Files: {', '.join(paths[:30])}",
    ]
    if routes:
        summary_lines.append("Detected routes: " + ", ".join(routes[:20]))

    return {
        "files_map": files_map,
        "paths": paths,
        "routes": routes,
        "detected_stacks": detected_stacks,
        "has_app": has_app,
        "has_reqs": has_reqs,
        "has_package_json": has_package_json,
        "has_java": has_java,
        "summary_text": "\n".join(summary_lines),
    }