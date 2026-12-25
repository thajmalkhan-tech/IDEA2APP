from pathlib import Path
from fpdf import FPDF
from schemas import FeasibilityReport, ProjectBlueprint


def _clean_line(text: str) -> str:
    """Make text latin-1 safe and prevent fpdf2 whitespace issues."""
    return " ".join(str(text).split()).encode("latin-1", "replace").decode("latin-1")


class BlueprintPDF(FPDF):
    def header(self) -> None:
        self.set_font("Helvetica", "B", 9)
        self.set_text_color(100, 116, 139)
        self.set_x(self.l_margin)
        self.cell(0, 6, "IDEA2APP  |  Project Blueprint", align="R", new_x="LMARGIN", new_y="NEXT")
        self.set_draw_color(226, 232, 240)
        self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
        self.ln(4)

    def footer(self) -> None:
        self.set_y(-12)
        self.set_font("Helvetica", "", 8)
        self.set_text_color(148, 163, 184)
        self.cell(0, 6, f"Page {self.page_no()}", align="C")


def export_blueprint_pdf(
    output_path: Path,
    feasibility: FeasibilityReport,
    blueprint: ProjectBlueprint,
) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)

    pdf = BlueprintPDF(orientation="P", unit="mm", format="A4")
    pdf.set_margins(left=15, top=18, right=15)
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    usable_width = pdf.w - pdf.l_margin - pdf.r_margin

    # Title block
    pdf.set_text_color(15, 23, 42)
    pdf.set_font("Helvetica", "B", 18)
    pdf.set_x(pdf.l_margin)
    pdf.multi_cell(usable_width, 9, _clean_line(blueprint.project_title), align="L")
    pdf.ln(2)

    # Overview
    pdf.set_text_color(51, 65, 85)
    pdf.set_font("Helvetica", "", 10.5)
    pdf.set_x(pdf.l_margin)
    pdf.multi_cell(usable_width, 6, _clean_line(blueprint.overview), align="L")
    pdf.ln(4)

    # Feasibility summary box
    pdf.set_fill_color(241, 245, 249)
    pdf.set_draw_color(203, 213, 225)
    pdf.set_x(pdf.l_margin)
    pdf.set_font("Helvetica", "B", 10.5)
    status_text = "Feasible" if feasibility.is_feasible else "Needs Scope Adjustment"
    pdf.cell(
        usable_width,
        8,
        _clean_line(f"  Feasibility: {status_text}   |   Complexity: {feasibility.complexity}"),
        border=1,
        fill=True,
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.set_x(pdf.l_margin)
    pdf.set_font("Helvetica", "", 10)
    pdf.multi_cell(usable_width, 6, _clean_line(feasibility.summary), border="LRB", fill=False, align="L")
    pdf.ln(4)

    def _add_section(title: str, items: list[str]) -> None:
        if not items:
            return
        # Keep heading with at least the first bullet line
        if pdf.get_y() > pdf.h - 32:
            pdf.add_page()

        pdf.set_x(pdf.l_margin)
        pdf.set_font("Helvetica", "B", 12)
        pdf.set_text_color(30, 41, 59)
        pdf.cell(usable_width, 7, _clean_line(title), new_x="LMARGIN", new_y="NEXT")

        pdf.set_draw_color(99, 102, 241)
        pdf.line(pdf.l_margin, pdf.get_y(), pdf.l_margin + 28, pdf.get_y())
        pdf.ln(2.5)

        pdf.set_font("Helvetica", "", 10)
        pdf.set_text_color(51, 65, 85)
        for item in items:
            pdf.set_x(pdf.l_margin + 3)
            pdf.multi_cell(usable_width - 3, 5.5, _clean_line(f"- {item}"), align="L")
            pdf.ln(0.5)
        pdf.ln(3)

    _add_section("Recommended Scope", feasibility.recommended_scope)
    _add_section("Key Risks", feasibility.key_risks)
    _add_section("Assumptions", feasibility.assumptions)
    _add_section("Target Users", blueprint.target_users)
    _add_section("Core Features", blueprint.core_features)
    _add_section("Database Tables", blueprint.database_tables)
    _add_section("Routes & Pages", blueprint.routes_and_pages)
    _add_section("Folder Structure", blueprint.folder_structure)
    _add_section("Setup Steps", blueprint.setup_steps)

    pdf.output(str(output_path))
    return output_path