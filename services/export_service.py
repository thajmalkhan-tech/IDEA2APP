import zipfile
from pathlib import Path


def export_project_zip(source_dir: Path, output_zip: Path) -> Path:
    output_zip.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        for file_path in sorted(source_dir.rglob("*")):
            if not file_path.is_file():
                continue
            if "__pycache__" in file_path.parts or file_path.name == ".env" or file_path.suffix == ".pyc":
                continue
            zf.write(file_path, arcname=file_path.relative_to(source_dir).as_posix())
    return output_zip
