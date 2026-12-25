# IDEA2APP

**Turn software ideas into application prototypes with AI.**

IDEA2APP is an AI-assisted application builder. It helps turn a plain-language idea into a feasibility report, a structured project blueprint, and a generated code prototype. It also supports importing an existing project ZIP for inspection and AI-assisted edits or redesigns.

> **Project status:** Active development. This repository's current default branch is `wip/bugfix`. Features, supported project types, and preview behavior may change while development continues.

## What it does

- **Analyse an idea:** Generate a feasibility report and review project requirements.
- **Plan the project:** Create a structured blueprint with requirements and a proposed technical direction.
- **Export the blueprint:** Download the generated plan as a PDF.
- **Generate code:** Create a project file structure and source code from the blueprint.
- **Validate projects:** Run available project checks and attempt AI-assisted fixes.
- **Preview and export:** Launch supported project previews and download generated projects as ZIP files.
- **Import existing projects:** Upload a project ZIP, inspect its structure and detected stack, then request AI-assisted edits or redesigns.
- **Review versions:** Keep project versions so earlier outputs can be inspected or selected.

## Main workflows

### Create New

1. Enter a software idea or upload an idea PDF.
2. Add an optional project title and preferred technology stack.
3. Generate the feasibility report and project blueprint.
4. Review or download the blueprint PDF.
5. Generate the application code.
6. Inspect the generated files.
7. Run available validation checks, preview supported projects, and export the ZIP.

**Workflow:** Idea → Feasibility → Blueprint → Code Generation → Validation → Preview → ZIP Export

### Existing Project

1. Upload an existing project as a ZIP file.
2. Let IDEA2APP extract and inspect the project.
3. Review the detected file structure and technology stack.
4. Request an AI-assisted edit or redesign.
5. Review the updated version and validation result.
6. Preview supported projects and export the updated ZIP.

**Workflow:** ZIP Upload → Project Inspection → AI Edit / Redesign → Validation → Preview → ZIP Export

The ZIP importer blocks unsafe archive paths and skips common dependency or build folders such as `.git`, `.venv`, `node_modules`, and `__pycache__`.

## AI workflow

IDEA2APP uses Google's Gemini API through the Google Gen AI Python SDK.

- Idea analysis creates a structured feasibility report.
- Blueprint generation turns the idea and analysis into a project plan.
- Code generation creates a structured file manifest.
- Edit and redesign requests use imported project files as context.
- Pydantic schemas validate structured AI responses.
- Configured fallback model names can be used when a model request fails.

A Gemini API key is required for AI-powered features.

## Technology stack

| Area | Technology |
|---|---|
| Main application interface | Streamlit |
| Application logic | Python |
| AI integration | Google Gemini API, Google Gen AI SDK |
| Data validation | Pydantic |
| Local database | SQLite |
| PDF generation | fpdf2 |
| Configuration | python-dotenv |
| Default generated app stack | Python, Flask, HTML, CSS, JavaScript, SQLite |

Other stacks may be requested during code generation or detected during existing-project import. Support depends on the project and its runtime requirements.

## Project structure

```text
IDEA2APP/
├── app.py
├── config.py
├── database.py
├── schemas.py
├── requirements.txt
├── prompts/
├── services/
├── utils/
└── workspace/
    ├── projects/
    └── uploads/
```

Generated projects and local application data are stored under `workspace/`. The application creates this folder when needed.

## Installation

### Requirements

- Python 3.10 or newer
- Google Gemini API key
- Internet access for Gemini requests

### 1. Clone the repository

```bash
git clone https://github.com/thajmalkhan-tech/IDEA2APP.git
cd IDEA2APP
```

### 2. Create and activate a virtual environment

**macOS / Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

**Windows**

```powershell
python -m venv .venv
.venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure the API key

Create a `.env` file in the project root:

```env
GEMINI_API_KEY=your_gemini_api_key
```

Never commit your real API key.

### 5. Run IDEA2APP

```bash
streamlit run app.py
```

Streamlit will print a local URL. Open it in your browser.

## Current limitations and safe use

- IDEA2APP is under active development.
- AI-generated code can contain errors. Review and test it before use.
- Preview support depends on the generated project's framework and runtime needs.
- Do not upload projects that contain passwords, API keys, private keys, or other secrets.
- A successful code-generation response does not guarantee that the generated application is production-ready.

## Author

**Thajmal Khan**  
[GitHub](https://github.com/thajmalkhan-tech) · [Portfolio](https://thajmal-profile.netlify.app/) · [LinkedIn](https://www.linkedin.com/in/thajmalkhan/)
