from pathlib import Path
from schemas import FileManifest
from utils.file_utils import write_project_files


def materialize_manifest(target_dir: Path, manifest: FileManifest) -> None:
    target_dir.mkdir(parents=True, exist_ok=True)
    files_dict = {
        item.path.lstrip("/"): item.content
        for item in manifest.files
        if item.path and item.path.strip()
    }
    if files_dict:
        write_project_files(target_dir, files_dict)