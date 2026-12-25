from typing import List, Optional
from pydantic import BaseModel, Field


class FeasibilityReport(BaseModel):
    is_feasible: bool = Field(
        description="Whether the idea can be built as a software prototype or demo."
    )
    complexity: str = Field(description="Low, Medium, or High.")
    summary: str = Field(description="Short feasibility summary.")
    key_risks: List[str] = Field(default_factory=list)
    assumptions: List[str] = Field(default_factory=list)
    recommended_scope: List[str] = Field(default_factory=list)
    requires_disclaimer: bool = Field(
        default=False,
        description="True if the idea relies on physically, scientifically, or legally impossible real-world claims.",
    )
    disclaimer_reason: str = Field(
        default="",
        description="Short reason why a real-world disclaimer is required.",
    )
    disclaimer_message: str = Field(
        default="",
        description="Clear user-facing disclaimer explaining what is simulated vs. impossible in real life.",
    )


class ProjectBlueprint(BaseModel):
    project_title: str
    overview: str
    preferred_stack: str = Field(default="")
    target_users: List[str] = Field(default_factory=list)
    core_features: List[str] = Field(default_factory=list)
    database_tables: List[str] = Field(default_factory=list)
    routes_and_pages: List[str] = Field(default_factory=list)
    folder_structure: List[str] = Field(default_factory=list)
    setup_steps: List[str] = Field(default_factory=list)


class GeneratedFile(BaseModel):
    path: str = Field(
        description="Relative file path, e.g. app.py, src/Main.java, package.json, templates/index.html."
    )
    content: str = Field(description="Full source code content of the file.")


class FileManifest(BaseModel):
    summary: str = Field(description="Brief description of the generated prototype.")
    files: List[GeneratedFile] = Field(default_factory=list)


class FileUpdate(BaseModel):
    path: str = Field(description="Relative file path to create or overwrite.")
    content: str = Field(description="Complete updated content for the file.")


class ChangePlan(BaseModel):
    change_summary: str
    files_to_update: List[str] = Field(default_factory=list)
    updated_files: List[FileUpdate] = Field(default_factory=list)
    clarifying_questions: Optional[List[str]] = Field(default_factory=list)