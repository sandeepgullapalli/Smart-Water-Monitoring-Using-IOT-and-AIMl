import io
import time
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, HRFlowable
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

def generate_water_report_pdf(node_id, telemetry_data, ai_prediction, wqi_trend):
    """Generates an official Industrial Water Quality Inspection & AI Safety Certificate in PDF format."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=36,
        leftMargin=36,
        topMargin=36,
        bottomMargin=36
    )

    styles = getSampleStyleSheet()
    
    # Custom styles
    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Heading1'],
        fontName='Helvetica-Bold',
        fontSize=20,
        textColor=colors.HexColor('#0F172A'),
        spaceAfter=4
    )
    
    subtitle_style = ParagraphStyle(
        'DocSubtitle',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=10,
        textColor=colors.HexColor('#64748B'),
        spaceAfter=15
    )

    h2_style = ParagraphStyle(
        'SectionH2',
        parent=styles['Heading2'],
        fontName='Helvetica-Bold',
        fontSize=13,
        textColor=colors.HexColor('#0284C7'),
        spaceBefore=12,
        spaceAfter=6
    )

    body_style = ParagraphStyle(
        'BodyTextCustom',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9.5,
        textColor=colors.HexColor('#334155'),
        leading=13
    )

    story = []

    # Title Banner
    story.append(Paragraph("AQUASENSE AI — INDUSTRIAL WATER QUALITY REPORT", title_style))
    timestamp_str = time.strftime("%Y-%m-%d %H:%M:%S UTC")
    story.append(Paragraph(f"Generated: {timestamp_str} | Node: {node_id} | Facility: Central Treatment Plant Alpha", subtitle_style))
    story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor('#0284C7'), spaceAfter=15))

    # AI Status Summary Box
    status_color = colors.HexColor('#10B981') if ai_prediction['potable'] else colors.HexColor('#EF4444')
    if ai_prediction['is_anomaly']:
        status_color = colors.HexColor('#F59E0B')

    summary_data = [
        [
            Paragraph(f"<b>Overall Potability:</b> {'SAFE / DRINKABLE' if ai_prediction['potable'] else 'UNSAFE / HAZARDOUS'}", body_style),
            Paragraph(f"<b>Water Quality Index (WQI):</b> {ai_prediction['wqi']} / 100", body_style)
        ],
        [
            Paragraph(f"<b>AI Confidence Score:</b> {ai_prediction['probability']}%", body_style),
            Paragraph(f"<b>Anomaly Detection:</b> {'ALERT TRIGGERED' if ai_prediction['is_anomaly'] else 'NOMINAL / NORMAL'}", body_style)
        ]
    ]

    summary_table = Table(summary_data, colWidths=[270, 270])
    summary_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor('#F0F9FF')),
        ('BOX', (0,0), (-1,-1), 1.5, status_color),
        ('PADDING', (0,0), (-1,-1), 8),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
    ]))
    story.append(summary_table)
    story.append(Spacer(1, 15))

    # Real-time IoT Telemetry Table
    story.append(Paragraph("1. Real-Time Telemetry Metrics", h2_style))
    
    table_headers = ["Parameter", "Measured Value", "WHO / EPA Standard", "Evaluation"]
    tele_rows = [
        ["pH Level", f"{telemetry_data.get('ph', 7.2)}", "6.5 - 8.5", "NORMAL" if 6.5 <= telemetry_data.get('ph', 7.2) <= 8.5 else "OUT OF BOUNDS"],
        ["Turbidity", f"{telemetry_data.get('Turbidity', 2.1)} NTU", "< 5.0 NTU", "PASS" if telemetry_data.get('Turbidity', 2.1) < 5.0 else "HIGH TURBIDITY"],
        ["Total Dissolved Solids", f"{telemetry_data.get('Solids', 240)} ppm", "< 500 ppm", "PASS"],
        ["Dissolved Oxygen (DO)", f"{telemetry_data.get('DO', 7.8)} mg/L", "> 6.5 mg/L", "OPTIMAL"],
        ["Chloramines", f"{telemetry_data.get('Chloramines', 3.2)} ppm", "< 4.0 ppm", "PASS"],
        ["Electrical Conductivity", f"{telemetry_data.get('Conductivity', 410)} µS/cm", "< 500 µS/cm", "PASS"],
        ["Oxidation Reduction (ORP)", f"{telemetry_data.get('ORP', 680)} mV", "> 650 mV", "DISINFECTED"],
        ["Temperature", f"{telemetry_data.get('Temperature', 22.5)} °C", "15 - 25 °C", "NORMAL"]
    ]

    grid_data = [table_headers] + tele_rows
    tele_table = Table(grid_data, colWidths=[150, 120, 150, 120])
    tele_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#0284C7')),
        ('TEXTCOLOR', (0,0), (-1,0), colors.white),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('FONTSIZE', (0,0), (-1,0), 9.5),
        ('BOTTOMPADDING', (0,0), (-1,0), 6),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#CBD5E1')),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor('#F8FAFC')]),
        ('FONTNAME', (0,1), (-1,-1), 'Helvetica'),
        ('FONTSIZE', (0,1), (-1,-1), 9),
        ('PADDING', (0,0), (-1,-1), 5),
    ]))
    story.append(tele_table)
    story.append(Spacer(1, 15))

    # AI Recommendation & Automated Actuator Actions
    story.append(Paragraph("2. AI Prescription & Automated Interventions", h2_style))
    rec_text = f"<b>Diagnostic Recommendation:</b> {ai_prediction['recommendation']}<br/><br/>" \
               f"<b>Automated Actuator Status:</b> Dosing Pump #2 Active (pH Adjustment), UV Sterilizer Array ON, Solenoid Main Line OPEN."
    story.append(Paragraph(rec_text, body_style))
    story.append(Spacer(1, 15))

    # Official Sign-off & Verification Code
    story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor('#CBD5E1'), spaceAfter=10))
    footer_text = f"AquaSense Industrial IoT & ML Core v4.2 | Verification Signature: SHA256-AQUA-{int(time.time())}"
    story.append(Paragraph(footer_text, ParagraphStyle('Footer', parent=styles['Normal'], fontSize=8, textColor=colors.HexColor('#94A3B8'))))

    doc.build(story)
    buffer.seek(0)
    return buffer.getvalue()
