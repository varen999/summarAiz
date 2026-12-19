from pathlib import Path
import json, csv, re
from bs4 import BeautifulSoup


def _cell_text(value):
    """Normalize one extracted cell without losing its textual content."""
    return re.sub(r"\\s+", " ", str(value or "")).strip()


def _table_to_text(rows, title="Table"):
    """Render tabular data with explicit headers and row labels for the LLM."""
    cleaned=[[_cell_text(cell) for cell in row] for row in rows]
    cleaned=[row for row in cleaned if any(row)]
    if not cleaned:
        return f"[{title}: empty]"
    width=max(len(row) for row in cleaned)
    cleaned=[row+[""]*(width-len(row)) for row in cleaned]
    header=cleaned[0]
    out=[f"[{title}]", "Columns: "+" | ".join(v or f"Column {i+1}" for i,v in enumerate(header))]
    for index,row in enumerate(cleaned[1:],1):
        pairs=[f"{header[i] or f'Column {i+1}'}: {row[i]}" for i in range(width) if row[i]]
        if pairs:
            out.append(f"Row {index}: "+"; ".join(pairs))
    if len(cleaned)==1:
        out.append("Header row only: "+" | ".join(header))
    return "\\n".join(out)


def _paragraph_kind(text):
    value=(text or "").strip()
    if not value:
        return ""
    if re.match(r"^(?:#{1,6}\\s+|\\d+(?:\\.\\d+){0,4}\\s+[A-Z])",value):
        return "heading"
    if re.match(r"^(?:[-*+]\\s+|\\d+[.)]\\s+)",value):
        return "list"
    if re.search(r"(?:=|≤|≥|∑|∫|\\\\frac|\\\\sqrt)",value) and len(value)<300:
        return "math"
    return "paragraph"


def _tag_paragraphs(lines):
    tagged=[]
    for line in lines:
        value=(line or "").strip()
        if not value:
            continue
        kind=_paragraph_kind(value)
        if kind=="heading":
            tagged.append(f"\\n[SECTION] {value}\\n")
        elif kind=="math":
            tagged.append(f"[MATH] {value} [/MATH]")
        else:
            tagged.append(value)
    return "\\n".join(tagged)


def parse_file(path: Path, suffix: str):
    suffix=suffix.lower()
    if suffix=='.pdf':
        import fitz
        doc=fitz.open(path); parts=[]; pages=[]
        for i,p in enumerate(doc):
            blocks=p.get_text("blocks")
            page_lines=[]
            for block in blocks:
                value=(block[4] or "").strip()
                if value:
                    page_lines.extend(value.splitlines())
            text=_tag_paragraphs(page_lines)
            if text:
                parts.append(f"[PAGE {i+1}]\\n{text}")
                pages.append(i+1)
        return "\\n\\n".join(parts), {"pages":len(doc),"source_locations":pages}
    if suffix=='.docx':
        from docx import Document
        d=Document(path); out=[]
        for p in d.paragraphs:
            if p.text.strip():
                style=(getattr(p.style,"name","") or "").lower()
                if "heading" in style:
                    out.append(f"\\n[SECTION] {p.text.strip()}\\n")
                else:
                    out.append(p.text.strip())
        for ti,table in enumerate(d.tables,1):
            rows=[[c.text for c in row.cells] for row in table.rows]
            out.append(_table_to_text(rows,f"Table {ti}"))
        return "\\n".join(out), {"paragraphs":len(d.paragraphs),"tables":len(d.tables)}
    if suffix in ('.txt','.md'):
        return path.read_text(encoding='utf-8-sig',errors='replace'), {}
    if suffix in ('.html','.htm'):
        soup=BeautifulSoup(path.read_text(encoding='utf-8',errors='replace'),'html.parser')
        for x in soup(['script','style','noscript']): x.decompose()
        lines=[]
        for node in soup.find_all(['h1','h2','h3','h4','p','li','pre','td','th']):
            value=node.get_text(' ',strip=True)
            if not value: continue
            if node.name.startswith('h'):
                lines.append(f"[SECTION] {value}")
            elif node.name in ('td','th'):
                lines.append(f"[TABLE CELL] {value}")
            elif node.name=='li':
                lines.append(f"- {value}")
            else:
                lines.append(value)
        return "\\n".join(lines), {}
    if suffix=='.json':
        return json.dumps(json.loads(path.read_text(encoding='utf-8')),ensure_ascii=False,indent=2), {}
    if suffix=='.xml':
        soup=BeautifulSoup(path.read_text(encoding='utf-8',errors='replace'),'xml')
        return soup.get_text('\\n',strip=True), {}
    if suffix=='.csv':
        with path.open(encoding='utf-8-sig',newline='',errors='replace') as f:
            rows=list(csv.reader(f))
        return _table_to_text(rows,"CSV table"), {"rows":len(rows)}
    if suffix in ('.xlsx','.xlsm'):
        from openpyxl import load_workbook
        wb=load_workbook(path,data_only=True,read_only=True); out=[]
        for ws in wb.worksheets:
            out.append(f"[SECTION] Worksheet: {ws.title}")
            rows=[[v for v in row] for row in ws.iter_rows(values_only=True)]
            out.append(_table_to_text(rows,f"Sheet table: {ws.title}"))
        return '\\n\\n'.join(out), {"sheets":wb.sheetnames}
    if suffix=='.pptx':
        from pptx import Presentation
        prs=Presentation(path); out=[]
        for i,slide in enumerate(prs.slides,1):
            out.append(f"[SECTION] Slide {i}")
            for shape in slide.shapes:
                if getattr(shape,'has_text_frame',False) and shape.text.strip():
                    out.append(_tag_paragraphs(shape.text.splitlines()))
                if getattr(shape,'has_table',False):
                    rows=[[c.text for c in row.cells] for row in shape.table.rows]
                    out.append(_table_to_text(rows,f"Slide {i} table"))
        return '\\n'.join(out), {"slides":len(prs.slides)}
    if suffix=='.rtf':
        from striprtf.striprtf import rtf_to_text
        return rtf_to_text(path.read_text(encoding='utf-8',errors='replace')), {}
    if suffix in ('.doc','.ppt','.xls'):
        raise ValueError('Legacy .doc/.ppt/.xls files are not directly parsed yet. Save as .docx/.pptx/.xlsx or convert with LibreOffice, then upload again.')
    raise ValueError(f'Unsupported file type: {suffix}')


def parse_text(text):
    return text.strip(), {"source":"pasted text"}
