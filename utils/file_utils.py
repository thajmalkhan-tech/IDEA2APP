from pathlib import Path
from typing import Dict


def write_project_files(base_dir: Path, files: Dict[str, str]) -> None:
    base_dir.mkdir(parents=True, exist_ok=True)
    base_resolved = base_dir.resolve()
    for rel_path, content in files.items():
        clean_rel = rel_path.lstrip("/").replace("\\", "/")
        target = (base_dir / clean_rel).resolve()
        if not str(target).startswith(str(base_resolved)):
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")


def read_project_files(base_dir: Path) -> Dict[str, str]:
    result: Dict[str, str] = {}
    if not base_dir.exists():
        return result
    for file_path in sorted(base_dir.rglob("*")):
        if not file_path.is_file():
            continue
        parts = set(file_path.parts)
        if "__pycache__" in parts or file_path.name.startswith(".") or file_path.suffix == ".pyc":
            continue
        rel_key = file_path.relative_to(base_dir).as_posix()
        try:
            result[rel_key] = file_path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            result[rel_key] = file_path.read_text(encoding="utf-8", errors="replace")
    return result
