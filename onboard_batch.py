"""Excel intake validation and batch views of the existing onboarding records."""

import csv
from collections import Counter
from datetime import date, datetime, timedelta
from io import BytesIO, StringIO
from pathlib import PurePosixPath
import posixpath
import re
from xml.etree import ElementTree as XML
from zipfile import BadZipFile, ZipFile

from onboard_model import clean_email, clean_name, due, offer_for, progress, same_name

HEADERS = ('Full name', 'Email', 'Start date', 'Team', 'Location')
ALIASES = {
    'full name': 'name', 'name': 'name', 'offer name': 'name', 'name on offer letter': 'name',
    'email': 'email', 'email address': 'email', 'offer email': 'email',
    'start date': 'start', 'joining date': 'start', 'date of joining': 'start',
    'team': 'team', 'department': 'team', 'location': 'location', 'office': 'location',
}
STATES = ('Awaiting approval', 'Ongoing', 'Completed', 'Not started', 'Needs access correction')
MAX_ROWS = 2000
MAX_WORKBOOK = 1_500_000
MAX_PART = 6_000_000
OFFERS = ('Offer matches', 'Mismatch', 'Offer missing')
WINDOWS = [('', 'Any start date'), ('7', 'Starting in 7 days'), ('30', 'Starting in 30 days'), ('past', 'Already started')]


class IntakeError(ValueError):
    pass


def parse_xml(archive, path):
    part = archive.getinfo(path)
    if part.file_size > MAX_PART:
        raise IntakeError('This workbook section is too large. Export just the intake sheet.')
    raw = archive.read(part)
    if b'<!DOCTYPE' in raw.upper() or b'<!ENTITY' in raw.upper():
        raise IntakeError('Save a standard Excel workbook and try again.')
    return XML.fromstring(raw)


def cell_column(address):
    column = re.match(r'[A-Za-z]+', address)
    if not column:
        return -1
    index = 0
    for char in column[0].upper():
        index = index * 26 + ord(char) - ord('A') + 1
    return index - 1


def excel_rows(raw):
    with ZipFile(BytesIO(raw)) as archive:
        workbook = parse_xml(archive, 'xl/workbook.xml')
        relationships = parse_xml(archive, 'xl/_rels/workbook.xml.rels')
        first_sheet = next((node for node in workbook.findall('./{*}sheets/{*}sheet') if node.get('state', 'visible') == 'visible'), None)
        if first_sheet is None:
            raise IntakeError('The workbook has no visible worksheet.')
        relationship_id = next((value for attr, value in first_sheet.attrib.items() if attr.endswith('}id')), '')
        relationship = next((item for item in relationships if item.get('Id') == relationship_id), None)
        if relationship is None or not relationship.get('Type', '').endswith('/worksheet') or relationship.get('TargetMode') == 'External':
            raise IntakeError('Put the intake rows on the first visible worksheet.')
        target = relationship.get('Target', '')
        sheet_path = posixpath.normpath(target.lstrip('/') if target.startswith('/') else f'xl/{target}')
        if not sheet_path.startswith('xl/'):
            raise IntakeError('The intake worksheet could not be read.')
        sheet = parse_xml(archive, sheet_path)
        try:
            shared = parse_xml(archive, 'xl/sharedStrings.xml')
            strings = [''.join(node.text or '' for node in item.findall('.//{*}t')) for item in shared]
        except KeyError:
            strings = []
        properties = workbook.find('{*}workbookPr')
        base = date(1904, 1, 1) if properties is not None and properties.get('date1904', '').lower() in {'1', 'true'} else date(1899, 12, 30)
        for index, row in enumerate(sheet.findall('./{*}sheetData/{*}row'), start=1):
            cells = {}
            for cell in row.findall('{*}c'):
                column = cell_column(cell.get('r', '')) if 'r' in cell.attrib else max(cells, default=-1) + 1
                if not 0 <= column < 128:
                    continue
                value = cell.findtext('{*}v', '')
                kind = cell.get('t', 'n')
                if kind == 's' and value:
                    value = strings[int(value)]
                elif kind == 'inlineStr':
                    value = ''.join(item.text or '' for item in cell.findall('.//{*}t'))
                elif kind == 'n' and value:
                    value = ('excel-date', value, base)
                cells[column] = value
            yield int(row.get('r', index)), cells


def csv_rows(raw):
    decoded = raw.decode('utf-8-sig')
    for index, row in enumerate(csv.reader(StringIO(decoded)), start=1):
        yield index, dict(enumerate(row[:128]))


def cell_text(value):
    return value[1] if isinstance(value, tuple) else value.strip()


def start_value(value):
    try:
        if isinstance(value, tuple):
            day = value[2] + timedelta(days=int(float(value[1])))
        else:
            text = value.strip()
            if not text:
                return ''
            day = date.fromisoformat(text) if len(text) == 10 else datetime.fromisoformat(text.replace('Z', '+00:00')).date()
        return day.isoformat() if 1900 <= day.year <= 2200 else ''
    except (ValueError, OverflowError):
        return ''


def email_valid(email):
    return bool(len(email) <= 254 and re.fullmatch(r'[^\s@]+@[^\s@.]+(?:\.[^\s@.]+)+', email))


def read_intake(filename, raw, existing_emails):
    if not raw or len(raw) > MAX_WORKBOOK:
        raise IntakeError('Choose an Excel or CSV file under 1.5 MB.')
    suffix = PurePosixPath(filename).suffix.lower()
    if suffix not in {'.xlsx', '.csv'}:
        raise IntakeError('Upload an .xlsx workbook or a UTF-8 .csv file.')
    try:
        rows = ((number, cells) for number, cells in (excel_rows(raw) if suffix == '.xlsx' else csv_rows(raw))
                if any(isinstance(value, tuple) or value.strip() for value in cells.values()))
        _, header = next(rows, (0, {}))
        columns = {}
        for index, value in header.items():
            name = ALIASES.get(re.sub(r'\s+', ' ', cell_text(value).replace('_', ' ').strip()).lower())
            if name and name in columns:
                raise IntakeError('Each intake column must appear only once.')
            if name:
                columns[name] = index
        if set(columns) != {'name', 'email', 'start', 'team', 'location'}:
            raise IntakeError('The first non-empty row must include Full name, Email, Start date, Team, and Location.')
        parsed = []
        for number, cells in rows:
            if len(parsed) >= MAX_ROWS:
                raise IntakeError(f'Import up to {MAX_ROWS:,} joiners per file.')
            values = {name: cells.get(index, '') for name, index in columns.items()}
            record = dict(row=number, name=clean_name(cell_text(values['name'])), email=clean_email(cell_text(values['email'])),
                          start=start_value(values['start']), team=cell_text(values['team']), location=cell_text(values['location']), issues=[])
            if not record['name'] or len(record['name']) > 100:
                record['issues'].append('Enter a full name (up to 100 characters)')
            if not email_valid(record['email']):
                record['issues'].append('Enter a valid email')
            if not record['start']:
                record['issues'].append('Use an Excel date or YYYY-MM-DD')
            for name in ('team', 'location'):
                if not record[name] or len(record[name]) > 80:
                    record['issues'].append(f'Enter a {name} (up to 80 characters)')
            for name, maximum in [('name', 100), ('email', 254), ('team', 80), ('location', 80)]:
                record[name] = record[name][:maximum]
            parsed.append(record)
    except (BadZipFile, XML.ParseError, csv.Error, KeyError, IndexError, UnicodeError, RuntimeError, ValueError) as error:
        if isinstance(error, IntakeError):
            raise
        raise IntakeError('The file could not be read. Save it again as .xlsx or UTF-8 CSV.') from error
    if not parsed:
        raise IntakeError('The intake sheet has no candidate rows.')
    counts = Counter(record['email'] for record in parsed if record['email'])
    for record in parsed:
        email = record['email']
        if counts[email] > 1:
            record['issues'].append('Duplicate email in this file')
        if email in existing_emails:
            record['issues'].append('A joiner with this email already exists')
    return parsed


def csv_bytes(rows):
    output = StringIO(newline='')
    writer = csv.writer(output)
    for row in rows:
        writer.writerow([f"'{value}" if isinstance(value, str) and value.lstrip().startswith(('=', '+', '-', '@')) else value for value in row])
    return output.getvalue().encode('utf-8-sig')


def offer_group(state, request):
    offer = offer_for(state, request)
    if not offer:
        return 'Offer missing'
    return 'Offer matches' if same_name(offer['name'], request['name']) else 'Mismatch'


def candidate_filters(state, query):
    search = query.get('q', '').strip().casefold()
    wide = query.get('window')
    today = date.today()
    results = []
    for person in state['hires'].values():
        if search and search not in f'{person["name"]} {person["email"]}'.casefold():
            continue
        if any(query.get(key) and person.get(key, '') != query[key] for key in ('batch', 'team', 'location')):
            continue
        start = due(person['start'])
        if (wide in {'7', '30'} and not today <= start <= today + timedelta(days=int(wide))) or (wide == 'past' and start >= today):
            continue
        info = progress(state, person)
        ready = all(task and task['done'] for _, task in info['readiness'])
        if (query.get('ready') == 'yes' and not ready) or (query.get('ready') == 'no' and ready):
            continue
        if query.get('status') and query['status'] != info['status']:
            continue
        results.append((person, info, ready))
    return sorted(results, key=lambda row: (row[0]['start'], row[0]['name'].casefold()))


def queue_filters(state, query, owner):
    today = date.today()
    window = query.get('due', '')
    status = query.get('status', '')
    rows = []
    for person, _, _ in candidate_filters(state, {key: query[key] for key in ('q', 'batch', 'team', 'location') if query.get(key)}):
        for task in person['tasks']:
            if owner and owner != task['owner'] or query.get('task') and query['task'] != task['id']:
                continue
            if (status == 'complete') != task['done'] and status != 'all':
                continue
            deadline = due(person['start'], task['offset'])
            if window == 'overdue' and not deadline < today:
                continue
            if window == 'week' and not today <= deadline <= today + timedelta(days=7):
                continue
            rows.append((person, task, deadline))
    return sorted(rows, key=lambda row: (row[2], row[0]['name'].casefold(), row[1]['title']))
