"""Helper script to generate realistic synthetic PDF and DOCX sample documents."""

from __future__ import annotations

from pathlib import Path
from docx import Document as DocxDocument
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer


SAMPLE_DIR = Path(__file__).resolve().parent.parent / "sample_dataset"


def create_sample_pdf() -> Path:
    out_path = SAMPLE_DIR / "01_solar_grid_report_2025.pdf"
    doc = SimpleDocTemplate(str(out_path), pagesize=LETTER)
    styles = getSampleStyleSheet()

    story = [
        Paragraph("[SYNTHETIC ACADEMIC TEST DATA - FOR DEMONSTRATION ONLY]", styles["Heading3"]),
        Paragraph("Helios Solar Corp & Grid Integration Annual Report (2025)", styles["Title"]),
        Spacer(1, 12),
        Paragraph(
            "Helios Solar Corp was established in 2010 in Phoenix, Arizona as a utility-scale photovoltaic "
            "manufacturer. Since 2018, the company has partnered with Apex Grid Labs to modernize western grid operations.",
            styles["BodyText"],
        ),
        Spacer(1, 10),
        Paragraph(
            "Dr. Elena Vance serves as Chief Grid Architect at Apex Grid Labs and leads the joint reliability task force. "
            "Under her supervision, the Nevada Solar Corridor project delivers 850 MW of clean grid capacity.",
            styles["BodyText"],
        ),
        PageBreak(),
        Paragraph("Page 2: Performance & Efficiency Metrics", styles["Heading2"]),
        Spacer(1, 8),
        Paragraph(
            "Internal laboratory benchmarks report that Helios Solar Corp Series-X modules achieved 24.8% peak conversion "
            "efficiency during controlled testing in Q4 2024.",
            styles["BodyText"],
        ),
        Spacer(1, 10),
        Paragraph(
            "VoltCore Storage Systems integrated 420 MWh of LFP battery reserves with an average round-trip efficiency "
            "of 91.5% in Tucson, Arizona.",
            styles["BodyText"],
        ),
    ]
    doc.build(story)
    return out_path


def create_sample_docx() -> Path:
    out_path = SAMPLE_DIR / "02_energy_policy_brief.docx"
    doc = DocxDocument()
    doc.add_heading("[SYNTHETIC ACADEMIC TEST DATA - FOR DEMONSTRATION ONLY]", level=3)
    doc.add_heading("Regional Clean Energy Policy & Corporate Registry Brief", level=1)

    doc.add_paragraph(
        "Prepared by the Western Energy Policy Institute in March 2025. This brief summarizes corporate "
        "registrations, grid capacity milestones, and leadership across regional clean-tech operators."
    )
    doc.add_paragraph(
        "According to state incorporation records reviewed in this brief, Helios Solar Corp was established in 2012 "
        "in Austin, Texas before expanding manufacturing operations into Arizona."
    )
    doc.add_paragraph(
        "The Nevada Solar Corridor project delivers 850 MW of clean grid capacity, supporting over 410,000 homes. "
        "Dr. Elena Vance serves as Chief Grid Architect at Apex Grid Labs and coordinates interstate grid compliance."
    )

    table = doc.add_table(rows=3, cols=3)
    table.rows[0].cells[0].text = "Organization"
    table.rows[0].cells[1].text = "Headquarters"
    table.rows[0].cells[2].text = "Key Metric"

    table.rows[1].cells[0].text = "Helios Solar Corp"
    table.rows[1].cells[1].text = "Austin, Texas"
    table.rows[1].cells[2].text = "Established 2012"

    table.rows[2].cells[0].text = "VoltCore Storage Systems"
    table.rows[2].cells[1].text = "Tucson, Arizona"
    table.rows[2].cells[2].text = "91.5% battery efficiency"

    doc.save(str(out_path))
    return out_path


if __name__ == "__main__":
    SAMPLE_DIR.mkdir(parents=True, exist_ok=True)
    p1 = create_sample_pdf()
    p2 = create_sample_docx()
    print(f"Generated: {p1.name}, {p2.name}")
