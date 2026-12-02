"""Run the Onboard demo with: python app.py."""

import argparse
import base64
import hmac
import json
import re
from dataclasses import dataclass
from datetime import date, timedelta
from email import policy
from email.parser import BytesParser
from http.cookies import CookieError, SimpleCookie
from pathlib import Path
from socketserver import ThreadingMixIn
from urllib.parse import parse_qsl, urlsplit
from wsgiref.simple_server import WSGIServer, make_server

from batch_views import BatchViews
from onboard_batch import HEADERS, MAX_WORKBOOK, IntakeError, csv_bytes, offer_group, read_intake
from onboard_model import (
    DEMO_ACCOUNTS, FORM_FIELDS, LINKED_TASKS, MANAGED_TASKS, ROLES, activity, clean_email, clean_name, corrections,
    database, due, initialize, key, new_hire, offer_for, offer_mismatches, password_hash, password_matches, set_task,
)
from onboard_views import heading, panel, url

ROOT = Path(__file__).resolve().parent
PUBLIC = {'/', '/signup', '/pending', '/fix-access', '/employee-login', '/employer-login', '/employer-application'}
EMPLOYEE = {'/home', '/offer', '/download-offer', '/details', '/ready', '/company', '/project', '/feedback', '/request', '/resubmit'}
EMPLOYER = {'/employer', '/candidate', '/candidates', '/batches', '/queue', '/tasks', '/role'}
HR_BATCH = {'/batch-import', '/batch-review', '/batch-commit', '/batch-errors', '/batch-template', '/batch-sample',
            '/batch-task', '/bulk-prepare', '/bulk-review', '/bulk-approve'}
HR = {'/permissions', '/review-access', '/confirm-offer', '/download-submitted-offer', '/access-correction', '/approve-access', '/decline-access',
      '/documents', '/document-correction', '/document-reviewed', '/verification', '/onboarding-status',
      '/templates', '/template-step', '/publish-template', '/content', '/content-edit'} | HR_BATCH
ADMIN = {'/admin', '/settings', '/employer-approve', '/employer-changes', '/site-status', '/messaging-status', '/support-resolved'}
TEAM = set(ROLES) - {'admin', 'joiner'}
SHARED = {'/messages': TEAM | {'joiner'}, '/request-resolved': TEAM, '/task-status': TEAM | {'joiner'},
          '/download': {'hr', 'joiner'}, '/invite': {'hr', 'recruiter'}, '/issue-offer': {'hr', 'recruiter'},
          '/joining': {'hr', 'manager'}, '/help': set(ROLES), '/logout': set(ROLES)}
MAX_UPLOAD = 750_000
ATTACHMENTS = {'.pdf', '.png', '.jpg', '.jpeg', '.doc', '.docx'}


class AppError(Exception):
    def __init__(self, message, status='400 Bad Request'):
        super().__init__(message)
        self.status = status


class AppRedirect(Exception):
    def __init__(self, location):
        self.location = location


@dataclass
class Upload:
    name: str
    data: bytes


def form_data(environ):
    try:
        length = int(environ.get('CONTENT_LENGTH') or '0')
    except ValueError as exc:
        raise AppError('The form could not be read.') from exc
    if environ.get('PATH_INFO') == '/batch-import':
        if length < 0 or length > MAX_WORKBOOK + 20_000:
            raise AppError('Choose an Excel or CSV file under 1.5 MB.', '413 Payload Too Large')
    elif length < 0 or length > MAX_UPLOAD + 160_000:
        raise AppError('Choose a sample file smaller than 750 KB.', '413 Payload Too Large')
    raw = environ['wsgi.input'].read(length)
    content_type = environ.get('CONTENT_TYPE', '')
    if content_type.startswith('multipart/form-data'):
        headers = f'Content-Type: {content_type}\r\nMIME-Version: 1.0\r\n\r\n'.encode('ascii')
        message = BytesParser(policy=policy.default).parsebytes(headers + raw)
        result = {}
        for part in message.iter_parts():
            name = part.get_param('name', header='Content-Disposition')
            if not name:
                continue
            data = part.get_payload(decode=True) or b''
            filename = part.get_filename()
            result[name] = Upload(filename, data) if filename else data.decode('utf-8', 'replace')
        return result
    return dict(parse_qsl(raw.decode('utf-8', 'replace'), keep_blank_values=True, max_num_fields=80))


def value(fields, name, maximum=1500, required=False):
    field = fields.get(name, '')
    result = field.strip() if isinstance(field, str) else ''
    if (required and not result) or len(result) > maximum:
        raise AppError(f'Enter a valid {name.replace("_", " ")}.')
    return result


def address(fields):
    email = clean_email(value(fields, 'email', 254, True))
    if not re.fullmatch(r'[^\s@]+@[^\s@.]+(?:\.[^\s@.]+)+', email):
        raise AppError('Enter a valid email address.')
    return email


def start_date(fields):
    start = value(fields, 'start', 10, True)
    try:
        date = due(start)
        if not 1900 <= date.year <= 2200:
            raise ValueError
        return date.isoformat()
    except ValueError as exc:
        raise AppError('Enter a valid start date.') from exc


def upload_file(fields, required=False, signed_offer=False):
    upload = fields.get('file')
    if not isinstance(upload, Upload) or not upload.data:
        if required:
            raise AppError('Choose a sample file to upload.')
        return None
    filename = upload.name.replace('\\', '/').split('/')[-1]
    allowed = {'.pdf', '.doc', '.docx'} if signed_offer else ATTACHMENTS
    if len(filename) > 160 or Path(filename).suffix.lower() not in allowed:
        raise AppError('Choose one of the supported file types.')
    if len(upload.data) > MAX_UPLOAD:
        raise AppError('Choose a sample file smaller than 750 KB.')
    return dict(name=filename, data=base64.b64encode(upload.data).decode())


def role_home(role):
    return '/home' if role == 'joiner' else '/admin' if role == 'admin' else '/employer' if role else '/'


def request_for(state, request_id, status=None):
    request = state['access'].get(request_id)
    if not request or status and request['status'] != status:
        raise AppError('This access request has changed or is unavailable.', '404 Not Found')
    return request


def find_person(state, session, person_id=''):
    if session.get('role') == 'joiner':
        person_id = session.get('hire_id')
    person = state['hires'].get(person_id or session.get('hire_id') or 'avery')
    if not person:
        raise AppError('This candidate could not be found.', '404 Not Found')
    return person


def find_document(person, file_id):
    document = next((item for item in person['documents'] if item['id'] == file_id), None)
    if not document:
        raise AppError('This document could not be found.', '404 Not Found')
    return document


def role_allowed(path, role):
    if path in PUBLIC:
        return role is None
    if path in EMPLOYEE:
        return role == 'joiner'
    if path in EMPLOYER:
        return role in TEAM
    if path in HR:
        return role == 'hr'
    if path in ADMIN:
        return role == 'admin'
    return role in SHARED.get(path, ())


def set_session(session, **fields):
    session.clear()
    session.update(csrf=key(), **fields)


def employee_offer_details(state, fields, email, previous=None):
    details = dict(name=clean_name(value(fields, 'name', 100, True)), email=email, start=start_date(fields))
    attachment = upload_file(fields, signed_offer=True)
    if not attachment and previous:
        attachment = previous.get('submitted_offer')
    if not attachment and not offer_for(state, details):
        raise AppError('We could not find an issued offer for this email. Check the email on your offer or attach a copy of the offer letter.')
    if attachment:
        details['submitted_offer'] = attachment
    return details


def login_or_signup(state, session, path, fields):
    access = state['access']
    if path == '/employer-login':
        email = address(fields)
        supplied = fields.get('password', '')
        account = DEMO_ACCOUNTS.get(email)
        if not account or not isinstance(supplied, str) or not hmac.compare_digest(account[0].encode(), supplied.encode()):
            raise AppError('Email or password is incorrect.')
        role = account[1]
        set_session(session, kind='employer', role=role, hire_id='avery')
        return role_home(role), ''
    if path == '/fix-access':
        request = request_for(state, session.get('request_id'), 'Changes requested')
        email = address(fields)
        if any(item['id'] != request['id'] and item['email'] == email and item['status'] != 'Declined' for item in access.values()):
            raise AppError('That email is already used for another access request.')
        details = employee_offer_details(state, fields, email, request)
        for record_id in [item['id'] for item in access.values() if item['id'] != request['id'] and item['email'] == email and item['status'] == 'Declined']:
            del access[record_id]
        request.update(details, status='Pending')
        request.pop('correction', None)
        activity(request, 'Access request resubmitted', request['name'])
        return '/pending', 'Corrected request sent for approval.'
    email = address(fields)
    password = fields.get('password', '')
    if not isinstance(password, str) or not 8 <= len(password) <= 128:
        raise AppError('Use a password with at least eight characters.' if path == '/signup' else 'Email or password is incorrect.')
    request = next((item for item in access.values() if item['email'] == email), None)
    if path == '/signup':
        if request and request['status'] != 'Declined':
            raise AppError('An access request already exists for this email. Use employee sign-in to check its status.')
        details = employee_offer_details(state, fields, email)
        resubmitted = request is not None
        request = request or dict(id=key(), activity=[])
        request.pop('submitted_offer', None)
        request.update(details, password=password_hash(password), status='Pending')
        request.pop('correction', None)
        access[request['id']] = request
        activity(request, 'Access request resubmitted' if resubmitted else 'Access request submitted', request['name'])
        set_session(session, request_id=request['id'])
        return '/pending', 'Request submitted for approval.'
    if not request or not password_matches(password, request.get('password')):
        raise AppError('Email or password is incorrect.')
    if request['status'] != 'Approved':
        set_session(session, request_id=request['id'])
        return ('/fix-access' if request['status'] == 'Changes requested' else '/pending'), ''
    person = state['hires'].get(request.get('hire_id'))
    if not person:
        raise AppError('The candidate record is unavailable. Ask HR to check the approval.')
    set_session(session, role='joiner', kind='employee', request_id=request['id'], hire_id=person['id'])
    return ('/home' if person['forms_submitted'] else '/details'), ''


def decide_access(state, path, fields, role):
    request = request_for(state, value(fields, 'id', required=True), 'Pending')
    person = offer_for(state, request)
    actor = ROLES[role]
    if path == '/approve-access':
        if not person or offer_mismatches(person, request):
            raise AppError('The employee’s offer details must match a verified offer before approval.')
        approve_request(request, person, actor)
        return url('/permissions', status='Approved'), 'Employee access approved.'
    if path == '/decline-access':
        request['status'] = 'Declined'
        request.pop('password', None)
        activity(request, 'Access declined', actor)
        return url('/permissions', status='Declined'), 'Employee access declined.'
    if path == '/access-correction':
        note = value(fields, 'note', required=True)
        request.update(status='Changes requested', correction=note)
        activity(request, 'Access correction requested', actor, note)
        return url('/permissions', status='Changes requested'), 'Access correction sent.'
    if person:
        raise AppError('This request already has an issued offer.')
    if not request.get('submitted_offer') or not request.get('start'):
        raise AppError('Ask the employee to provide their start date and a copy of their offer letter.')
    person = next((item for item in state['hires'].values() if item['email'] == request['email']), None)
    if person and offer_mismatches(person, request):
        raise AppError('The employee’s details differ from their existing joiner record. Request a correction before confirming the offer.')
    if not person:
        person = new_hire(request['name'], request['email'], request['start'], state['published_template'])
        state['hires'][person['id']] = person
    person['offer'] = 'Issued'
    activity(request, 'Employee-submitted offer verified', actor)
    return url('/review-access', id=request['id']), 'Submitted offer confirmed. You can now approve access.'


def approve_request(request, person, actor):
    request.update(status='Approved', hire_id=person['id'])
    activity(request, 'Access approved', actor)


def session_review(state, session, kind):
    review = state.get(kind, {}).get(session.get(kind))
    if not review:
        raise AppError('Start a new review to continue.', '404 Not Found')
    return review


def save_review(state, session, kind, review):
    collection = state.setdefault(kind, {})
    old = session.get(kind)
    if old:
        collection.pop(old, None)
    # Retain recent drafts while bounding abandoned browser sessions.
    while len(collection) >= 12:
        collection.pop(next(iter(collection)))
    review_id = key()
    collection[review_id] = review
    session[kind] = review_id


def add_batch_task(person, task):
    def signature(item):
        return item['title'].casefold(), item['owner'], item['track'], item['offset']

    if any(signature(existing) == signature(task) for existing in person['tasks']):
        return False
    person['tasks'].append(dict(task, done=False))
    return True


def batch_flow(state, session, path, fields):
    if path == '/batch-import':
        name = clean_name(value(fields, 'batch_name', 100, True))
        if value(fields, 'issued') != 'yes':
            raise AppError('Confirm that the roster contains issued offers.')
        upload = fields.get('file')
        if not isinstance(upload, Upload):
            raise AppError('Choose an Excel or CSV file.')
        filename = upload.name.replace('\\', '/').split('/')[-1]
        try:
            rows = read_intake(filename, upload.data, {item['email'] for item in state['hires'].values()})
        except IntakeError as error:
            raise AppError(str(error)) from error
        save_review(state, session, 'intake_reviews', dict(batch_name=name, filename=filename[:150], rows=rows))
        return '/batch-review', ''
    if path == '/batch-commit':
        review = session_review(state, session, 'intake_reviews')
        if review.get('committed'):
            return '/batch-review', 'This review was already imported.'
        existing = {item['email'] for item in state['hires'].values()}
        batches = state.setdefault('batches', {})
        batch = next((item for item in batches.values() if item['name'].casefold() == review['batch_name'].casefold()), None)
        if not batch:
            batch = dict(id=key(), name=review['batch_name'], assignments=[])
        imported = 0
        for row in review['rows']:
            if row['issues']:
                continue
            if row['email'] in existing:
                row['issues'].append('A joiner with this email was added after the review')
                continue
            person = new_hire(row['name'], row['email'], row['start'], state['published_template'])
            person.update(team=row['team'], location=row['location'], batch=batch['id'], offer='Issued')
            for task in batch.get('assignments', []):
                if not task['location'] or task['location'].casefold() == person['location'].casefold():
                    add_batch_task(person, task)
            state['hires'][person['id']] = person
            existing.add(row['email'])
            imported += 1
            activity(person, 'Joiner record imported', ROLES['hr'], batch['name'])
        if imported:
            batches[batch['id']] = batch
        review.update(committed=True, imported=imported, batch=batch['id'] if imported else '')
        return '/batch-review', f'Imported {imported} joiner records.'
    if path == '/bulk-prepare':
        batch = value(fields, 'batch', 80)
        emails = {item['email'] for item in state['hires'].values() if item.get('batch') == batch} if batch else None
        selected = {name[5:] for name, choice in fields.items() if name.startswith('pick_') and choice == 'yes'}
        mode_all = value(fields, 'mode') == 'all'
        ids = [item['id'] for item in state['access'].values() if item['status'] == 'Pending'
               and (mode_all or item['id'] in selected) and (emails is None or item['email'] in emails)
               and offer_group(state, item) == 'Offer matches']
        if not ids:
            raise AppError('Select at least one pending request with a matching offer.')
        save_review(state, session, 'bulk_reviews', dict(ids=ids, batch=batch))
        return '/bulk-review', ''
    if path == '/bulk-approve':
        review = session_review(state, session, 'bulk_reviews')
        approved = 0
        for request_id in review['ids']:
            request = state['access'].get(request_id)
            if not request or request['status'] != 'Pending' or offer_group(state, request) != 'Offer matches':
                continue
            person = offer_for(state, request)
            if review['batch'] and person.get('batch') != review['batch']:
                continue
            approve_request(request, person, ROLES['hr'])
            approved += 1
        skipped = len(review['ids']) - approved
        state['bulk_reviews'].pop(session.pop('bulk_reviews'), None)
        message = f'Approved {approved} {"request" if approved == 1 else "requests"}.'
        if skipped:
            message += f' Skipped {skipped} that changed after review.'
        return url('/permissions', status='Approved', batch=review['batch']), message
    batch_id = value(fields, 'batch', 80, True)
    batch = state.get('batches', {}).get(batch_id)
    title = value(fields, 'title', 100, True)
    owner = value(fields, 'owner')
    track = value(fields, 'track')
    location = value(fields, 'location', 80)
    try:
        offset = int(value(fields, 'offset', 4, True))
    except ValueError as error:
        raise AppError('Enter a valid day offset.') from error
    if not batch or owner not in ROLES.keys() - {'admin'} or track not in {'Before joining', 'Company', 'Project'} or not -365 <= offset <= 365:
        raise AppError('Choose a valid batch, role, track, and due date offset.')
    task = dict(id=key(), title=title, owner=owner, track=track, offset=offset, location=location)
    assignments = batch.setdefault('assignments', [])
    if any(all(str(item.get(name, '')).casefold() == str(task[name]).casefold() for name in ('title', 'owner', 'track', 'offset', 'location')) for item in assignments):
        raise AppError('This task is already assigned to the selected batch.')
    people = [person for person in state['hires'].values() if person.get('batch') == batch_id and (not location or person.get('location', '').casefold() == location.casefold())]
    if not people:
        raise AppError('No candidates in this batch match that location.')
    assignments.append(task)
    assigned = sum(add_batch_task(person, task) for person in people)
    return url('/batches', batch=batch_id), f'Added the task for {assigned} joiners.'


def batch_download(state, session, path):
    if path == '/batch-template':
        return 'onboard-intake-template.csv', csv_bytes([HEADERS])
    if path == '/batch-sample':
        today = date.today()
        teams = ('Engineering', 'Operations', 'Design', 'Finance')
        locations = ('Hyderabad', 'Bengaluru', 'Remote')
        rows = [(f'Sample Joiner {index:03}', f'joiner{index:03}@example.com', (today + timedelta(days=3 + index % 14)).isoformat(),
                 teams[index % len(teams)], locations[index % len(locations)]) for index in range(1, 101)]
        return 'onboard-100-sample-joiners.csv', csv_bytes([HEADERS, *rows])
    review = session_review(state, session, 'intake_reviews')
    rows = [(item['row'], item['name'], item['email'], ' · '.join(item['issues'])) for item in review['rows'] if item['issues']]
    return 'onboard-import-errors.csv', csv_bytes([('Row', 'Name', 'Email', 'Issue'), *rows])


def add_upload(person, content, kind):
    person['documents'].append(dict(content, id=key(), kind=kind, status='Pending'))
    activity(person, f'{kind} submitted', person['name'], content['name'])


def document_flow(person, role, path, fields):
    if path == '/offer':
        if person['offer'] != 'Issued' or any(file['kind'] == 'Signed offer' for file in corrections(person)):
            raise AppError('Open the offer page to check whether a new copy is needed.')
        add_upload(person, upload_file(fields, required=True, signed_offer=True), 'Signed offer')
        person['offer'] = 'Returned'
        set_task(person, 'offer')
        return '/offer', 'Signed offer returned.'
    if path == '/details':
        section = value(fields, 'section')
        intent = value(fields, 'intent')
        if section not in FORM_FIELDS or intent not in {'next', 'draft', 'submit'}:
            raise AppError('Open the section again and retry.')
        for _, name in FORM_FIELDS[section]:
            person['forms'][name] = person['name'] if name == 'name' else value(fields, name, 500)
        if section == 'Documents':
            content = upload_file(fields)
            if content:
                add_upload(person, content, 'Onboarding document')
            if intent == 'submit':
                person['forms_submitted'] = True
                set_task(person, 'forms', not any(item['kind'] == 'Onboarding document' for item in corrections(person)))
        elif intent == 'next':
            sections = list(FORM_FIELDS)
            section = sections[sections.index(section) + 1]
        return url('/details', section=section), 'Details submitted for review.' if intent == 'submit' else 'Details saved.'
    file = find_document(person, value(fields, 'file_id' if path in {'/resubmit', '/document-correction'} else 'file', required=True))
    location = url('/documents', id=person['id'], file=file['id'])
    if path == '/document-reviewed':
        if file['status'] == 'Needs resubmission':
            raise AppError('Wait for the candidate to resubmit this document.')
        file['status'] = 'Reviewed'
        activity(person, 'Document reviewed', ROLES[role], file['name'], file['id'])
        return location, 'Document marked reviewed.'
    signed_offer = file['kind'] == 'Signed offer'
    if path == '/document-correction':
        note = value(fields, 'note', required=True)
        if file['status'] == 'Needs resubmission':
            raise AppError('A correction is already pending for this document.')
        file.update(status='Needs resubmission', correction=note)
        if signed_offer:
            person['offer'] = 'Issued'
        set_task(person, 'offer' if signed_offer else 'forms', False)
        person['messages'].append(dict(author='HR Onboarding', text=f'{file["name"]}: {note}'))
        activity(person, 'Document correction requested', ROLES[role], f'{file["name"]}: {note}', file['id'])
        return location, 'Correction request sent.'
    if file['status'] != 'Needs resubmission':
        raise AppError('This document no longer needs a replacement.')
    file.update(upload_file(fields, required=True, signed_offer=signed_offer), status='Resubmitted')
    remaining = any(item['kind'] == file['kind'] for item in corrections(person))
    if signed_offer and not remaining:
        person['offer'] = 'Returned'
        set_task(person, 'offer')
    if not signed_offer and not remaining and person['forms_submitted']:
        set_task(person, 'forms')
    activity(person, f'{file["kind"]} resubmitted', person['name'], file['name'], file['id'])
    return ('/offer' if signed_offer else url('/details', section='Documents')), 'Replacement sent for review.'


def template_flow(state, path, fields):
    if path == '/publish-template':
        state['published_template'] = [dict(task) for task in state['template']]
        state['template_status'] = 'Published'
        return '/templates', 'Template published for future joiners.'
    item_id = value(fields, 'id') or key()
    if path == '/template-step':
        title = value(fields, 'title', 100, True)
        track = value(fields, 'track')
        owner = value(fields, 'owner')
        try:
            offset = int(value(fields, 'offset', 4, True))
        except ValueError as exc:
            raise AppError('Enter a whole number of days.') from exc
        if track not in {'Before joining', 'Company', 'Project'} or owner not in ROLES.keys() - {'admin'} or not -365 <= offset <= 365:
            raise AppError('Choose a valid track, assignee, and day offset.')
        collection = state['template']
        update = dict(id=item_id, title=title, track=track, owner=owner, offset=offset)
        state['template_status'] = 'Draft'
        location = '/templates'
    else:
        category = value(fields, 'type')
        if category not in {'Welcome', 'Policy', 'Form', 'Survey'}:
            raise AppError('Choose a valid content category.')
        collection = state['content']
        update = dict(id=item_id, title=value(fields, 'title', 100, True), type=category, body=value(fields, 'body', required=True))
        location = '/content'
    existing = next((item for item in collection if item['id'] == item_id), None)
    if existing:
        existing.update(update)
    else:
        collection.append(update)
    return location, 'Saved.'


def platform_flow(state, path, fields):
    if path == '/employer-application':
        domain = value(fields, 'domain', 100, True).lower()
        if any(item['domain'] == domain for item in state['employers']):
            raise AppError('This work domain already has an application.')
        state['employers'].append(dict(id=key(), name=value(fields, 'name', 100, True), email=address(fields),
                                       domain=domain, status='Pending', active=False))
        return path, 'Employer application submitted.'
    if path == '/messaging-status':
        state['communications'] = not state['communications']
        return '/settings', 'Messaging setting saved.'
    item_id = value(fields, 'id', required=True)
    collection = state['support'] if path == '/support-resolved' else state['employers']
    item = next((item for item in collection if item['id'] == item_id), None)
    if not item:
        raise AppError('This entry could not be found.', '404 Not Found')
    if path == '/support-resolved':
        item['status'] = 'Resolved'
        return '/settings', 'Support request resolved.'
    if path == '/site-status':
        if item['status'] != 'Approved':
            raise AppError('Approve the employer before activating the site.')
        item['active'] = not item['active']
        return '/settings', 'Site status saved.'
    if path == '/employer-approve':
        item.update(status='Approved', active=True)
    else:
        item.update(status='Changes requested', active=False)
    return '/admin', 'Employer application updated.'


def person_flow(state, session, path, fields):
    role = session['role']
    person = find_person(state, session, value(fields, 'id'))
    person_id = person['id']
    actor = person['name'] if role == 'joiner' else ROLES[role]
    if path in {'/offer', '/details', '/resubmit', '/document-correction', '/document-reviewed'}:
        return document_flow(person, role, path, fields)
    if path == '/issue-offer':
        if person['offer'] == 'Not issued':
            person['offer'] = 'Issued'
            activity(person, 'Offer issued', actor)
        return url('/candidate', id=person_id), 'Offer posted.'
    if path == '/onboarding-status':
        person['status'] = 'Approved' if person['status'] == 'Pending' else 'Pending'
        activity(person, 'Onboarding approval updated', actor, person['status'])
        return url('/candidate', id=person_id), 'Overall onboarding status updated.'
    if path == '/joining':
        allowed = ['project_buddy', 'work_code', 'hours'] + (['company_buddy', 'venue'] if role == 'hr' else [])
        for name in allowed:
            person[name] = value(fields, name, 150)
        for task_id, keys in [('project-buddy', ['project_buddy']), ('work-code', ['work_code', 'hours']),
                              ('company-buddy', ['company_buddy']), ('joining-details', ['venue'])]:
            if set(keys).issubset(allowed):
                set_task(person, task_id, all(person[name] for name in keys))
        activity(person, 'Joining details updated', actor)
        return url('/candidate', id=person_id), 'Joining details saved.'
    if path == '/task-status':
        task_id = value(fields, 'task')
        task = next((item for item in person['tasks'] if item['id'] == task_id), None)
        if not task or task_id in LINKED_TASKS.keys() | MANAGED_TASKS or not (task['owner'] == role or role == 'hr' and task['owner'] != 'joiner'):
            raise AppError('This task cannot be updated from here.', '403 Forbidden')
        task['done'] = not task['done']
        activity(person, 'Task completed' if task['done'] else 'Task reopened', actor, task['title'])
        back = urlsplit(value(fields, 'back', 500))
        allowed = {'/home', '/ready', '/company', '/project'} if role == 'joiner' else {'/candidate', '/tasks'}
        if back.path not in allowed or back.scheme or back.netloc:
            return role_home(role), 'Task updated.'
        return back.geturl(), 'Task updated.'
    if path == '/feedback':
        track, rating = value(fields, 'track'), value(fields, 'rating')
        if track not in {'Company', 'Project'} or rating not in {'1', '2', '3', '4', '5'}:
            raise AppError('Choose a valid track and rating.')
        person['feedback'][track] = dict(rating=rating, comment=value(fields, 'comment'))
        set_task(person, f'{track.lower()}-feedback')
        activity(person, f'{track} feedback submitted', actor)
        return url('/feedback', track=track), 'Feedback saved.'
    if path == '/messages':
        if not state['communications']:
            raise AppError('Messaging is paused for this workspace.')
        person['messages'].append(dict(author=actor, text=value(fields, 'text', required=True)))
        return url('/messages', id=person_id), 'Message sent.'
    if path == '/request':
        person['requests'].append(dict(id=key(), title=value(fields, 'title', 100, True), detail=value(fields, 'detail', required=True), status='Open'))
        return '/messages', 'Request sent.'
    if path == '/request-resolved':
        request_id = value(fields, 'request')
        request = next((item for item in person['requests'] if item['id'] == request_id), None)
        if not request:
            raise AppError('This request could not be found.', '404 Not Found')
        request['status'] = 'Resolved'
        return url('/messages', id=person_id), 'Request resolved.'
    if path == '/verification':
        person['verification'] = 'Requested' if person['verification'] == 'Not requested' else 'Reviewed'
        return url('/documents', id=person_id), 'Local verification status updated.'
    raise AppError('This action could not be found.', '404 Not Found')


PERSON_POST = {'/offer', '/details', '/resubmit', '/document-correction', '/document-reviewed', '/issue-offer', '/onboarding-status',
               '/joining', '/task-status', '/feedback', '/messages', '/request', '/request-resolved', '/verification'}
POST_ROUTES = PUBLIC - {'/', '/pending'} | PERSON_POST | {'/approve-access', '/decline-access', '/confirm-offer', '/access-correction',
    '/role', '/logout', '/invite', '/help', '/template-step', '/publish-template', '/content-edit', '/employer-approve', '/employer-changes',
    '/site-status', '/messaging-status', '/support-resolved', '/batch-import', '/batch-commit', '/bulk-prepare', '/bulk-approve', '/batch-task'}


def mutate(state, session, path, fields):
    if path not in POST_ROUTES:
        raise AppError('This action could not be found.', '404 Not Found')
    role = session.get('role')
    if path in {'/signup', '/employee-login', '/employer-login', '/fix-access'}:
        return login_or_signup(state, session, path, fields)
    if path in {'/approve-access', '/decline-access', '/confirm-offer', '/access-correction'}:
        return decide_access(state, path, fields, role)
    if path in HR_BATCH:
        return batch_flow(state, session, path, fields)
    if path in PERSON_POST:
        return person_flow(state, session, path, fields)
    if path in {'/template-step', '/publish-template', '/content-edit'}:
        return template_flow(state, path, fields)
    if path in {'/employer-application', '/employer-approve', '/employer-changes', '/site-status', '/messaging-status', '/support-resolved'}:
        return platform_flow(state, path, fields)
    if path == '/logout':
        set_session(session)
        return '/', ''
    if path == '/role':
        new_role = value(fields, 'role')
        if new_role not in TEAM or session.get('kind') != 'employer':
            raise AppError('Choose an employer team role.')
        session['role'] = new_role
        return '/employer', ''
    if path == '/invite':
        email = address(fields)
        if any(person['email'] == email for person in state['hires'].values()):
            raise AppError('A joiner record already exists for this email.')
        person = new_hire(clean_name(value(fields, 'name', 100, True)), email, start_date(fields), state['published_template'])
        state['hires'][person['id']] = person
        activity(person, 'Joiner record created', ROLES[role])
        return url('/candidate', id=person['id']), 'Joiner record created.'
    person = find_person(state, session)
    state['support'].append(dict(id=key(), title=value(fields, 'title', 100, True), detail=value(fields, 'detail', required=True),
                                 status='Open', **{'from': person['name'] if role == 'joiner' else ROLES[role]}))
    return '/help', 'Support request sent.'


def get_page(view):
    path, query = view.path, view.query
    if path in PUBLIC:
        if path == '/pending' and view.session.get('request_id') not in view.state['access']:
            raise AppRedirect('/signup')
        if path == '/fix-access':
            request = view.state['access'].get(view.session.get('request_id'))
            if not request or request['status'] != 'Changes requested':
                raise AppRedirect('/employee-login')
        return view.access(path)
    simple = {
        '/employer': ('Employer dashboard', view.dashboard), '/permissions': ('Permissions', view.permissions),
        '/candidates': ('Candidate directory', view.directory), '/batches': ('Joining batches', view.batches),
        '/queue': ('Team task queue', view.team_queue), '/batch-import': ('Import Excel', view.intake),
        '/batch-task': ('Assign batch task', view.batch_task),
        '/candidate': ('Joiner record', view.candidate), '/documents': ('Document review', view.documents),
        '/home': ('My onboarding', view.employee_home), '/offer': ('Offer letter', view.offer_page), '/details': ('My details', view.details),
        '/feedback': ('Feedback', view.feedback), '/messages': ('Messages & requests', view.messages),
        '/templates': ('Journey templates', view.templates), '/content': ('Forms & content', view.content),
    }
    if path in simple:
        title, render = simple[path]
        return title, render()
    if path == '/batch-review':
        return view.review_import(session_review(view.state, view.session, 'intake_reviews'))
    if path == '/bulk-review':
        return 'Bulk access approval', view.bulk_review(session_review(view.state, view.session, 'bulk_reviews'))
    if path in {'/ready', '/company', '/project'}:
        return view.track({'/ready': 'Before joining', '/company': 'Company', '/project': 'Project'}[path])
    if path in {'/invite', '/joining', '/request', '/help'}:
        return view.simple_editor(path)
    if path in {'/template-step', '/content-edit'}:
        return view.template_editor(path)
    if path in {'/admin', '/settings'}:
        return view.platform()
    if path in {'/review-access', '/access-correction'}:
        request = request_for(view.state, query.get('id'), None if path == '/review-access' else 'Pending')
        return ('Review access request', view.access_review(request)) if path == '/review-access' else view.access_editor(request)
    if path in {'/resubmit', '/document-correction'}:
        person = find_person(view.state, view.session, query.get('id'))
        file = find_document(person, query.get('file'))
        if path == '/resubmit' and file['status'] != 'Needs resubmission':
            raise AppError('This document no longer needs a replacement.')
        return view.document_editor(path, person, file)
    if path == '/tasks':
        person = view.person()
        location = url('/tasks', id=person['id'])
        tasks = [task for task in person['tasks'] if task['owner'] == view.role]
        return 'Assigned tasks', heading('Assigned tasks', f'{ROLES[view.role]} checklist for {person["name"]}.', view.candidate_select('/tasks', person)) + panel('Tasks for this role', view.task_list(person, tasks, location))
    raise AppError('This page could not be found.', '404 Not Found')


class Onboard:
    def __init__(self, path):
        self.path = path
        self.secret = initialize(path)

    def read_session(self, header):
        cookies = SimpleCookie()
        try:
            cookies.load(header)
            payload, signature = cookies['onboard'].value.split('.')
            expected = hmac.digest(self.secret, payload.encode(), 'sha256').hex()
            if hmac.compare_digest(expected, signature):
                return json.loads(base64.urlsafe_b64decode(payload))
        except (CookieError, KeyError, ValueError, UnicodeError):
            pass
        return {'csrf': key()}

    def signed_session(self, session):
        payload = base64.urlsafe_b64encode(json.dumps(session, separators=(',', ':')).encode()).decode()
        signature = hmac.digest(self.secret, payload.encode(), 'sha256').hex()
        return f'onboard={payload}.{signature}; Path=/; HttpOnly; SameSite=Lax'

    def __call__(self, environ, respond):
        path = environ.get('PATH_INFO', '/')
        method = environ.get('REQUEST_METHOD', 'GET')
        if path == '/styles.css' and method in {'GET', 'HEAD'}:
            css = (ROOT / 'styles.css').read_bytes()
            respond('200 OK', [('Content-Type', 'text/css; charset=utf-8'), ('Content-Length', str(len(css))), ('Cache-Control', 'no-cache')])
            return [css] if method == 'GET' else []
        session = self.read_session(environ.get('HTTP_COOKIE', ''))
        query = dict(parse_qsl(environ.get('QUERY_STRING', ''), keep_blank_values=True))
        status, content, headers = '200 OK', b'', []
        fields = {}
        try:
            if method not in {'GET', 'POST', 'HEAD'}:
                raise AppError('This method is unavailable.', '405 Method Not Allowed')
            if method == 'POST':
                fields = form_data(environ)
                supplied = fields.get('csrf', '')
                if not isinstance(supplied, str) or not hmac.compare_digest(supplied.encode(), session['csrf'].encode()):
                    raise AppError('Refresh the page and try again.', '403 Forbidden')
            with database(self.path, write=method == 'POST') as state:
                role = session.get('role')
                if role == 'joiner':
                    request = state['access'].get(session.get('request_id'))
                    if not request or request['status'] != 'Approved' or request.get('hire_id') != session.get('hire_id'):
                        set_session(session)
                        role = None
                if not role_allowed(path, role):
                    if path in PUBLIC or role is None and method != 'POST':
                        raise AppRedirect(role_home(role))
                    raise AppError('This page is unavailable to your role.', '403 Forbidden')
                if method == 'POST':
                    location, message = mutate(state, session, path, fields)
                    if message:
                        session['flash'] = message
                elif path in {'/download', '/download-offer', '/download-submitted-offer', '/batch-template', '/batch-sample', '/batch-errors'}:
                    if path.startswith('/batch-'):
                        name, data = batch_download(state, session, path)
                    elif path == '/download-submitted-offer':
                        request = request_for(state, query.get('id'))
                        file = request.get('submitted_offer')
                        if not file:
                            raise AppError('No offer letter was attached.', '404 Not Found')
                        name, data = file['name'], base64.b64decode(file['data'])
                    else:
                        person = find_person(state, session, query.get('id'))
                        if path == '/download':
                            file = find_document(person, query.get('file'))
                            name, data = file['name'], base64.b64decode(file['data'])
                        else:
                            if person['offer'] == 'Not issued':
                                raise AppError('The offer has not been issued.', '404 Not Found')
                            name = 'sample-employment-offer.txt'
                            data = f'Sample employment offer\n\nEmployer: {person["employer"]}\nName: {person["name"]}\nStart date: {person["start"]}\n'.encode()
                    from urllib.parse import quote
                    headers.extend([('Content-Type', 'application/octet-stream'), ('Content-Disposition', f"attachment; filename*=UTF-8''{quote(name, safe='')}")])
                    content = data
                else:
                    view = BatchViews(state, session, path, query)
                    title, body = get_page(view)
                    content = view.page(title, body, path in PUBLIC, session.pop('flash', '')).encode()
            if method == 'POST':
                status = '303 See Other'
                headers.append(('Location', location))
        except AppRedirect as redirect:
            status = '303 See Other'
            headers.append(('Location', redirect.location))
        except (AppError, ValueError) as error:
            status = error.status if isinstance(error, AppError) else '400 Bad Request'
            message = str(error) if isinstance(error, AppError) else 'The form could not be read.'
            query = {**query, **{name: fields[name] for name in ('id', 'section', 'track', 'batch') if isinstance(fields.get(name), str)}}
            if isinstance(fields.get('file_id'), str):
                query['file'] = fields['file_id']
            with database(self.path) as state:
                error_page = {'/bulk-prepare': '/permissions', '/bulk-approve': '/permissions', '/batch-commit': '/batch-review'}.get(path, path)
                view = BatchViews(state, session, error_page, query)
                try:
                    title, body = get_page(view) if role_allowed(path, view.role) else ('Onboard', heading('Page unavailable'))
                except (AppError, AppRedirect):
                    title, body = 'Onboard', heading('Page unavailable')
                content = view.page(title, body, not view.role, error=message).encode()
        if not any(name == 'Content-Type' for name, _ in headers):
            headers.append(('Content-Type', 'text/html; charset=utf-8'))
        headers.extend([('Set-Cookie', self.signed_session(session)), ('Content-Length', str(len(content))),
                        ('Cache-Control', 'no-store'), ('X-Content-Type-Options', 'nosniff'), ('Referrer-Policy', 'same-origin')])
        respond(status, headers)
        return [content] if method != 'HEAD' else []


class ThreadedServer(ThreadingMixIn, WSGIServer):
    daemon_threads = True


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8765)
    parser.add_argument('--database', type=Path, default=ROOT / '.onboard' / 'demo.sqlite3')
    args = parser.parse_args()
    with make_server('127.0.0.1', args.port, Onboard(args.database), server_class=ThreadedServer) as server:
        print(f'Onboard is running at http://127.0.0.1:{server.server_port}/', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
