"""Demo data, persistence, and progress calculations."""

import hashlib
import hmac
import json
import secrets
import sqlite3
import unicodedata
from contextlib import closing, contextmanager
from datetime import date, datetime, timedelta, timezone

ROLES = {
    'hr': 'HR Onboarding', 'recruiter': 'Recruiter', 'it': 'IT', 'office': 'Office Admin',
    'buddy': 'Company buddy', 'manager': 'Project manager', 'projectBuddy': 'Project buddy',
    'leader': 'Practice leader', 'joiner': 'Employee', 'admin': 'Platform admin',
}
DEMO_ACCOUNTS = {'hr@cedar.example': ('OnboardDemo!24', 'hr'), 'admin@onboard.example': ('OnboardAdmin!24', 'admin')}
FIRST_DAY = [('laptop', 'Laptop'), ('email', 'Email account'), ('badge', 'Office badge'), ('joining-details', 'Joining details')]
TASKS = [
    ('offer', 'Return signed offer', 'joiner', 'Before joining', -28),
    ('company-buddy', 'Assign a company buddy', 'hr', 'Before joining', -28),
    ('joining-details', 'Share joining details', 'hr', 'Before joining', -28),
    ('welcome-call', 'Make the welcome call', 'buddy', 'Before joining', -28),
    ('housing', 'Offer relocation help if needed', 'buddy', 'Before joining', -28),
    ('forms', 'Submit onboarding forms', 'joiner', 'Before joining', -28),
    ('welcome-content', 'Share company overview', 'hr', 'Before joining', -14),
    ('laptop', 'Prepare laptop', 'it', 'Before joining', -7),
    ('email', 'Set up email account', 'it', 'Before joining', -7),
    ('access', 'Set up Wi-Fi and company access', 'it', 'Before joining', -7),
    ('badge', 'Prepare workspace and badge', 'office', 'Before joining', -7),
    ('pretraining', 'Complete pre-onboarding training', 'joiner', 'Before joining', -7),
    ('project-pretraining', 'Arrange project pre-training', 'manager', 'Before joining', -7),
    ('project-buddy', 'Assign a project buddy', 'manager', 'Before joining', -7),
    ('orientation', 'Run company orientation', 'hr', 'Company', 2),
    ('policies', 'Review company policies and complete training', 'joiner', 'Company', 4),
    ('intranet', 'Provide intranet and email list access', 'it', 'Company', 4),
    ('tour', 'Make introductions and arrange a tour', 'buddy', 'Company', 4),
    ('timesheets', 'Share timesheets and helpdesk links', 'hr', 'Company', 8),
    ('benefits', 'Complete benefits, tax and provident fund tasks', 'joiner', 'Company', 10),
    ('goals', 'Discuss goals and aspirations', 'leader', 'Company', 10),
    ('project-orientation', 'Run project orientation', 'manager', 'Project', 2),
    ('work-code', 'Assign work code and budgeted hours', 'manager', 'Project', 3),
    ('project-access', 'Share project documents and tool access', 'projectBuddy', 'Project', 3),
    ('project-training', 'Complete project training and review policies', 'joiner', 'Project', 5),
    ('project-intros', 'Make introductions and share calendars', 'projectBuddy', 'Project', 5),
    ('company-networking', 'Arrange company networking event', 'hr', 'Company', 42),
    ('project-networking', 'Arrange project networking event', 'projectBuddy', 'Project', 42),
    ('company-checkin', 'Hold informal company feedback check-in', 'leader', 'Company', 77),
    ('project-checkin', 'Hold informal project feedback check-in', 'manager', 'Project', 77),
    ('company-feedback', 'Submit company onboarding feedback', 'joiner', 'Company', 84),
    ('project-feedback', 'Submit project onboarding feedback', 'joiner', 'Project', 84),
]
LINKED_TASKS = {'offer': '/offer', 'forms': '/details', 'company-feedback': '/feedback?track=Company', 'project-feedback': '/feedback?track=Project'}
MANAGED_TASKS = {'company-buddy', 'project-buddy', 'joining-details', 'work-code'}
FORM_FIELDS = {
    'Personal details': [('Full name', 'name'), ('Phone number', 'phone'), ('Address', 'address')],
    'Employment': [('Previous employer', 'employer'), ('Job title', 'title')],
    'Education': [('Institution', 'school'), ('Qualification', 'qualification')],
    'Payroll': [('Bank name', 'bank'), ('Payroll reference', 'payroll')],
    'Application': [],
    'Declarations': [('Declaration notes', 'declaration')],
    'References': [('Reference name', 'reference'), ('Reference email', 'reference_email')],
    'Documents': [('Work permit or visa required?', 'visa_applicability')],
    'Income tax declaration': [],
}
SUBMISSION_LABELS = {
    'Personal details': 'Personal information and address',
    'Employment': 'Previous employment details',
    'Education': 'Education details',
    'Payroll': 'Bank account details for salary',
    'Application': 'Employment application form',
    'Declarations': 'Criminal history declaration',
    'References': 'Background-check references',
    'Documents': 'Work permit or visa',
}
SUBMISSION_FILES = {**SUBMISSION_LABELS, 'Income tax declaration': 'Income tax declaration'}


def key():
    return secrets.token_urlsafe(12)


def clean_name(value):
    return ' '.join(value.split())


def same_name(left, right):
    return unicodedata.normalize('NFC', clean_name(left)).casefold() == unicodedata.normalize('NFC', clean_name(right)).casefold()


def clean_email(value):
    return value.strip().lower()


def password_hash(password, salt=None):
    salt = salt or secrets.token_hex(16)
    value = hashlib.pbkdf2_hmac('sha256', password.encode(), bytes.fromhex(salt), 200_000)
    return f'{salt}:{value.hex()}'


def password_matches(password, stored):
    return bool(stored and hmac.compare_digest(password_hash(password, stored.split(':', 1)[0]), stored))


def activity(target, title, actor, detail='', document_id=''):
    target.setdefault('activity', []).append(dict(title=title, actor=actor, detail=detail, document_id=document_id,
                                                 at=datetime.now(timezone.utc).isoformat()))


def due(start, days=0):
    return date.fromisoformat(start) + timedelta(days=days)


def date_label(value, days=0):
    result = due(value, days)
    return f'{result:%b} {result.day}, {result.year}'


def new_hire(name, email, start, template, person_id=None, sample=False):
    ready = {'company-buddy', 'joining-details', 'welcome-call', 'welcome-content'} if sample else set()
    return dict(id=person_id or key(), name=name, email=email, start=start, offer='Issued' if sample else 'Not issued',
                status='Pending', employer='Cedar Works', company_buddy='Alex Chen' if sample else '',
                project_buddy='Jamie Park' if sample else '', venue='Cedar Works · Main office' if sample else '',
                work_code='PRJ-1042' if sample else '', hours='40 hours per week' if sample else '',
                tasks=[dict(task, done=task['id'] in ready) for task in template], forms={}, forms_submitted=False,
                documents=[], verification='Not requested', feedback={}, activity=[], messages=[
                    {'author': 'Alex Chen', 'text': 'Welcome, Avery! Let me know if you have any first-day questions.'}
                ] if sample else [], requests=[])


def seed():
    template = [dict(id=task_id, title=title, owner=owner, track=track, offset=offset) for task_id, title, owner, track, offset in TASKS]
    start = date.today() + timedelta(days=20)
    return dict(hires={
        'avery': new_hire('Avery Rao', 'avery@example.com', start.isoformat(), template, 'avery', True),
        'liam': new_hire('Liam Park', 'liam@example.com', (start + timedelta(days=7)).isoformat(), template, 'liam'),
    }, access={}, template=template, published_template=template, template_status='Published',
        employers=[dict(id='cedar', name='Cedar Works', email='hr@cedar.example', domain='cedar.example', status='Approved', active=True),
                   dict(id='pine', name='Pineholm Studio', email='hello@pineholm.example', domain='pineholm.example', status='Pending', active=False)],
        content=[dict(id='welcome', title='Welcome to Cedar Works', type='Welcome', body='Meet your buddy on your first day and bring questions to orientation.'),
                 dict(id='policy', title='Employee handbook', type='Policy', body='Your HR team will cover company policies during orientation.'),
                 dict(id='survey', title='Onboarding feedback', type='Survey', body='Share what went well and what we could improve.')],
        support=[], communications=True)


def access_for(state, person):
    return next((request for request in state['access'].values() if request.get('hire_id') == person['id'] or request['email'] == person['email']), None)


def unread_messages(person, recipient):
    return [message for message in person['messages'] if message.get('unread_for') == recipient]


def check_roster_access(state, request):
    person = next((candidate for candidate in state['hires'].values()
                   if candidate.get('batch') in state.get('batches', {})
                   and candidate['email'] == request['email'] and same_name(candidate['name'], request['name'])), None)
    if person:
        request.update(status='Approved', hire_id=person['id'], start=person['start'])
        activity(request, 'Roster match · Access granted', 'Onboard')
    else:
        request.update(status='Declined')
        for field in ('hire_id', 'start', 'password'):
            request.pop(field, None)
        activity(request, 'Roster match failed · Registration rejected', 'Onboard')
    return person


def corrections(person):
    return [file for file in person['documents'] if file['status'] == 'Needs resubmission']


def submission_task(kind):
    return {'Signed offer': 'offer', 'Income tax declaration': 'benefits'}.get(kind, 'forms')


def submission_checklist(person):
    forms = person['forms']
    checklist = []
    for section, label in SUBMISSION_LABELS.items():
        files = [file for file in person['documents'] if file['kind'] == label]
        if any(file['status'] == 'Needs resubmission' for file in files):
            status = 'Needs resubmission'
        elif section == 'Documents' and forms.get('visa_applicability') == 'Not applicable':
            status = 'Not applicable'
        elif files:
            status = 'Reviewed' if all(file['status'] == 'Reviewed' for file in files) else 'Uploaded'
        else:
            status = 'Missing'
        checklist.append((section, label, status))
    return checklist


def set_task(person, task_id, done=True):
    task = next((task for task in person['tasks'] if task['id'] == task_id), None)
    if task:
        task['done'] = done


def progress(state, person):
    request = access_for(state, person) or {}
    candidate_tasks = [task for task in person['tasks'] if task['owner'] == 'joiner']
    remaining = [task for task in candidate_tasks if not task['done']]
    completed = len(candidate_tasks) - len(remaining)
    replacements = corrections(person)
    waiting_status = {'Declined': 'Registration rejected'}
    status = waiting_status.get(request.get('status'))
    if not status:
        if person['status'] == 'Approved' and not remaining and not replacements:
            status = 'Completed'
        elif request.get('status') == 'Approved' or completed:
            status = 'Ongoing'
        else:
            status = 'Not started'
    tasks = {task['id']: task for task in person['tasks']}
    next_task = min((task for task in tasks.values() if not task['done']), key=lambda task: task['offset'], default=None)
    readiness = [(label, tasks.get(task_id)) for task_id, label in FIRST_DAY]
    if status == 'Registration rejected':
        waiting = 'Waiting on candidate · Register with the roster name and email'
    elif replacements:
        waiting = f'Waiting on candidate · Resubmit {replacements[0]["name"]}'
    elif status == 'Not started':
        waiting = 'Waiting on candidate · Register for access'
    elif status == 'Completed':
        waiting = 'All onboarding tasks complete'
    elif next_task:
        owner = 'candidate' if next_task['owner'] == 'joiner' else ROLES[next_task['owner']]
        waiting = f'Waiting on {owner} · {next_task["title"]}'
    else:
        waiting = 'Waiting on HR · Review onboarding completion'
    return dict(status=status, total=len(candidate_tasks), completed=completed, remaining=remaining,
                replacements=replacements, readiness=readiness, waiting=waiting)


@contextmanager
def database(path, write=False):
    with closing(sqlite3.connect(path, timeout=15)) as connection, connection:
        if write:
            connection.execute('BEGIN IMMEDIATE')
        state = json.loads(connection.execute('SELECT data FROM demo WHERE id = 1').fetchone()[0])
        yield state
        if write:
            connection.execute('UPDATE demo SET data = ? WHERE id = 1', (json.dumps(state),))


def initialize(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path, timeout=15)) as connection, connection:
        connection.execute('CREATE TABLE IF NOT EXISTS demo (id INTEGER PRIMARY KEY, data TEXT NOT NULL)')
        connection.execute('INSERT OR IGNORE INTO demo VALUES (1, ?)', (json.dumps(seed()),))
        connection.execute('CREATE TABLE IF NOT EXISTS settings (name TEXT PRIMARY KEY, value TEXT NOT NULL)')
        connection.execute('INSERT OR IGNORE INTO settings VALUES (?, ?)', ('cookie_key', secrets.token_hex(32)))
        return bytes.fromhex(connection.execute('SELECT value FROM settings WHERE name = ?', ('cookie_key',)).fetchone()[0])
