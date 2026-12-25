def build_blueprint_prompt(idea_text: str, feasibility_json: str, supported_stack: str) -> str:
    return f"""
You are a senior software architect. Create a clear, practical ProjectBlueprint for the following idea.

Stack guidance:
{supported_stack}

User idea:
{idea_text}

Feasibility report:
{feasibility_json}

Rules:
- If the user requested a specific stack or tools (for example: Java, Spring, Node/npm, React, Go, or static HTML/CSS/JS), honor that stack in `preferred_stack`, `folder_structure`, and `setup_steps`.
- Otherwise, plan around the default Python Flask + HTML/CSS/JS + SQLite stack.
- If `requires_disclaimer` is true in the feasibility report, frame the blueprint as a simulated/demo prototype and note real-world limitations in `overview` and `setup_steps`.
- Define concise `core_features`, `database_tables`, `routes_and_pages`, `folder_structure`, and `setup_steps`.
""".strip()