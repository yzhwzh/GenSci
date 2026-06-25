# Office Tools — copy/paste templates

## Setup

```python
# Single install line for the whole skill
# pip install python-docx openpyxl xlsxwriter python-pptx pypdf pdfplumber reportlab pandas

import os
from pathlib import Path
OUT = Path("outputs"); OUT.mkdir(exist_ok=True)
```

## DOCX

### Manuscript scaffold

```python
from docx import Document
from docx.shared import Pt, Inches, RGBColor

def manuscript_skeleton(title, authors, affiliations,
                        sections=("Abstract", "Introduction",
                                  "Results", "Methods",
                                  "Discussion", "References")):
    doc = Document()
    doc.add_heading(title, level=0)
    auth = doc.add_paragraph()
    auth.add_run(", ".join(authors)).bold = True
    doc.add_paragraph("\n".join(affiliations))
    for h in sections:
        doc.add_heading(h, level=1)
        doc.add_paragraph("(draft)")
    return doc

doc = manuscript_skeleton(
    "Spatial transcriptomics of glioblastoma",
    ["Zeng F.", "Author B.", "Author C."],
    ["Department of …, University X"],
)
doc.save(OUT / "manuscript_scaffold.docx")
```

### Insert a DataFrame as a Word table

```python
def df_to_word_table(doc, df, style="Light List Accent 1"):
    table = doc.add_table(rows=1 + len(df), cols=len(df.columns))
    table.style = style
    hdr = table.rows[0].cells
    for i, col in enumerate(df.columns):
        hdr[i].text = str(col)
    for r, row in enumerate(df.itertuples(index=False), start=1):
        for c, val in enumerate(row):
            table.rows[r].cells[c].text = str(val)
    return table

import pandas as pd
deg = pd.read_csv("outputs/deg.csv").head(20)
doc = Document()
doc.add_heading("Top 20 DEGs", level=1)
df_to_word_table(doc, deg)
doc.save(OUT / "deg_table_word.docx")
```

### Search + replace preserving runs

```python
def replace_text(doc, mapping):
    """Walk paragraphs + table cells; replace each old→new in runs
    so formatting is preserved. mapping = {old: new}."""
    def walk(p):
        for run in p.runs:
            for old, new in mapping.items():
                if old in run.text:
                    run.text = run.text.replace(old, new)
    for p in doc.paragraphs:
        walk(p)
    for t in doc.tables:
        for row in t.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    walk(p)

doc = Document("draft.docx")
replace_text(doc, {"Figure X": "Figure 2", "TBD": "0.92"})
doc.save(OUT / "draft_edited.docx")
```

## XLSX

### Multi-sheet supplementary tables

```python
import pandas as pd

def write_supp_tables(tables: dict[str, pd.DataFrame], path):
    with pd.ExcelWriter(path, engine="openpyxl") as xl:
        for sheet, df in tables.items():
            df.to_excel(xl, sheet_name=sheet[:31], index=False)
    return path

write_supp_tables({
    "S1_DEGs":     pd.read_csv("outputs/deg.csv"),
    "S2_GSEA":     pd.read_csv("outputs/gsea.csv"),
    "S3_PPI":      pd.read_csv("outputs/ppi.csv"),
}, OUT / "supplementary_tables.xlsx")
```

### Formatted Excel with frozen header + auto-filter

```python
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

def styled_workbook(df, sheet="data"):
    wb = Workbook(); ws = wb.active; ws.title = sheet
    ws.append(list(df.columns))
    for r in df.itertuples(index=False):
        ws.append(list(r))
    # header style
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill("solid", fgColor="4C7A69")
    for cell in ws[1]:
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center")
    # column widths
    for i, col in enumerate(df.columns, 1):
        ws.column_dimensions[get_column_letter(i)].width = max(
            12, min(40, len(str(col)) + 2)
        )
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    return wb

styled_workbook(deg).save(OUT / "deg_styled.xlsx")
```

### Excel with embedded chart (xlsxwriter)

```python
import xlsxwriter

wb = xlsxwriter.Workbook(OUT / "report_with_chart.xlsx")
ws = wb.add_worksheet("Counts")
header = wb.add_format({"bold": True, "bg_color": "#4C7A69",
                         "font_color": "white", "align": "center"})
ws.write_row(0, 0, ["sample", "n_cells"], header)
data = [("PBMC1", 8124), ("PBMC2", 7891), ("PBMC3", 8412), ("PBMC4", 7556)]
for i, row in enumerate(data, start=1):
    ws.write_row(i, 0, row)
chart = wb.add_chart({"type": "column"})
chart.add_series({
    "name":       "n_cells",
    "categories": ["Counts", 1, 0, len(data), 0],
    "values":     ["Counts", 1, 1, len(data), 1],
    "fill":       {"color": "#5D8677"},
})
chart.set_title({"name": "Cell counts per sample"})
ws.insert_chart("D2", chart)
wb.close()
```

### Read with formulas vs values

```python
from openpyxl import load_workbook

# Calculated values (last opened in Excel)
wb_val = load_workbook("budget.xlsx", data_only=True)
print(wb_val.active["E10"].value)   # → 42_500.0

# Raw formulas (for audit / migration)
wb_frm = load_workbook("budget.xlsx", data_only=False)
print(wb_frm.active["E10"].value)   # → "=SUM(E2:E9)"
```

## PPTX

### Generic slide builder

```python
from pptx import Presentation
from pptx.util import Inches, Pt

class Deck:
    def __init__(self, widescreen=True):
        self.prs = Presentation()
        if widescreen:
            self.prs.slide_width  = Inches(13.333)
            self.prs.slide_height = Inches(7.5)

    def title_slide(self, title, subtitle=""):
        s = self.prs.slides.add_slide(self.prs.slide_layouts[0])
        s.shapes.title.text = title
        if subtitle:
            s.placeholders[1].text = subtitle
        return s

    def section(self, title):
        s = self.prs.slides.add_slide(self.prs.slide_layouts[2])
        s.shapes.title.text = title
        return s

    def figure_with_bullets(self, title, image_path, bullets):
        s = self.prs.slides.add_slide(self.prs.slide_layouts[5])
        s.shapes.title.text = title
        s.shapes.add_picture(image_path,
                             left=Inches(0.5), top=Inches(1.6),
                             width=Inches(7))
        tb = s.shapes.add_textbox(Inches(8), Inches(1.6),
                                  Inches(4.8), Inches(4.5))
        tf = tb.text_frame
        tf.text = "Key points"
        for line in bullets:
            p = tf.add_paragraph()
            p.text = "• " + line
            p.font.size = Pt(18)
        return s

    def save(self, path):
        self.prs.save(path)

d = Deck()
d.title_slide("Spatial GBM", "Thesis defense · 2026-06")
d.section("Background")
d.figure_with_bullets(
    "Spatial domains",
    "figures/Fig1_domains.png",
    ["10 domains via SpaGCN",
     "Tumor core enriched for MES signature",
     "Boundary has IFN-response hub"],
)
d.save(OUT / "defense.pptx")
```

### Iterate slide layouts by name

```python
from pptx import Presentation
prs = Presentation("template.pptx")
for i, layout in enumerate(prs.slide_layouts):
    print(i, layout.name)
# Pick by name (more robust than index across templates)
title_layout = next(l for l in prs.slide_layouts if l.name == "Title Slide")
```

### Extract text + speaker notes

```python
from pptx import Presentation

def extract_pptx(path):
    out = []
    prs = Presentation(path)
    for i, slide in enumerate(prs.slides):
        text = []
        for shape in slide.shapes:
            if shape.has_text_frame:
                text.append(shape.text_frame.text)
        notes = ""
        if slide.has_notes_slide:
            notes = slide.notes_slide.notes_text_frame.text
        out.append({"slide": i + 1, "text": "\n".join(text), "notes": notes})
    return out

print(extract_pptx("lab_meeting.pptx"))
```

## PDF

### Robust read with table extraction

```python
import pdfplumber

def read_pdf(path, pages=None):
    """Returns list of {page, text, tables}."""
    out = []
    with pdfplumber.open(path) as pdf:
        target = pdf.pages if pages is None else [pdf.pages[i] for i in pages]
        for p in target:
            out.append({
                "page":   p.page_number,
                "text":   p.extract_text() or "",
                "tables": [tbl for tbl in p.extract_tables() if tbl],
            })
    return out

for r in read_pdf("paper.pdf", pages=[0, 1]):
    print(f"--- p{r['page']} ---")
    print(r["text"][:300])
    if r["tables"]:
        print(f"({len(r['tables'])} tables)")
```

### Merge PDFs

```python
from pypdf import PdfWriter
def merge(out_path, parts):
    w = PdfWriter()
    for p in parts: w.append(p)
    w.write(out_path); w.close()
merge(OUT / "combined.pdf",
      ["intro.pdf", "results.pdf", "supplement.pdf"])
```

### Add page numbers to an existing PDF

```python
from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
import io

def add_page_numbers(in_path, out_path):
    reader = PdfReader(in_path)
    writer = PdfWriter()
    for i, page in enumerate(reader.pages, start=1):
        # Build a one-page PDF with just the page number
        packet = io.BytesIO()
        c = canvas.Canvas(packet, pagesize=letter)
        c.setFont("Helvetica", 10)
        c.drawCentredString(letter[0] / 2, 20, str(i))
        c.save(); packet.seek(0)
        from pypdf import PdfReader as PR
        overlay = PR(packet).pages[0]
        page.merge_page(overlay)
        writer.add_page(page)
    writer.write(out_path); writer.close()

add_page_numbers("manuscript.pdf", OUT / "manuscript_paginated.pdf")
```

### Figure sheet → PDF (reportlab)

```python
from reportlab.lib.pagesizes import letter, landscape
from reportlab.pdfgen import canvas
import os

def figure_sheet(images, out_path, cols=2, title=""):
    c = canvas.Canvas(str(out_path), pagesize=landscape(letter))
    W, H = landscape(letter)
    if title:
        c.setFont("Helvetica-Bold", 16)
        c.drawString(36, H - 40, title)
    margin = 36
    cell_w = (W - margin * (cols + 1)) / cols
    rows = (len(images) + cols - 1) // cols
    cell_h = (H - 80 - margin * (rows + 1)) / rows
    for i, img in enumerate(images):
        row = i // cols
        col = i % cols
        x = margin + col * (cell_w + margin)
        y = H - 80 - (row + 1) * cell_h - row * margin
        c.drawImage(img, x, y, width=cell_w, height=cell_h,
                    preserveAspectRatio=True)
    c.showPage(); c.save()

figure_sheet(
    [f"figures/Fig{i}.png" for i in range(1, 5)],
    OUT / "figure_sheet.pdf",
    cols=2, title="Spatial GBM figures",
)
```

## Cross-format pipeline

A common omicverse flow: DEG analysis → md report → multi-format
deliverables.

```python
import pandas as pd
from docx import Document
import xlsxwriter
from pptx import Presentation
from pptx.util import Inches

deg = pd.read_csv("outputs/deg.csv")

# 1. Word manuscript table
doc = Document("template_manuscript.docx")
doc.add_heading("DEG results", level=1)
table = doc.add_table(rows=1 + len(deg), cols=len(deg.columns))
table.style = "Light Grid"
for i, col in enumerate(deg.columns):
    table.rows[0].cells[i].text = col
for r, row in enumerate(deg.itertuples(index=False), start=1):
    for c, val in enumerate(row):
        table.rows[r].cells[c].text = str(val)
doc.save(OUT / "manuscript.docx")

# 2. Excel supplementary table
deg.to_excel(OUT / "supp_S1_DEGs.xlsx", index=False, engine="openpyxl")

# 3. PowerPoint slide for lab meeting
prs = Presentation()
slide = prs.slides.add_slide(prs.slide_layouts[5])
slide.shapes.title.text = "Top DEGs"
slide.shapes.add_picture("figures/Fig_volcano.png",
                          left=Inches(1), top=Inches(1.5),
                          width=Inches(8))
prs.save(OUT / "lab_meeting.pptx")

print("manuscript.docx · supp_S1_DEGs.xlsx · lab_meeting.pptx → outputs/")
```
