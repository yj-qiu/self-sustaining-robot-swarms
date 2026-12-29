"""Validate repository-local documentation links and workbook structure."""
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree
from zipfile import ZipFile, BadZipFile

ROOT = Path(__file__).resolve().parents[1]
errors = []
links = 0
books = 0
sheets = 0
for doc in sorted(ROOT.rglob('*.md')):
    for url in re.findall(r'\]\(([^)]+)\)', doc.read_text(encoding='utf-8')):
        parsed = urlsplit(url)
        if parsed.scheme in ('http', 'https', 'mailto') or not parsed.path:
            continue
        links += 1
        target = (doc.parent / unquote(parsed.path)).resolve()
        if ROOT not in target.parents or not target.is_file():
            errors.append(f'{doc.relative_to(ROOT)} -> {url}')
for book in sorted(ROOT.rglob('*.xlsx')):
    books += 1
    try:
        with ZipFile(book) as z:
            if z.testzip():
                errors.append(f'Invalid workbook archive: {book.name}')
            data = ElementTree.fromstring(z.read('xl/workbook.xml'))
            names = [s.attrib['name'] for s in data.findall('.//{*}sheet')]
            sheets += len(names)
            if not names or len(set(names)) != len(names):
                errors.append(f'Invalid worksheets: {book.name}')
            if book.name.startswith('A03-002_'):
                required = {'乳业总览', '全乳平衡', '乳成分', '人工余量', '设备订单', '资源订单', '地区需求', '异常与补位'}
                if len(names) != 24 or not required.issubset(names):
                    errors.append(f'Missing baseline sheets: {book.name}')
    except (BadZipFile, KeyError, ElementTree.ParseError) as exc:
        errors.append(f'{book.name}: {exc}')
if not (ROOT / 'README.md').is_file() or not books:
    errors.append('Missing project entry point or workbooks')
# Keep identifiers unique across reports, studies and the programs that use them.
seen = {}
for folder in ('reports', 'research', 'sectors', 'systems', 'tools', 'archive'):
    for item in (ROOT / folder).rglob('*'):
        if not item.is_file() or item.suffix not in {'.md', '.py', '.xlsx', '.csv'}:
            continue
        if item.name in {'README.md', 'check.py', 'check_control.py', 'check_equipment.py'}:
            continue
        if '本地工作' in item.parts:
            continue
        match = re.match(r'^([A-Z][0-9]{2})[-_]([0-9]{3,})_', item.name)
        if not match:
            errors.append(f'Unnumbered file: {item.relative_to(ROOT)}')
            continue
        code = '-'.join(match.groups())
        if code in seen:
            errors.append(f'Duplicate identifier {code}: {item.name}, {seen[code]}')
        seen[code] = item.name
        for part in item.relative_to(ROOT).parts[:-1]:
            prefix = re.match(r'^([A-Z][0-9]{2})-', part)
            if prefix and prefix[1] != match[1]:
                errors.append(f'Wrong sector: {item.relative_to(ROOT)}')
if errors:
    raise SystemExit('\n'.join(errors))
print(f'OK: {links} local links, {books} workbooks, {sheets} worksheets')
