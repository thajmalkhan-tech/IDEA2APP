def build_edit_prompt(change_request: str, files_summary: str) -> str:
    return f"""
You are updating an existing Flask + HTML/CSS/JS + SQLite prototype.
Make ONLY the minimal changes required by the user's request while keeping existing routes and data intact.

User change request:
{change_request}

Current project files (truncated summaries):
{files_summary}

Return a ChangePlan JSON object listing `files_to_update` and complete updated file contents inside `updated_files`.
""".strip()
