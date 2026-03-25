from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib import colors
from reportlab.lib.units import inch
import io
from datetime import datetime

def generate_decision_memo(
    question: str,
    runway_result: dict,
    simulation_result: dict,
    policy_result: dict,
    final_answer: str
) -> bytes:
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter)
    styles = getSampleStyleSheet()
    story = []

    # Header
    story.append(Paragraph("AI-BOSS Decision Memo", styles["Title"]))
    story.append(Paragraph(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}", styles["Normal"]))
    story.append(Spacer(1, 0.3*inch))

    # Question
    story.append(Paragraph("Question Asked", styles["Heading2"]))
    story.append(Paragraph(question, styles["Normal"]))
    story.append(Spacer(1, 0.2*inch))

    # Runway Summary
    story.append(Paragraph("Financial Summary", styles["Heading2"]))
    
    runway_data = [
        ["Metric", "Value"],
        ["Runway", f"{runway_result.get('runway_months', 'N/A')} months"],
        ["Available Cash", f"${runway_result.get('available_cash', 0):,.0f}"],
        ["Risk Level", runway_result.get('risk_level', 'N/A').upper()],
        ["Calculation", runway_result.get('calculation', 'N/A')]
    ]
    
    runway_table = Table(runway_data, colWidths=[2*inch, 4*inch])
    runway_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.black),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('GRID', (0, 0), (-1, -1), 1, colors.grey),
        ('PADDING', (0, 0), (-1, -1), 8),
    ]))
    story.append(runway_table)
    story.append(Spacer(1, 0.2*inch))

    # Simulation if exists
    if simulation_result:
        story.append(Paragraph("Scenario Simulation", styles["Heading2"]))
        sim_data = [
            ["Before", "After", "Impact"],
            [
                f"{simulation_result.get('current_runway', 'N/A')} months",
                f"{simulation_result.get('new_runway', 'N/A')} months",
                f"{simulation_result.get('impact', 'N/A')} months"
            ]
        ]
        sim_table = Table(sim_data, colWidths=[2*inch, 2*inch, 2*inch])
        sim_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
            ('GRID', (0, 0), (-1, -1), 1, colors.grey),
            ('PADDING', (0, 0), (-1, -1), 8),
        ]))
        story.append(sim_table)
        story.append(Spacer(1, 0.2*inch))

    # Policy result
    story.append(Paragraph("Policy Check", styles["Heading2"]))
    allowed = policy_result.get("allowed", True)
    status = "✓ ALLOWED" if allowed else "✗ BLOCKED"
    color = "green" if allowed else "red"
    story.append(Paragraph(f"<font color='{color}'>{status}</font>", styles["Normal"]))
    
    for v in policy_result.get("violations", []):
        story.append(Paragraph(f"• {v['message']}", styles["Normal"]))
    story.append(Spacer(1, 0.2*inch))

    # AI Recommendation
    story.append(Paragraph("AI-BOSS Recommendation", styles["Heading2"]))
    story.append(Paragraph(final_answer, styles["Normal"]))

    doc.build(story)
    return buffer.getvalue()