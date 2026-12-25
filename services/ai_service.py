import time
from google import genai
from google.genai import types
from config import GEMINI_API_KEY, GEMINI_MODEL, GEMINI_FALLBACK_MODELS, SUPPORTED_STACK
from schemas import FeasibilityReport, ProjectBlueprint, FileManifest, ChangePlan
from prompts.analysis_prompt import build_analysis_prompt
from prompts.blueprint_prompt import build_blueprint_prompt
from prompts.codegen_prompt import build_codegen_prompt
from prompts.edit_prompt import build_edit_prompt
from prompts.redesign_prompt import build_redesign_prompt


class AIService:
    def __init__(self) -> None:
        if not GEMINI_API_KEY:
            raise ValueError("GEMINI_API_KEY is missing. Set it in your .env file.")
        self.client = genai.Client(api_key=GEMINI_API_KEY)
        self.models = []
        for candidate in [GEMINI_MODEL, *GEMINI_FALLBACK_MODELS]:
            if candidate and candidate not in self.models:
                self.models.append(candidate)

    def _generate_structured(self, prompt: str, schema):
        last_error = None
        for model_name in self.models:
            for attempt in range(2):
                try:
                    response = self.client.models.generate_content(
                        model=model_name,
                        contents=prompt,
                        config=types.GenerateContentConfig(
                            response_mime_type="application/json",
                            response_schema=schema,
                            temperature=0.2,
                        ),
                    )
                    raw_text = (getattr(response, "text", None) or "").strip()
                    if not raw_text:
                        raise ValueError("Empty response text from Gemini.")
                    return schema.model_validate_json(raw_text)
                except Exception as exc:
                    last_error = exc
                    err_str = str(exc)
                    is_transient = (
                        "503" in err_str
                        or "UNAVAILABLE" in err_str
                        or "429" in err_str
                        or "JSON" in err_str
                        or "validation error" in err_str.lower()
                        or "Empty response" in err_str
                    )
                    if is_transient and attempt == 0:
                        time.sleep(1.5)
                        continue
                    break
        raise RuntimeError(f"All configured Gemini models failed. Last error: {last_error}") from last_error

    def analyse_idea(self, idea_text: str) -> FeasibilityReport:
        prompt = build_analysis_prompt(idea_text, SUPPORTED_STACK)
        return self._generate_structured(prompt, FeasibilityReport)

    def create_blueprint(self, idea_text: str, feasibility: FeasibilityReport) -> ProjectBlueprint:
        prompt = build_blueprint_prompt(idea_text, feasibility.model_dump_json(indent=2), SUPPORTED_STACK)
        return self._generate_structured(prompt, ProjectBlueprint)

    def generate_code(self, blueprint: ProjectBlueprint) -> FileManifest:
        stack_context = SUPPORTED_STACK
        if getattr(blueprint, "preferred_stack", "").strip():
            stack_context = (
                f"User-requested stack (honor this): {blueprint.preferred_stack.strip()}. "
                f"{SUPPORTED_STACK}"
            )
        prompt = build_codegen_prompt(blueprint.model_dump_json(indent=2), stack_context)
        manifest = self._generate_structured(prompt, FileManifest)
        if not manifest.files:
            raise ValueError("Gemini returned an empty FileManifest.")
        return manifest

    def plan_edit(self, change_request: str, files_summary: str) -> ChangePlan:
        prompt = build_edit_prompt(change_request, files_summary)
        return self._generate_structured(prompt, ChangePlan)

    def plan_redesign(self, project_summary: str, redesign_request: str, files_summary: str) -> ChangePlan:
        prompt = build_redesign_prompt(project_summary, redesign_request, files_summary)
        return self._generate_structured(prompt, ChangePlan)