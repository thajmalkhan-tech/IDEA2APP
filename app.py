import io
import shutil
import sqlite3
import zipfile
from pathlib import Path
import streamlit as st
from config import DB_PATH, PROJECTS_DIR, UPLOADS_DIR
from database import init_db
from services.workflow_controller import WorkflowController
from services.build_runner import start_isolated_preview, stop_active_preview
from services.zip_service import validate_and_extract_zip, inspect_extracted_project
from utils.file_utils import read_project_files

st.set_page_config(page_title="IDEA2APP", layout="wide", initial_sidebar_state="collapsed")
init_db()


def _list_past_projects() -> list[dict]:
    projects_root = Path(PROJECTS_DIR)
    if not projects_root.exists():
        return []

    folder_ids: list[int] = []
    for entry in sorted(projects_root.iterdir(), reverse=True):
        if entry.is_dir() and entry.name.startswith("project_") and entry.name[8:].isdigit():
            folder_ids.append(int(entry.name[8:]))

    if not folder_ids:
        return []

    titles_by_id: dict[int, str] = {}
    db_file = Path(DB_PATH)
    if db_file.exists():
        try:
            with sqlite3.connect(str(db_file)) as conn:
                conn.row_factory = sqlite3.Row
                tables = {
                    r[0]
                    for r in conn.execute(
                        "SELECT name FROM sqlite_master WHERE type='table'"
                    ).fetchall()
                }
                if "projects" in tables:
                    cols = {
                        r[1]
                        for r in conn.execute("PRAGMA table_info(projects)").fetchall()
                    }
                    title_col = (
                        "title"
                        if "title" in cols
                        else ("name" if "name" in cols else ("project_title" if "project_title" in cols else None))
                    )
                    if "id" in cols and title_col:
                        placeholders = ",".join("?" for _ in folder_ids)
                        for rec in conn.execute(
                            f"SELECT id, {title_col} FROM projects WHERE id IN ({placeholders})",
                            folder_ids,
                        ):
                            pid = int(rec["id"])
                            if rec[title_col]:
                                titles_by_id[pid] = str(rec[title_col]).strip()
        except sqlite3.Error:
            pass

    result = []
    for pid in folder_ids:
        proj_dir = projects_root / f"project_{pid}"
        versions = sorted(
            [
                d
                for d in proj_dir.iterdir()
                if d.is_dir() and d.name.startswith("v") and d.name[1:].isdigit()
            ],
            key=lambda p: int(p.name[1:]),
        )
        latest_ver = versions[-1].name if versions else "v1"
        result.append(
            {
                "id": pid,
                "title": titles_by_id.get(pid) or f"Project #{pid}",
                "latest_version": latest_ver,
                "dir": proj_dir,
            }
        )
    return result


def _build_project_zip_bytes(project_info: dict) -> tuple[bytes, str]:
    pid = project_info["id"]
    proj_dir: Path = project_info["dir"]
    latest_ver = project_info["latest_version"]
    zip_name = f"project_{pid}_{latest_ver}.zip"

    preferred_zip = proj_dir / zip_name
    if preferred_zip.exists():
        return preferred_zip.read_bytes(), zip_name

    target_dir = proj_dir / latest_ver if (proj_dir / latest_ver).exists() else proj_dir
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        if target_dir.exists():
            for file_path in sorted(target_dir.rglob("*")):
                if not file_path.is_file():
                    continue
                if "__pycache__" in file_path.parts or file_path.name == "preview.log":
                    continue
                arcname = file_path.relative_to(target_dir)
                zf.write(file_path, arcname=str(arcname))
    buf.seek(0)
    return buf.getvalue(), zip_name


def _delete_projects(project_ids: list[int]) -> None:
    if not project_ids:
        return
    stop_active_preview()

    projects_root = Path(PROJECTS_DIR)
    db_file = Path(DB_PATH)

    for pid in project_ids:
        proj_dir = projects_root / f"project_{pid}"
        if proj_dir.exists():
            shutil.rmtree(proj_dir, ignore_errors=True)

    if db_file.exists():
        try:
            with sqlite3.connect(str(db_file)) as conn:
                tables = [
                    r[0]
                    for r in conn.execute(
                        "SELECT name FROM sqlite_master WHERE type='table'"
                    ).fetchall()
                ]
                placeholders = ",".join("?" for _ in project_ids)
                for tbl in tables:
                    cols = [
                        r[1]
                        for r in conn.execute(f"PRAGMA table_info({tbl})").fetchall()
                    ]
                    if tbl == "projects" and "id" in cols:
                        conn.execute(f"DELETE FROM projects WHERE id IN ({placeholders})", project_ids)
                    elif "project_id" in cols:
                        conn.execute(f"DELETE FROM {tbl} WHERE project_id IN ({placeholders})", project_ids)
                conn.commit()
        except sqlite3.Error:
            pass

    deleted_set = set(project_ids)
    for state_key in ("plan_result", "gen_result", "redesign_result"):
        payload = st.session_state.get(state_key)
        if isinstance(payload, dict) and payload.get("project_id") in deleted_set:
            st.session_state.pop(state_key, None)


title_col, menu_col = st.columns([15, 1])
with title_col:
    st.title("IDEA2APP — From Plain-Language Idea to Working Prototype")
with menu_col:
    st.write("")
    with st.popover("⋮"):
        st.caption("Saved Projects")
        past_projects = _list_past_projects()
        st.caption(f"Saved folders: {len(past_projects)}")

        selected_projects: list[dict] = []
        if not past_projects:
            st.info("No saved projects found.")
        else:
            for proj in past_projects:
                pid = proj["id"]
                checked = st.checkbox(
                    f"#{pid} — {proj['title']}",
                    key=f"history_select_{pid}",
                )
                if checked:
                    selected_projects.append(proj)

            selected_count = len(selected_projects)
            if selected_count == 1:
                chosen_proj = selected_projects[0]
                zip_bytes, zip_filename = _build_project_zip_bytes(chosen_proj)
                st.download_button(
                    "Download ZIP",
                    data=zip_bytes,
                    file_name=zip_filename,
                    mime="application/zip",
                    key=f"history_download_{chosen_proj['id']}",
                )
                if st.button("Delete Selected", type="primary", key="history_delete_one"):
                    _delete_projects([chosen_proj["id"]])
                    st.rerun()
            elif selected_count >= 2:
                st.caption(f"{selected_count} projects selected (select 1 project to download).")
                if st.button(
                    f"Delete Selected ({selected_count})",
                    type="primary",
                    key="history_delete_many",
                ):
                    _delete_projects([p["id"] for p in selected_projects])
                    st.rerun()

mode = st.radio("Choose Workflow", ["Create New", "Existing Project"], horizontal=True)


def run_preview(target_dir: Path) -> tuple[bool, str]:
    preview_res = start_isolated_preview(target_dir)
    if not isinstance(preview_res, tuple) or len(preview_res) != 2:
        return False, "Preview runner returned no status (check start_isolated_preview return values)."
    return preview_res


def _needs_real_world_disclaimer(feasibility, idea_text: str) -> bool:
    if getattr(feasibility, "requires_disclaimer", False):
        return True
    lowered = idea_text.lower()
    impossible_terms = (
        "ticket to moon",
        "tickets to moon",
        "going to moon",
        "go to the moon",
        "moon ticket",
        "teleport",
        "time machine",
        "perpetual motion",
    )
    return any(term in lowered for term in impossible_terms)


if mode == "Create New":
    input_mode = st.radio(
        "Step 1: Provide your idea",
        ["Write Requirement", "Upload Idea PDF"],
        horizontal=True,
        key="create_input_mode",
    )

    idea = ""
    if input_mode == "Write Requirement":
        idea = st.text_area(
            "Describe your software idea",
            placeholder="Example: Build a college attendance management system where teachers mark attendance and students view records.",
            height=120,
        )
    else:
        uploaded_pdf = st.file_uploader("Upload idea PDF", type=["pdf"], key="create_pdf_uploader")
        if uploaded_pdf is not None:
            idea = f"Uploaded Idea PDF: {uploaded_pdf.name}"

    meta_col1, meta_col2 = st.columns(2)
    with meta_col1:
        project_title_input = st.text_input(
            "Project Title (optional)",
            placeholder="Example: Campus Attendance Portal",
            key="create_project_title_input",
        )
    with meta_col2:
        preferred_stack_input = st.text_input(
            "Preferred Tools / Stack (optional)",
            placeholder="Example: Python + Flask + SQLite, Java + Spring, Node/npm, HTML/CSS/JS",
            key="create_preferred_stack_input",
        )

    if st.button("Analyse Idea & Generate Blueprint", type="primary"):
        if not idea.strip():
            st.warning("Please enter an idea or upload a PDF first.")
        else:
            with st.spinner("Analysing feasibility and generating blueprint..."):
                try:
                    controller = WorkflowController()
                    combined_idea = idea.strip()
                    if project_title_input.strip():
                        combined_idea = f"Title: {project_title_input.strip()}\nIdea: {combined_idea}"
                    if preferred_stack_input.strip():
                        combined_idea = f"{combined_idea}\nRequested Tools/Stack: {preferred_stack_input.strip()}"

                    result = controller.run_analysis_and_blueprint(combined_idea)
                    result["project_title_override"] = project_title_input.strip()
                    result["preferred_stack"] = preferred_stack_input.strip()
                    st.session_state["plan_result"] = result
                    st.session_state["disclaimer_approved"] = False
                except Exception as exc:
                    st.error(f"Error: {exc}")

    if "plan_result" in st.session_state:
        res = st.session_state["plan_result"]
        feas = res["feasibility"]
        bp = res["blueprint"]
        display_title = res.get("project_title_override") or bp.project_title

        needs_gate = _needs_real_world_disclaimer(feas, idea)
        approved = bool(st.session_state.get("disclaimer_approved", False))

        if needs_gate and not approved:
            st.warning("Real-World Feasibility Disclaimer Required")
            msg = (
                getattr(feas, "disclaimer_message", "").strip()
                or getattr(feas, "disclaimer_reason", "").strip()
                or (
                    "This request involves real-world claims that are physically, scientifically, "
                    "or legally impossible right now. IDEA2APP can only generate a simulated UI/demo "
                    "prototype—not an operational real-world service."
                )
            )
            st.write(msg)
            allow_sim = st.checkbox(
                "I understand this is only a simulated/demo prototype and want to proceed",
                key="disclaimer_confirm_checkbox",
            )
            if st.button("Proceed Anyway", type="primary", disabled=not allow_sim, key="proceed_disclaimer_btn"):
                st.session_state["disclaimer_approved"] = True
                st.rerun()
        else:
            st.subheader(f"Step 2: Blueprint — {display_title}")
            if res.get("preferred_stack"):
                st.caption(f"Requested Stack: `{res['preferred_stack']}`")

            col1, col2 = st.columns(2)
            with col1:
                st.markdown("**Feasibility Report**")
                st.json(feas.model_dump())
            with col2:
                st.markdown("**Project Blueprint**")
                st.json(bp.model_dump())

            pdf_file = Path(res["pdf_path"])
            if pdf_file.exists():
                st.download_button(
                    "Download Blueprint PDF",
                    data=pdf_file.read_bytes(),
                    file_name=f"{display_title.replace(' ', '_')}_Blueprint.pdf",
                    mime="application/pdf",
                )

            if st.button("Start Code"):
                with st.spinner("Generating project structure and code..."):
                    try:
                        controller = WorkflowController()
                        bp_to_use = bp.model_copy(
                            update={
                                "project_title": display_title,
                                "preferred_stack": res.get("preferred_stack") or bp.preferred_stack,
                            }
                        )
                        gen = controller.generate_and_validate(res["project_id"], bp_to_use)
                        st.session_state["gen_result"] = gen
                        st.session_state["active_version_num"] = gen.get("version", 1)
                        st.session_state["show_edit_box"] = False
                        if not gen.get("valid", True):
                            st.warning(
                                "Generated code has syntax/validation warnings: "
                                + "; ".join(gen.get("errors", []))
                            )
                    except Exception as exc:
                        st.error(f"Code generation error: {exc}")

    if "gen_result" in st.session_state:
        gen = dict(st.session_state["gen_result"])
        st.subheader("Step 3: AI Code Generation Studio")

        project_root = Path(PROJECTS_DIR) / f"project_{gen['project_id']}"
        available_versions = (
            sorted(
                [
                    p.name
                    for p in project_root.iterdir()
                    if p.is_dir() and p.name.startswith("v") and p.name[1:].isdigit()
                ],
                key=lambda name: int(name[1:]),
            )
            if project_root.exists()
            else [f"v{int(gen.get('version', 1))}"]
        )

        current_ver_num = int(st.session_state.get("active_version_num", gen.get("version", 1)))
        current_ver_label = f"v{current_ver_num}"
        default_idx = (
            available_versions.index(current_ver_label)
            if current_ver_label in available_versions
            else len(available_versions) - 1
        )

        chosen_ver = st.selectbox(
            "Active Version (Rollback / Inspect)",
            available_versions,
            index=default_idx,
            key="step3_active_version_select",
        )
        active_ver_num = int(chosen_ver[1:])
        active_ver_dir = project_root / chosen_ver
        st.session_state["active_version_num"] = active_ver_num

        view = st.selectbox(
            "Select Studio View",
            ["Full File Structure", "Frontend", "Backend", "Full Code"],
            key="studio_view_select",
        )

        files_map = read_project_files(active_ver_dir)
        all_paths = sorted(files_map.keys())

        if view == "Full File Structure":
            st.markdown(f"**Project File Structure (`{active_ver_dir.name}` — {len(all_paths)} files)**")
            if all_paths:
                st.code("\n".join(all_paths), language="text")
            else:
                st.warning(f"No files found in `{active_ver_dir}`.")

        elif view == "Frontend":
            filtered = {
                p: code
                for p, code in files_map.items()
                if p.lower().endswith((".html", ".htm", ".css", ".js", ".jsx", ".ts", ".tsx", ".json"))
                or "templates/" in p.lower()
                or "static/" in p.lower()
            }
            if filtered:
                selected = st.selectbox("Inspect Frontend File", sorted(filtered.keys()), key="fe_file_select")
                st.code(filtered[selected])
            else:
                st.info(f"No frontend files found among {len(all_paths)} generated files.")

        elif view == "Backend":
            filtered = {
                p: code
                for p, code in files_map.items()
                if p.lower().endswith(
                    (".py", ".java", ".kt", ".go", ".rs", ".sql", ".txt", ".toml", ".cfg", ".ini", ".env.example", ".xml", ".gradle")
                )
            }
            if filtered:
                selected = st.selectbox("Inspect Backend File", sorted(filtered.keys()), key="be_file_select")
                lang = "python" if selected.endswith(".py") else ("java" if selected.endswith(".java") else None)
                st.code(filtered[selected], language=lang)
            else:
                st.info(f"No backend files found among {len(all_paths)} generated files.")

        elif view == "Full Code":
            if files_map:
                selected = st.selectbox("Inspect Any File", all_paths, key="full_file_select")
                st.code(files_map[selected])
            else:
                st.warning(f"No files found in `{active_ver_dir}`.")

        if "last_edit_status" in st.session_state:
            st.info(st.session_state["last_edit_status"])

        if "show_edit_box" not in st.session_state:
            st.session_state["show_edit_box"] = False

        chosen_zip = project_root / f"project_{gen['project_id']}_{chosen_ver}.zip"
        if view == "Full Code":
            c1, c2, c3 = st.columns(3)
            with c1:
                if st.button("Build & Preview", key="build_preview_btn"):
                    ok, msg = run_preview(active_ver_dir)
                    if ok:
                        st.success(f"Preview running ({chosen_ver}): {msg}")
                    else:
                        st.error(msg)
            with c2:
                if chosen_zip.exists():
                    st.download_button(
                        "Download Prototype ZIP",
                        data=chosen_zip.read_bytes(),
                        file_name=chosen_zip.name,
                        mime="application/zip",
                        key="download_zip_btn",
                    )
            with c3:
                if st.button("Edit", key="toggle_edit_btn"):
                    st.session_state["show_edit_box"] = not st.session_state["show_edit_box"]
                    st.rerun()
        else:
            c1, c2 = st.columns(2)
            with c1:
                if chosen_zip.exists():
                    st.download_button(
                        "Download Prototype ZIP",
                        data=chosen_zip.read_bytes(),
                        file_name=chosen_zip.name,
                        mime="application/zip",
                        key="download_zip_btn",
                    )
            with c2:
                if st.button("Edit", key="toggle_edit_btn"):
                    st.session_state["show_edit_box"] = not st.session_state["show_edit_box"]
                    st.rerun()

        if st.session_state["show_edit_box"]:
            st.markdown("---")
            st.markdown(f"**Edit Prototype ({chosen_ver})**")
            edit_request = st.text_area(
                "Describe what you want to change",
                placeholder="Example: Change navbar color to dark blue and add a reset button.",
                height=90,
                key="edit_prototype_input",
            )
            apply_col, cancel_col = st.columns([1, 1])
            with apply_col:
                if st.button("Apply Edit & Rebuild", type="primary", key="apply_edit_btn"):
                    if not edit_request.strip():
                        st.warning("Please type what you want to change first.")
                    else:
                        with st.spinner("Applying edit and creating new version..."):
                            try:
                                controller = WorkflowController()
                                updated = controller.apply_edit(
                                    project_id=gen["project_id"],
                                    current_version_dir=active_ver_dir,
                                    current_version=active_ver_num,
                                    change_request=edit_request.strip(),
                                )
                                st.session_state["gen_result"] = updated
                                st.session_state["active_version_num"] = updated["version"]
                                st.session_state["show_edit_box"] = False
                                updated_list = ", ".join(updated["change_plan"].files_to_update) or "none reported"
                                st.session_state["last_edit_status"] = (
                                    f"Saved v{updated['version']}: {updated['change_plan'].change_summary} "
                                    f"(Updated files: {updated_list})"
                                )
                                st.rerun()
                            except Exception as exc:
                                st.error(f"Edit failed: {exc}")
            with cancel_col:
                if st.button("Cancel", key="cancel_edit_btn"):
                    st.session_state["show_edit_box"] = False
                    st.rerun()

else:
    st.subheader("Existing Project — Inspect & Redesign")
    uploaded = st.file_uploader(
        "Upload project ZIP (npm/Node, Java, Python/Flask, or static HTML)",
        type=["zip"],
        key="existing_zip_uploader",
    )
    redesign_req = st.text_area(
        "Describe the redesign, stack upgrade, or feature changes you want",
        placeholder="Example: Upgrade this npm/HTML project with a cleaner dashboard, dark/light toggle, and REST/CSV export.",
        height=100,
        key="existing_redesign_input",
    )

    if st.button("Inspect & Redesign", type="primary", key="inspect_redesign_btn"):
        if not uploaded:
            st.warning("Please upload a .zip file first.")
        elif not redesign_req.strip():
            st.warning("Please describe the redesign changes you want.")
        else:
            with st.spinner("Validating ZIP, inspecting files, and planning redesign..."):
                try:
                    extract_dir = Path(UPLOADS_DIR) / f"extracted_{Path(uploaded.name).stem}"
                    ok_zip, zip_msg, zip_warnings = validate_and_extract_zip(
                        uploaded.getvalue(), uploaded.name, extract_dir
                    )
                    if not ok_zip:
                        st.error(zip_msg)
                    else:
                        for w in zip_warnings:
                            st.info(w)

                        info = inspect_extracted_project(extract_dir)
                        st.markdown("**Extracted Project Inspection**")
                        st.text(info["summary_text"])

                        controller = WorkflowController()
                        project_id = controller.register_imported_project(
                            title=f"Redesign: {Path(uploaded.name).stem}",
                            source_desc=f"Uploaded ZIP: {uploaded.name} | Request: {redesign_req.strip()}",
                            extracted_dir=extract_dir,
                        )
                        v1_dir = Path(PROJECTS_DIR) / f"project_{project_id}" / "v1"
                        redesigned = controller.apply_redesign(
                            project_id=project_id,
                            current_version_dir=v1_dir,
                            current_version=1,
                            redesign_request=redesign_req.strip(),
                        )
                        st.session_state["redesign_result"] = redesigned
                        st.session_state["redesign_active_ver"] = redesigned["version"]
                        st.success(
                            f"Created v{redesigned['version']}: {redesigned['change_plan'].change_summary}"
                        )
                except Exception as exc:
                    st.error(f"Redesign failed: {exc}")

    if "redesign_result" in st.session_state:
        r_res = dict(st.session_state["redesign_result"])
        r_project_root = Path(PROJECTS_DIR) / f"project_{r_res['project_id']}"
        r_versions = (
            sorted(
                [
                    p.name
                    for p in r_project_root.iterdir()
                    if p.is_dir() and p.name.startswith("v") and p.name[1:].isdigit()
                ],
                key=lambda name: int(name[1:]),
            )
            if r_project_root.exists()
            else [f"v{int(r_res.get('version', 2))}"]
        )

        cur_r_ver = int(st.session_state.get("redesign_active_ver", r_res.get("version", 2)))
        cur_r_label = f"v{cur_r_ver}"
        r_idx = r_versions.index(cur_r_label) if cur_r_label in r_versions else len(r_versions) - 1

        chosen_r_ver = st.selectbox(
            "Redesigned Version",
            r_versions,
            index=r_idx,
            key="redesign_version_select",
        )
        chosen_r_dir = r_project_root / chosen_r_ver
        st.session_state["redesign_active_ver"] = int(chosen_r_ver[1:])

        r_files = read_project_files(chosen_r_dir)
        if r_files:
            r_selected = st.selectbox("Inspect Redesigned File", sorted(r_files.keys()), key="redesign_file_select")
            st.code(r_files[r_selected])

        rc1, rc2 = st.columns(2)
        with rc1:
            if st.button("Build & Preview Redesigned App", key="redesign_preview_btn"):
                ok, msg = run_preview(chosen_r_dir)
                if ok:
                    st.success(f"Redesigned preview running ({chosen_r_ver}): {msg}")
                else:
                    st.error(msg)
        with rc2:
            r_zip = r_project_root / f"project_{r_res['project_id']}_{chosen_r_ver}.zip"
            if r_zip.exists():
                st.download_button(
                    "Download Redesigned ZIP",
                    data=r_zip.read_bytes(),
                    file_name=r_zip.name,
                    mime="application/zip",
                    key="redesign_download_btn",
                )