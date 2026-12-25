import shutil
from pathlib import Path
from config import PROJECTS_DIR
from database import create_project, update_project_plan, add_version
from schemas import FeasibilityReport, ProjectBlueprint, FileManifest, ChangePlan
from services.ai_service import AIService
from services.blueprint_service import export_blueprint_pdf
from services.code_generator import materialize_manifest
from services.validation_service import validate_project_directory
from services.export_service import export_project_zip
from services.zip_service import inspect_extracted_project
from utils.file_utils import read_project_files, write_project_files

_COPY_IGNORE = shutil.ignore_patterns(
    "__pycache__",
    "*.pyc",
    "__MACOSX",
    "node_modules",
    ".git",
    ".venv",
    "venv",
    "target",
)


class WorkflowController:
    def __init__(self) -> None:
        self.ai = AIService()

    def _ai_repair_validation_errors(
        self,
        project_dir: Path,
        errors: list[str],
        context_label: str,
        max_passes: int = 2,
    ) -> tuple[bool, list[str]]:
        current_ok = False
        current_errors = list(errors)

        for _ in range(max_passes):
            if not current_errors:
                return True, []

            files_map = read_project_files(project_dir)
            summary_parts = [f"--- {path} ---\n{content[:2500]}" for path, content in sorted(files_map.items())]
            files_summary = "\n\n".join(summary_parts)
            error_list = "\n".join(f"- {err}" for err in current_errors)

            repair_request = (
                f"Fix ALL validation and HTTP 500 issues for {context_label} while keeping the existing "
                f"theme, colors, and layout intact:\n{error_list}\n\n"
                "Create any missing templates referenced by render_template(...), align url_for(...) endpoints "
                "with actual app.py route functions, add safe GET/POST + .get() + int/None guards, and "
                "include @app.errorhandler(404) and @app.errorhandler(500)."
            )
            plan: ChangePlan = self.ai.plan_edit(repair_request, files_summary)
            if plan.updated_files:
                write_project_files(
                    project_dir,
                    {item.path.lstrip("/"): item.content for item in plan.updated_files},
                )
            current_ok, current_errors = validate_project_directory(project_dir)
            if current_ok:
                return True, []

        return current_ok, current_errors

    def run_analysis_and_blueprint(self, idea_text: str, preferred_stack: str = "") -> dict:
        project_id = create_project(title="Draft Project", idea_text=idea_text)
        prompt_idea = (
            f"{idea_text}\nRequested Tools/Stack: {preferred_stack.strip()}"
            if preferred_stack and preferred_stack.strip() and "Requested Tools/Stack:" not in idea_text
            else idea_text
        )
        feasibility: FeasibilityReport = self.ai.analyse_idea(prompt_idea)
        blueprint: ProjectBlueprint = self.ai.create_blueprint(prompt_idea, feasibility)
        if preferred_stack and preferred_stack.strip() and not blueprint.preferred_stack:
            blueprint = blueprint.model_copy(update={"preferred_stack": preferred_stack.strip()})

        update_project_plan(
            project_id=project_id,
            title=blueprint.project_title,
            feasibility_json=feasibility.model_dump_json(),
            blueprint_json=blueprint.model_dump_json(),
        )

        project_dir = PROJECTS_DIR / f"project_{project_id}"
        project_dir.mkdir(parents=True, exist_ok=True)
        pdf_path = export_blueprint_pdf(project_dir / "blueprint.pdf", feasibility, blueprint)
        (project_dir / "blueprint.json").write_text(blueprint.model_dump_json(indent=2), encoding="utf-8")

        return {
            "project_id": project_id,
            "feasibility": feasibility,
            "blueprint": blueprint,
            "pdf_path": str(pdf_path),
        }

    def generate_and_validate(
        self,
        project_id: int,
        blueprint: ProjectBlueprint,
        version: int = 1,
        preferred_stack: str = "",
    ) -> dict:
        bp = blueprint
        if preferred_stack and preferred_stack.strip() and not bp.preferred_stack:
            bp = bp.model_copy(update={"preferred_stack": preferred_stack.strip()})

        manifest: FileManifest = self.ai.generate_code(bp)
        version_dir = PROJECTS_DIR / f"project_{project_id}" / f"v{version}"
        version_dir.mkdir(parents=True, exist_ok=True)
        materialize_manifest(version_dir, manifest)

        ok, errors = validate_project_directory(version_dir)
        if not ok:
            ok, errors = self._ai_repair_validation_errors(
                version_dir,
                errors,
                context_label=f"{bp.project_title} v{version}",
            )

        status = "validated" if ok else "validation_failed"
        add_version(
            project_id=project_id,
            version_number=version,
            workspace_path=str(version_dir),
            build_status=status,
            test_summary="; ".join(errors) if errors else "All syntax & route checks passed",
        )
        zip_path = export_project_zip(
            version_dir,
            PROJECTS_DIR / f"project_{project_id}" / f"project_{project_id}_v{version}.zip",
        )
        return {
            "project_id": project_id,
            "version": version,
            "manifest": manifest,
            "version_dir": str(version_dir),
            "valid": ok,
            "errors": errors,
            "zip_path": str(zip_path),
        }

    def apply_edit(
        self,
        project_id: int,
        current_version_dir: Path,
        current_version: int,
        change_request: str,
    ) -> dict:
        files_map = read_project_files(current_version_dir)
        summary_parts = [f"--- {path} ---\n{content[:1500]}" for path, content in files_map.items()]
        files_summary = "\n\n".join(summary_parts)

        plan: ChangePlan = self.ai.plan_edit(change_request, files_summary)

        next_version = current_version + 1
        next_dir = PROJECTS_DIR / f"project_{project_id}" / f"v{next_version}"
        if next_dir.exists():
            shutil.rmtree(next_dir)
        shutil.copytree(current_version_dir, next_dir, ignore=_COPY_IGNORE)

        if plan.updated_files:
            write_project_files(
                next_dir,
                {item.path.lstrip("/"): item.content for item in plan.updated_files},
            )

        ok, errors = validate_project_directory(next_dir)
        if not ok:
            ok, errors = self._ai_repair_validation_errors(
                next_dir,
                errors,
                context_label=f"project_{project_id} v{next_version} edit",
            )

        status = "validated" if ok else "validation_failed"
        add_version(
            project_id=project_id,
            version_number=next_version,
            parent_version=current_version,
            change_request=change_request,
            workspace_path=str(next_dir),
            build_status=status,
            test_summary="; ".join(errors) if errors else f"Edit applied: {plan.change_summary}",
        )

        zip_path = export_project_zip(
            next_dir,
            PROJECTS_DIR / f"project_{project_id}" / f"project_{project_id}_v{next_version}.zip",
        )
        return {
            "project_id": project_id,
            "version": next_version,
            "change_plan": plan,
            "version_dir": str(next_dir),
            "valid": ok,
            "errors": errors,
            "zip_path": str(zip_path),
        }

    def register_imported_project(self, title: str, source_desc: str, extracted_dir: Path) -> int:
        project_id = create_project(title=title, idea_text=source_desc)
        v1_dir = PROJECTS_DIR / f"project_{project_id}" / "v1"
        if v1_dir.exists():
            shutil.rmtree(v1_dir)
        shutil.copytree(extracted_dir, v1_dir, ignore=_COPY_IGNORE)
        ok, errors = validate_project_directory(v1_dir)
        add_version(
            project_id=project_id,
            version_number=1,
            workspace_path=str(v1_dir),
            build_status="validated" if ok else "validation_failed",
            test_summary="; ".join(errors) if errors else "Imported existing project baseline",
        )
        export_project_zip(
            v1_dir,
            PROJECTS_DIR / f"project_{project_id}" / f"project_{project_id}_v1.zip",
        )
        return project_id

    def apply_redesign(
        self,
        project_id: int,
        current_version_dir: Path,
        current_version: int,
        redesign_request: str,
        preferred_stack: str = "",
    ) -> dict:
        inspection = inspect_extracted_project(current_version_dir)
        files_map = inspection["files_map"]
        summary_parts = [f"--- {path} ---\n{content[:1500]}" for path, content in files_map.items()]
        files_summary = "\n\n".join(summary_parts)

        stack_note = f" Target stack: {preferred_stack.strip()}." if preferred_stack and preferred_stack.strip() else ""
        plan: ChangePlan = self.ai.plan_redesign(
            project_summary=f"{inspection['summary_text']}{stack_note}",
            redesign_request=redesign_request,
            files_summary=files_summary,
        )

        next_version = current_version + 1
        next_dir = PROJECTS_DIR / f"project_{project_id}" / f"v{next_version}"
        if next_dir.exists():
            shutil.rmtree(next_dir)
        shutil.copytree(current_version_dir, next_dir, ignore=_COPY_IGNORE)

        if plan.updated_files:
            write_project_files(
                next_dir,
                {item.path.lstrip("/"): item.content for item in plan.updated_files},
            )

        ok, errors = validate_project_directory(next_dir)
        if not ok:
            ok, errors = self._ai_repair_validation_errors(
                next_dir,
                errors,
                context_label=f"project_{project_id} v{next_version} redesign",
            )

        status = "validated" if ok else "validation_failed"
        add_version(
            project_id=project_id,
            version_number=next_version,
            parent_version=current_version,
            change_request=redesign_request,
            workspace_path=str(next_dir),
            build_status=status,
            test_summary="; ".join(errors) if errors else f"Redesign applied: {plan.change_summary}",
        )

        zip_path = export_project_zip(
            next_dir,
            PROJECTS_DIR / f"project_{project_id}" / f"project_{project_id}_v{next_version}.zip",
        )
        return {
            "project_id": project_id,
            "version": next_version,
            "change_plan": plan,
            "version_dir": str(next_dir),
            "valid": ok,
            "errors": errors,
            "zip_path": str(zip_path),
        }