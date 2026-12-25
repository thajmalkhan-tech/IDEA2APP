def build_redesign_prompt(project_summary: str, redesign_request: str, files_summary: str) -> str:
    return f"""
You are redesigning an uploaded Flask + HTML/CSS/JS + SQLite prototype.

Project summary:
{project_summary}

Redesign request:
{redesign_request}

Current project files:
{files_summary}

Return a ChangePlan JSON object with `change_summary`, `files_to_update`, and complete updated files in `updated_files`.
""".strip()
