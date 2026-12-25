# IDEA2APP

**Turn software ideas into application prototypes with AI.**

IDEA2APP is an AI-powered application builder. It helps turn a plain-language idea into a feasibility report, a structured project blueprint, and a generated code prototype. It also lets users upload an existing project ZIP, inspect its files, and request AI-assisted edits or redesigns.

> **Project status:** Active development. The repository is evolving, so some workflows and supported project types may change.

## Core features

- **Idea analysis:** Review an idea and generate a feasibility report.
- **Project blueprint:** Create a structured plan with project details, requirements, and a proposed technical direction.
- **Blueprint export:** Download the generated blueprint as a PDF.
- **AI code generation:** Generate a project file structure and source code from the blueprint.
- **Code validation:** Run project checks and attempt AI-assisted fixes when validation issues are found.
- **Preview and export:** Launch an isolated preview for generated projects and download the project as a ZIP.
- **Version history:** Keep project versions so changes can be inspected and older versions can be selected.
- **Existing project import:** Upload a project ZIP, inspect its files and detected stack, then request AI-assisted edits or redesigns.
- **Project download:** Export updated project versions as ZIP files.

## Main workflows

### 1. Create New

1. Enter a software idea or upload an idea PDF.
2. Optionally add a project title and preferred technology stack.
3. Generate the feasibility report and project blueprint.
4. Download the blueprint PDF.
5. Generate the application code.
6. Review the file structure or inspect frontend and backend files.
7. Validate the generated project, launch its preview, and download the ZIP.

**Workflow:** Idea → Feasibility Analysis → Blueprint → Code Generation → Validation → Preview → ZIP Export

### 2. Existing Project

1. Upload an existing project as a ZIP file.
2. IDEA2APP extracts and inspects the project files.
3. Review the detected project structure and technology stack.
4. Submit a request to edit or redesign the project with AI.
5. Review the updated version and its validation result.
6. Preview and export the updated project.

**Workflow:** ZIP Upload → Project Inspection → AI Edit / Redesign → Validation → Preview → ZIP Export

The ZIP importer blocks unsafe archive paths and skips common dependency or build folders such as `.git`, `.venv`, `node_modules`, and `__pycache__`.

## How the AI workflow works

IDEA2APP uses Google's Gemini API through the Google Gen AI Python SDK.

- Idea analysis produces a structured feasibility report.
- Blueprint generation turns the idea and feasibility result into a project plan.
- Code generation creates a structured file manifest.
- Edit and redesign requests use the existing project files as context.
- Pydantic schemas are used to validate structured AI responses.
- Configured fallback model names can be used if a model request fails.

A Gemini API key is required for AI-powered features.

## Technology stack

| Area | Technology |
|---|---|
| Main application interface | Streamlit |
| Application logic | Python |
| AI integration | Google Gemini API, Google Gen AI SDK |
| Data validation | Pydantic |
| Local project database | SQLite |
| PDF generation | fpdf2 |
| Configuration | python-dotenv |
| Generated default app stack | Python, Flask, HTML, CSS, JavaScript, SQLite |

IDEA2APP can also work with user-requested stacks during code generation and existing-project workflows, depending on the request and project files.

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
│   ├── ai_service.py
│   ├── blueprint_service.py
│   ├── build_runner.py
│   ├── code_generator.py
│   ├── export_service.py
│   ├── validation_service.py
│   ├── workflow_controller.py
│   └── zip_service.py
├── utils/
└── workspace/
    ├── projects/
    └── uploads/
```

Generated projects and local application data are stored under `workspace/`. This folder is created by the application when it runs.

## Installation and setup

### Requirements

- Python 3.10 or newer
- A Google Gemini API key
- Internet access for Gemini API requests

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
.venv\\Scripts\\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Add your Gemini API key

Create a file named `.env` in the project root:

```env
GEMINI_API_KEY=your_gemini_api_key
```

Keep your real API key private. Do not commit the `.env` file to GitHub.

### 5. Run IDEA2APP

```bash
streamlit run app.py
```

Streamlit will show the local address for opening the application in your browser.

## Current development notes

- IDEA2APP is under active development.
- AI output can need review and correction. Generated code should be tested before real use.
- Preview support depends on the generated project's framework and runtime requirements.
- Do not upload projects that contain secrets, private keys, passwords, or other sensitive data.

## Author

**Thajmal Khan**  
[GitHub](https://github.com/thajmalkhan-tech) · [Portfolio](https://thajmal-profile.netlify.app/)
