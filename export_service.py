from reportlab.lib.pagesizes import letter, A4
from reportlab.lib import colors
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from io import BytesIO
import json
from datetime import datetime

class ExportService:
    """Service for exporting data to various formats"""
    
    @staticmethod
    def generate_assignment_pdf(assignment: dict) -> bytes:
        """Generate PDF for an assignment"""
        buffer = BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=letter)
        styles = getSampleStyleSheet()
        story = []
        
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=24,
            textColor=colors.HexColor('#6B46C1'),
            spaceAfter=30,
            alignment=TA_CENTER
        )
        
        story.append(Paragraph(assignment['topic'], title_style))
        story.append(Spacer(1, 0.2*inch))
        
        if assignment.get('ai_generated'):
            ai_badge = ParagraphStyle(
                'AIBadge',
                parent=styles['Normal'],
                fontSize=10,
                textColor=colors.HexColor('#8B5CF6'),
                alignment=TA_CENTER
            )
            story.append(Paragraph('🤖 AI Generated', ai_badge))
            story.append(Spacer(1, 0.3*inch))
        
        content_style = ParagraphStyle(
            'Content',
            parent=styles['Normal'],
            fontSize=11,
            leading=16,
            spaceAfter=12
        )
        
        for paragraph in assignment['content'].split('\n\n'):
            if paragraph.strip():
                story.append(Paragraph(paragraph.replace('\n', '<br/>'), content_style))
                story.append(Spacer(1, 0.1*inch))
        
        doc.build(story)
        buffer.seek(0)
        return buffer.read()
    
    @staticmethod
    def generate_resume_pdf(resume: dict) -> bytes:
        """Generate PDF for a resume"""
        buffer = BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=letter, topMargin=0.5*inch)
        styles = getSampleStyleSheet()
        story = []
        
        title_style = ParagraphStyle(
            'ResumeTitle',
            parent=styles['Heading1'],
            fontSize=20,
            textColor=colors.HexColor('#2563EB'),
            spaceAfter=20,
            alignment=TA_CENTER
        )
        
        story.append(Paragraph(resume['name'], title_style))
        story.append(Spacer(1, 0.2*inch))
        
        content_style = ParagraphStyle(
            'ResumeContent',
            parent=styles['Normal'],
            fontSize=10,
            leading=14
        )
        
        for line in resume['content'].split('\n'):
            if line.strip():
                story.append(Paragraph(line.replace('*', ''), content_style))
        
        doc.build(story)
        buffer.seek(0)
        return buffer.read()
    
    @staticmethod
    def generate_invoice_pdf(invoice: dict) -> bytes:
        """Generate PDF for an invoice"""
        buffer = BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=A4)
        styles = getSampleStyleSheet()
        story = []
        
        title_style = ParagraphStyle(
            'InvoiceTitle',
            parent=styles['Heading1'],
            fontSize=28,
            textColor=colors.HexColor('#1E40AF'),
            spaceAfter=10,
            alignment=TA_CENTER
        )
        
        story.append(Paragraph('INVOICE', title_style))
        story.append(Spacer(1, 0.3*inch))
        
        customer_style = ParagraphStyle(
            'Customer',
            parent=styles['Normal'],
            fontSize=14,
            spaceAfter=20
        )
        story.append(Paragraph(f'<b>Bill To:</b> {invoice["customer_name"]}', customer_style))
        
        table_data = [['Item', 'Quantity', 'Price', 'Total']]
        for item in invoice['items']:
            table_data.append([
                item['name'],
                str(item['quantity']),
                f"${item['price']:.2f}",
                f"${item['price'] * item['quantity']:.2f}"
            ])
        
        table_data.append(['', '', 'TOTAL:', f"${invoice['total']:.2f}"])
        
        table = Table(table_data, colWidths=[3*inch, 1*inch, 1*inch, 1*inch])
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#3B82F6')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 12),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor('#DBEAFE')),
            ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
            ('GRID', (0, 0), (-1, -1), 1, colors.black)
        ]))
        
        story.append(table)
        doc.build(story)
        buffer.seek(0)
        return buffer.read()
    
    @staticmethod
    def generate_business_report_csv(sales: list, expenses: list) -> str:
        """Generate CSV for business reports"""
        csv_lines = ['Type,Description,Amount,Date\n']
        
        for sale in sales:
            csv_lines.append(f'Sale,"{sale["description"]}",{sale["amount"]},{sale["date"]}\n')
        
        for expense in expenses:
            csv_lines.append(f'Expense,"{expense["description"]}",{expense["amount"]},{expense["date"]}\n')
        
        return ''.join(csv_lines)
