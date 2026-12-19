from fastapi import APIRouter, UploadFile, File, HTTPException
from pydantic import BaseModel, Field
from pathlib import Path
from uuid import uuid4
import shutil, mimetypes
from app.config import UPLOAD_DIR, MAX_UPLOAD_MB, EXPORT_DIR
from app.parsers import parse_file, parse_text
from app.ai import summarize, make_notes, answer_question, SummarizationError, summarization_model_status
from app.database import save_document, save_results, get_document, history, delete_document

router=APIRouter()
ALLOWED={'.pdf','.docx','.txt','.md','.xlsx','.xlsm','.csv','.pptx','.html','.htm','.json','.xml','.rtf'}
class TextRequest(BaseModel): text:str=Field(min_length=1,max_length=2_000_000); name:str='Pasted text'
class SummaryRequest(BaseModel): mode:str='medium'
class AskRequest(BaseModel): question:str=Field(min_length=2,max_length=1000)

def process_and_store(name,suffix,text,meta):
    if not text.strip(): raise HTTPException(422,'No readable text could be extracted from this file.')
    did=str(uuid4()); save_document(did,name,suffix.lstrip('.'),text,meta); return {"id":did,"name":name,"file_type":suffix.lstrip('.'),"characters":len(text),"metadata":meta}

@router.post('/documents/upload')
async def upload(files:list[UploadFile]=File(...)):
    results=[]
    for f in files:
        suffix=Path(f.filename or '').suffix.lower()
        if suffix not in ALLOWED: raise HTTPException(415,f'Unsupported format: {suffix or "unknown"}')
        data=await f.read()
        if len(data)>MAX_UPLOAD_MB*1024*1024: raise HTTPException(413,f'{f.filename} exceeds the {MAX_UPLOAD_MB} MB limit.')
        safe_name=Path(f.filename or 'document').name; temp=UPLOAD_DIR/(str(uuid4())+suffix)
        try:
            temp.write_bytes(data); text,meta=parse_file(temp,suffix); results.append(process_and_store(safe_name,suffix,text,meta))
        except HTTPException: raise
        except Exception as e: raise HTTPException(422,f'Could not read {safe_name}: {str(e)}')
        finally:
            if temp.exists(): temp.unlink()
    return {"documents":results}

@router.post('/documents/text')
def add_text(req:TextRequest):
    text,meta=parse_text(req.text); return process_and_store(req.name,'.txt',text,meta)

@router.post('/documents/{doc_id}/summarize')
def do_summary(doc_id:str,req:SummaryRequest):
    doc=get_document(doc_id)
    if not doc: raise HTTPException(404,'Document not found')
    mode=req.mode.lower()
    if mode not in ('short','medium','detailed'): raise HTTPException(400,'Mode must be short, medium, or detailed')
    try:
        result=summarize(doc['text'],mode)
    except SummarizationError as exc:
        raise HTTPException(503,str(exc))
    notes=make_notes(doc['text'],summary_text=result); save_results(doc_id,result,notes)
    return {"document_id":doc_id,"summary":result,"mode":mode,"notes":notes}

@router.get('/documents/{doc_id}')
def document(doc_id:str):
    d=get_document(doc_id)
    if not d: raise HTTPException(404,'Document not found')
    return {"id":d['id'],"name":d['name'],"file_type":d['file_type'],"characters":len(d['text']),"metadata":d['metadata']}

@router.get('/documents/{doc_id}/notes')
def notes(doc_id:str):
    d=get_document(doc_id)
    if not d: raise HTTPException(404,'Document not found')
    try:
        return {"notes":make_notes(d['text'],summary_text=d['summary'] or None)}
    except SummarizationError as exc:
        raise HTTPException(503,str(exc))

@router.post('/documents/{doc_id}/ask')
def ask(doc_id:str,req:AskRequest):
    d=get_document(doc_id)
    if not d: raise HTTPException(404,'Document not found')
    return answer_question(d['text'],req.question)

@router.get('/history')
def get_history(): return {"documents":history()}

@router.get('/models/summary-status')
def summary_model_status(): return summarization_model_status()

@router.delete('/documents/{doc_id}')
def remove(doc_id:str):
    if not get_document(doc_id): raise HTTPException(404,'Document not found')
    delete_document(doc_id); return {"deleted":True}

@router.post('/export/{doc_id}')
def export(doc_id:str,format:str='txt'):
    """Export a clean, summary-only study document (never raw page-numbered extraction)."""
    d=get_document(doc_id)
    if not d: raise HTTPException(404,'Document not found')
    from app.ai import summarize
    try:
        summary=d['summary'] or summarize(d['text'])
    except SummarizationError as exc:
        raise HTTPException(503,str(exc))
    fmt=format.lower(); out=EXPORT_DIR/f'{doc_id}.{fmt}'
    title=Path(d['name']).stem
    if fmt=='txt':
        out.write_text(f"{title}\n{'='*len(title)}\n\nSUMMARY\n\n{summary}\n",encoding='utf-8')
    elif fmt=='md':
        out.write_text(f"# {title}\n\n## Summary\n\n{summary}\n",encoding='utf-8')
    elif fmt=='docx':
        from docx import Document
        from docx.shared import Pt
        doc=Document(); doc.add_heading(title,0); doc.add_heading('Summary',1)
        in_equations=False
        for line in summary.splitlines():
            clean=line.strip()
            clean=''.join(ch for ch in clean if ch in '\\t\\r\\n' or 0x20 <= ord(ch) <= 0xD7FF or 0xE000 <= ord(ch) <= 0xFFFD or 0x10000 <= ord(ch) <= 0x10FFFF)
            if not clean: continue
            if clean.lower()=='mathematical expressions':
                doc.add_heading('Mathematical expressions',2); in_equations=True; continue
            if clean.startswith('• '):
                p=doc.add_paragraph(clean[2:],style='List Bullet')
            else:
                p=doc.add_paragraph(clean)
            if in_equations:
                for run in p.runs:
                    run.font.name='Cambria Math'; run.font.size=Pt(12)
        doc.save(out)
    elif fmt=='pdf':
        from reportlab.lib.pagesizes import A4
        from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,KeepTogether
        from reportlab.lib.styles import getSampleStyleSheet,ParagraphStyle
        from reportlab.lib import colors
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        from xml.sax.saxutils import escape
        import os
        font_candidates=[r'C:\Windows\Fonts\DejaVuSans.ttf',r'C:\Windows\Fonts\arial.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf']
        font_path=next((x for x in font_candidates if os.path.exists(x)),None)
        if font_path:
            pdfmetrics.registerFont(TTFont('SummaryUnicode',font_path)); body_font='SummaryUnicode'
        else: body_font='Helvetica'
        styles=getSampleStyleSheet()
        body=ParagraphStyle('SummaryBody',parent=styles['BodyText'],fontName=body_font,leading=16,spaceAfter=8)
        eq=ParagraphStyle('Equation',parent=body,fontSize=11,leading=16,leftIndent=14,backColor=colors.whitesmoke,borderPadding=6,spaceAfter=7)
        story=[Paragraph(escape(title),styles['Title']),Spacer(1,14),Paragraph('Summary',styles['Heading1'])]
        in_equations=False
        for line in summary.splitlines():
            clean=line.strip()
            if not clean: continue
            if clean.lower()=='mathematical expressions':
                story.append(Paragraph('Mathematical expressions',styles['Heading2'])); in_equations=True; continue
            clean=clean[2:] if clean.startswith('• ') else clean
            story.append(Paragraph(escape(clean),eq if in_equations else body))
        SimpleDocTemplate(str(out),pagesize=A4,title=title).build(story)
    else: raise HTTPException(400,'Export format must be txt, md, docx, or pdf')
    from fastapi.responses import FileResponse
    return FileResponse(out,filename=f"{title}_summary.{fmt}")
