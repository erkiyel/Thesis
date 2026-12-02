from pathlib import Path
from xml.sax.saxutils import escape
from docx import Document
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, KeepTogether, ListFlowable, ListItem

BASE=Path('docs/final-defense-revisions')
FONT=Path('C:/Windows/Fonts')
pdfmetrics.registerFont(TTFont('TimesNewRoman',str(FONT/'times.ttf')))
pdfmetrics.registerFont(TTFont('TimesNewRoman-Bold',str(FONT/'timesbd.ttf')))
pdfmetrics.registerFont(TTFont('TimesNewRoman-Italic',str(FONT/'timesi.ttf')))
pdfmetrics.registerFontFamily('TimesNewRoman',normal='TimesNewRoman',bold='TimesNewRoman-Bold',italic='TimesNewRoman-Italic',boldItalic='TimesNewRoman-Bold')

def text(p):
    return '\n'.join(run.text for run in p.runs).strip()

def xmltext(s):
    return escape(s).replace('\n','<br/>')

for name in ['FINAL_REVISION_GUIDE','FORECASTING_VERIFICATION_REPORT','SYSTEM_TESTING_REPORT','ADVISER_COMPLIANCE_MATRIX','ETHICS_CHRONOLOGY','STAKEHOLDER_ACKNOWLEDGMENT']:
    src=BASE/(name+'.docx')
    dest=BASE/(name+'.pdf') if name in ['FINAL_REVISION_GUIDE','FORECASTING_VERIFICATION_REPORT','SYSTEM_TESTING_REPORT'] else BASE/'evidence'/'rendered-pdfs'/(name+'-layout-check.pdf')
    docx=Document(src)
    sec=docx.sections[0]
    width=letter[0]-sec.left_margin.inches*inch-sec.right_margin.inches*inch
    styles={
      'body':ParagraphStyle('body',fontName='TimesNewRoman',fontSize=9.2,leading=11.4,spaceAfter=5,textColor=colors.HexColor('#202832')),
      'title':ParagraphStyle('title',fontName='TimesNewRoman-Bold',fontSize=17,leading=21,alignment=TA_CENTER,spaceAfter=6,textColor=colors.HexColor('#19354D')),
      'subtitle':ParagraphStyle('subtitle',fontName='TimesNewRoman-Italic',fontSize=9,leading=11,alignment=TA_CENTER,spaceAfter=5,textColor=colors.HexColor('#596673')),
      'h1':ParagraphStyle('h1',fontName='TimesNewRoman-Bold',fontSize=13,leading=16,spaceBefore=7,spaceAfter=5,keepWithNext=True,textColor=colors.HexColor('#19354D')),
      'h2':ParagraphStyle('h2',fontName='TimesNewRoman-Bold',fontSize=10.5,leading=13,spaceBefore=5,spaceAfter=4,keepWithNext=True,textColor=colors.HexColor('#19354D')),
      'h3':ParagraphStyle('h3',fontName='TimesNewRoman-Bold',fontSize=9.5,leading=11,spaceBefore=4,spaceAfter=3,keepWithNext=True,textColor=colors.HexColor('#19354D')),
      'caption':ParagraphStyle('caption',fontName='TimesNewRoman-Italic',fontSize=7.4,leading=9,spaceAfter=5,textColor=colors.HexColor('#596673')),
      'table':ParagraphStyle('table',fontName='TimesNewRoman',fontSize=6.8,leading=8.2,spaceAfter=0,wordWrap='CJK'),
      'tablehead':ParagraphStyle('tablehead',fontName='TimesNewRoman-Bold',fontSize=6.8,leading=8.2,textColor=colors.white,spaceAfter=0,wordWrap='CJK'),
    }
    story=[]; body=docx.element.body
    for child in body.iterchildren():
      tag=child.tag.split('}')[-1]
      if tag=='p':
        from docx.text.paragraph import Paragraph as DParagraph
        p=DParagraph(child,docx._body)
        val=text(p)
        if not val: continue
        s=p.style.name if p.style else 'Normal'
        if s=='Title': story.append(Paragraph(xmltext(val),styles['title']))
        elif s.startswith('Heading 1'): story.append(Paragraph(xmltext(val),styles['h1']))
        elif s.startswith('Heading 2'): story.append(Paragraph(xmltext(val),styles['h2']))
        elif s.startswith('Heading 3'): story.append(Paragraph(xmltext(val),styles['h3']))
        elif 'List Bullet' in s or 'List Number' in s:
          story.append(Paragraph('•&nbsp; '+xmltext(val),styles['body']))
        elif s=='Caption': story.append(Paragraph(xmltext(val),styles['caption']))
        else: story.append(Paragraph(xmltext(val),styles['body']))
      elif tag=='tbl':
        from docx.table import Table as DTable
        tbl=DTable(child,docx._body)
        rows=[]
        for ri,row in enumerate(tbl.rows):
          cells=[]
          for cell in row.cells:
            val='\n'.join(p.text for p in cell.paragraphs).strip()
            cells.append(Paragraph(xmltext(val),styles['tablehead'] if ri==0 else styles['table']))
          rows.append(cells)
        n=len(rows[0]) if rows else 1
        widths=[width/n]*n
        t=Table(rows,colWidths=widths,repeatRows=1,splitByRow=1,hAlign='CENTER')
        cmds=[('BACKGROUND',(0,0),(-1,0),colors.HexColor('#234D68')),('GRID',(0,0),(-1,-1),0.35,colors.HexColor('#D9D9D9')),('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),4),('RIGHTPADDING',(0,0),(-1,-1),4),('TOPPADDING',(0,0),(-1,-1),3),('BOTTOMPADDING',(0,0),(-1,-1),3)]
        for i in range(1,len(rows)):
          if i%2==0: cmds.append(('BACKGROUND',(0,i),(-1,i),colors.HexColor('#F2F6F8')))
        t.setStyle(TableStyle(cmds)); story.extend([t,Spacer(1,6)])
    def decorate(canvas, d):
      canvas.saveState(); canvas.setFont('TimesNewRoman',7.5); canvas.setFillColor(colors.HexColor('#596673'))
      canvas.drawCentredString(letter[0]/2,0.42*inch,f'JacDASH defense revision materials  •  1 December 2026  •  Page {d.page}')
      canvas.restoreState()
    out=SimpleDocTemplate(str(dest),pagesize=letter,leftMargin=sec.left_margin.inches*inch,rightMargin=sec.right_margin.inches*inch,topMargin=sec.top_margin.inches*inch,bottomMargin=max(sec.bottom_margin.inches*inch,.68*inch),title=name.replace('_',' ').title(),author='JacDASH project team')
    out.build(story,onFirstPage=decorate,onLaterPages=decorate)
    print(dest, dest.stat().st_size)
