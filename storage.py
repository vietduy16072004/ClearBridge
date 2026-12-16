"""Unicode-safe local transcript exports and TXT/Markdown to Word conversion."""
from __future__ import annotations
import io
import os
import re
import tempfile
import unicodedata
from pathlib import Path


def normalize(text):
    return unicodedata.normalize('NFC', text.replace('\r\n', '\n').replace('\r', '\n'))


def atomic_write(path, data):
    """Never truncate an existing export if writing fails midway."""
    path = Path(path)
    name = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix='.'+path.name+'.', suffix='.tmp', delete=False) as f:
            name = f.name
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(name, path)
        name = None
    finally:
        if name is not None:
            Path(name).unlink(missing_ok=True)


def escape_md(text):
    # Keep literal speech from turning into headings, emphasis, lists or HTML.
    return re.sub(r'([\\`*_{}\[\]()<>&#+.!|~\-])', r'\\\1', normalize(text))


def transcript_text(rows, markdown=False, english=False, timestamps=True, continued_session=None):
    title = 'Bản dịch cuộc họp'
    lines = [] if continued_session is not None else [('# ' if markdown else '') + title, '',
                                                     'Bản dịch tự động từ tiếng Anh sang tiếng Việt.', '']
    last_session = continued_session
    for (session, _), cap in rows:
        if session != last_session:
            lines += [('## ' if markdown else '') + f'Phiên {session}', '']
            last_session = session
        tags = []
        if timestamps:
            t = int(cap.elapsed)
            tags.append(f'{t//3600:02}:{t//60%60:02}:{t%60:02}')
        if not cap.final:
            tags.append('Bản tạm')
        if cap.uncertain:
            tags.append('Nhận dạng chưa chắc chắn')
        if tags:
            tag = ' · '.join(tags)
            lines += [('**'+tag+'**') if markdown else '['+tag+']', '']
        if english:
            text = 'Tiếng Anh: ' + cap.source
            lines += [escape_md(text) if markdown else normalize(text), '']
        text = ('Tiếng Việt: ' if english else '') + cap.translation
        lines += [escape_md(text) if markdown else normalize(text), '']
    return normalize('\n'.join(lines))


def new_document():
    from docx import Document
    from docx.shared import Inches, Pt, RGBColor
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    d = Document()
    # Some python-docx templates carry a blue rule on Title. Keep exports plain.
    for border in list(d.styles.element.iter('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}pBdr')):
        border.getparent().remove(border)
    section = d.sections[0]
    section.top_margin = section.bottom_margin = Inches(.8)
    section.left_margin = section.right_margin = Inches(.85)
    section.page_width, section.page_height = Inches(8.27), Inches(11.69)
    for name in ['Normal', 'Title', 'Heading 1', 'Heading 2', 'Heading 3']:
        s = d.styles[name]
        s.font.name = 'Calibri'
        s.font.color.rgb = RGBColor(0, 0, 0)
        s.font.color.theme_color = None
        s.element.get_or_add_rPr().get_or_add_rFonts().set(qn('w:eastAsia'), 'Calibri')
    normal = d.styles['Normal']
    normal.font.size = Pt(11)
    normal.paragraph_format.space_after = Pt(7)
    normal.paragraph_format.line_spacing = 1.15
    d.styles['Title'].font.size = Pt(24)
    d.styles['Heading 1'].font.size = Pt(16)
    d.styles['Heading 2'].font.size = Pt(13)
    lang = OxmlElement('w:lang')
    lang.set(qn('w:val'), 'vi-VN')
    normal.element.get_or_add_rPr().append(lang)
    d.core_properties.author = 'ClearBridge'
    return d


def markdown_to_document(text):
    from markdown_it import MarkdownIt
    d = new_document()
    tokens = MarkdownIt('commonmark', {'html': False}).parse(normalize(text))
    p = None
    heading = None
    lists = []
    bold = italic = False
    first_heading = True
    for tok in tokens:
        if tok.type == 'heading_open':
            heading = min(int(tok.tag[1:]), 3)
            p = d.add_paragraph(style='Title' if first_heading and heading == 1 else f'Heading {heading}')
            first_heading = False
        elif tok.type == 'bullet_list_open':
            lists.append('List Bullet')
        elif tok.type == 'ordered_list_open':
            lists.append('List Number')
        elif tok.type in ['bullet_list_close', 'ordered_list_close']:
            if lists:
                lists.pop()
        elif tok.type == 'paragraph_open':
            p = d.add_paragraph(style=lists[-1] if lists else 'Normal')
        elif tok.type == 'inline':
            if p is None:
                p = d.add_paragraph()
            for child in tok.children or []:
                if child.type == 'strong_open':
                    bold = True
                elif child.type == 'strong_close':
                    bold = False
                elif child.type == 'em_open':
                    italic = True
                elif child.type == 'em_close':
                    italic = False
                elif child.type in ['softbreak', 'hardbreak']:
                    p.add_run().add_break()
                elif child.type == 'image':
                    p.add_run(child.content)  # Preserve alt text; never fetch remote media.
                elif child.type in ['text', 'code_inline', 'html_inline']:
                    run = p.add_run(child.content)
                    run.bold, run.italic = bold, italic
                    if child.type == 'code_inline':
                        run.font.name = 'Consolas'
                elif child.type == 'link_close':
                    pass  # The visible link text above is preserved.
        elif tok.type in ['paragraph_close', 'heading_close']:
            p = None
            heading = None
            bold = italic = False
        elif tok.type in ['fence', 'code_block', 'html_block']:
            d.add_paragraph(tok.content.rstrip('\n'))
    return d


def document_bytes(document):
    out = io.BytesIO()
    document.save(out)
    return out.getvalue()


def export_transcript(path, rows, english=False, timestamps=True):
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix == '.txt':
        text = transcript_text(rows, english=english, timestamps=timestamps)
        data = text.replace('\n', '\r\n').encode('utf-8-sig')
    elif suffix == '.md':
        data = transcript_text(rows, markdown=True, english=english, timestamps=timestamps).encode('utf-8')
    elif suffix == '.docx':
        text = transcript_text(rows, markdown=True, english=english, timestamps=timestamps)
        data = document_bytes(markdown_to_document(text))
    else:
        raise ValueError('Hãy chọn định dạng TXT, MD hoặc DOCX')
    atomic_write(path, data)


def read_unicode(path):
    limit = 10 * 1024 * 1024
    with Path(path).open('rb') as source:
        data = source.read(limit + 1)
    if len(data) > limit:
        raise ValueError('File quá lớn. Hãy chia thành các file nhỏ hơn 10 MB.')
    try:
        # UTF-32 LE shares its first two BOM bytes with UTF-16 LE.
        if data.startswith((b'\xff\xfe\x00\x00', b'\x00\x00\xfe\xff')):
            return normalize(data.decode('utf-32'))
        if data.startswith((b'\xff\xfe', b'\xfe\xff')):
            return normalize(data.decode('utf-16'))
        return normalize(data.decode('utf-8-sig'))
    except UnicodeDecodeError as e:
        raise ValueError('Không đọc được mã hóa của file. Hãy lưu lại file bằng UTF-8 rồi thử lại để giữ nguyên dấu tiếng Việt.') from e


def convert_to_word(source, target):
    source, target = Path(source), Path(target)
    if source.suffix.lower() not in ['.txt', '.md']:
        raise ValueError('Chỉ chuyển đổi từ file TXT hoặc MD')
    if source.resolve() == target.resolve():
        raise ValueError('Chọn một file DOCX mới để giữ nguyên bản gốc')
    text = read_unicode(source)
    if source.suffix.lower() == '.md':
        document = markdown_to_document(text)
    else:
        document = new_document()
        for index, line in enumerate(text.split('\n')):
            document.add_paragraph(line, style='Title' if index == 0 and line == 'Bản dịch cuộc họp' else 'Normal')
    atomic_write(target, document_bytes(document))
