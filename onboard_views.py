"""Server-rendered HTML for the Onboard demo."""

from datetime import datetime
from html import escape
from urllib.parse import urlencode

from onboard_assistant import SUGGESTIONS, gateway_configured, history as assistant_history
from onboard_model import (
    FORM_FIELDS, LINKED_TASKS, MANAGED_TASKS, ROLES, SUBMISSION_FILES,
    access_for, corrections, date_label, progress, submission_checklist, unread_messages,
)

EMPLOYEE_NAV = [('/home', 'My onboarding', '⌂'), ('/offer', 'Offer letter', '▱'), ('/details', 'Forms & documents', '▤'),
                ('/ready', 'Getting ready', '▦'), ('/company', 'Company onboarding', '▥'), ('/project', 'Project onboarding', '◇'),
                ('/messages', 'Messages & requests', '☏'), ('/assistant', 'AI assistant', '✦'), ('/feedback', 'Feedback', '☆')]
EMPLOYER_NAV = [('/employer', 'Employer dashboard', '⌂'), ('/batches', 'Joining batches', '▦'), ('/candidates', 'Candidate directory', '♧'),
                ('/permissions', 'Access results', '◈'), ('/queue', 'Team task queue', '✓'), ('/candidate', 'Joiner record', '♧'),
                ('/documents', 'Document review', '▤'), ('/messages', 'Messages & requests', '☏'), ('/assistant', 'AI assistant', '✦'),
                ('/templates', 'Journey templates', '▦'), ('/content', 'Forms & content', '▧')]
ADMIN_NAV = [('/admin', 'Employer approvals', '▥'), ('/settings', 'Settings & support', '⚙')]


def e(value=''):
    return escape(str(value if value is not None else ''), quote=True)


def url(path, **params):
    return f'{path}?{urlencode(params)}' if params else path


def link(label, path, style='secondary'):
    return f'<a class="button {style}" href="{e(path)}">{e(label)}</a>'


def chip(label):
    good = label in {'Approved', 'Access granted', 'Ready', 'Completed', 'Complete', 'Reviewed', 'Returned', 'Submitted', 'Uploaded', 'Not applicable', 'Active', 'Published', 'Resolved'}
    return f'<span class="chip {"good" if good else "waiting"}">{e(label)}</span>'


def unread_label(count):
    return f'{count} unread message{"s" if count != 1 else ""}'


def field(label, name, value='', kind='text', attrs=''):
    return f'<label class="field">{e(label)}<input type="{kind}" name="{name}" value="{e(value)}" {attrs}></label>'


def hidden(name, value):
    return f'<input type="hidden" name="{name}" value="{e(value)}">'


def select(label, name, choices, value='', attrs=''):
    options = ''.join(f'<option value="{e(key)}" {"selected" if key == value else ""}>{e(text)}</option>' for key, text in choices)
    return f'<label class="field">{e(label)}<select name="{name}" aria-label="{e(label)}" {attrs}>{options}</select></label>'


def area(label, name, value='', required=False):
    return f'<label class="field">{e(label)}<textarea name="{name}" rows="4" maxlength="1500" {"required" if required else ""}>{e(value)}</textarea></label>'


def panel(title, inner, style=''):
    return f'<section class="panel {style}"><h2>{e(title)}</h2>{inner}</section>'


def heading(title, detail='', actions=''):
    return f'<header class="page-heading"><div><h1>{e(title)}</h1>{f"<p>{e(detail)}</p>" if detail else ""}</div>{actions}</header>'


def empty(text):
    return f'<p class="empty">{e(text)}</p>'


def lines(items):
    return f'<ul class="simple-list">{"".join(f"<li>{item}</li>" for item in items)}</ul>'


def facts(pairs):
    return '<dl class="details">' + ''.join(f'<dt>{e(label)}</dt><dd>{e(value)}</dd>' for label, value in pairs) + '</dl>'


def tabs(values, active):
    return '<nav class="tabs" aria-label="Choose a view">' + ''.join(
        f'<a href="{e(path)}" {"aria-current=page" if active == label else ""}>{e(label)}</a>' for label, path in values) + '</nav>'


def ring(done, total, label='', large=False):
    percent = round(100 * done / total) if total else 0
    return (f'<div role="img" aria-label="{done} of {total} {e(label or "tasks complete")}" class="progress-ring {"large-ring" if large else ""}"'
            f' style="--progress:{percent}%"><div><strong>{done if label else f"{percent}%"}</strong>{f"<small>{e(label)}</small>" if label else ""}</div></div>')


def logo():
    return '<span class="brand-mark" aria-hidden="true">↗</span><span>Onboard</span>'


class Views:
    def __init__(self, state, session, path, query):
        self.state = state
        self.session = session
        self.path = path
        self.query = query
        self.role = session.get('role')
        self.hr = self.role == 'hr'

    def form(self, path, fields, label, style='primary', upload=False):
        encoding = ' enctype="multipart/form-data"' if upload else ''
        action = f'<div class="actions"><button class="button {style}" type="submit">{e(label)}</button></div>' if label else ''
        return (f'<form class="form" method="post" action="{e(path)}"{encoding}>{hidden("csrf", self.session["csrf"])}{fields}'
                f'{action}</form>')

    def action(self, path, label, style='secondary', **fields):
        safe = ''.join(hidden(name, value) for name, value in fields.items())
        return (f'<form class="inline-form" method="post" action="{e(path)}">{hidden("csrf", self.session["csrf"])}{safe}'
                f'<button class="button {style}" type="submit">{e(label)}</button></form>')

    def page(self, title, body, public=False, message='', error=''):
        feedback = f'<p class="auth-error" role="alert">{e(error)}</p>' if error else f'<p class="status-banner" role="status">{e(message)}</p>' if message else ''
        if public:
            layout = (f'<div class="auth-layout"><header class="auth-top"><a class="brand" href="/">{logo()}</a><span>Demo workspace</span></header>'
                      f'<main class="auth-main {"auth-wide" if self.path == "/" else ""}" id="main"><section class="panel auth-panel">'
                      f'{feedback}{body}</section></main></div>')
        else:
            nav = EMPLOYEE_NAV if self.role == 'joiner' else ADMIN_NAV if self.role == 'admin' else EMPLOYER_NAV
            if self.role not in {'hr', 'joiner', 'admin'}:
                nav = [item for item in nav if item[0] not in {'/permissions', '/documents', '/templates', '/content'}]
            selected = {'/review-access': '/permissions', '/batch-import': '/batches', '/batch-review': '/batches', '/batch-task': '/batches',
                        '/resubmit': '/details', '/document-correction': '/documents'}.get(self.path, self.path)
            person = self.person()
            identity = person['name'] if self.role == 'joiner' else ROLES[self.role]
            nav_html = ''.join(f'<a class="nav-link {"selected" if route == selected else ""}" href="{e(route)}" '
                               f'{"aria-current=page" if route == selected else ""}><span class="icon" aria-hidden="true">{symbol}</span>{e(label)}</a>'
                               for route, label, symbol in nav)
            role_form = ''
            if self.session.get('kind') == 'employer' and self.role != 'admin':
                choices = [(role, name) for role, name in ROLES.items() if role not in {'admin', 'joiner'}]
                role_form = self.form('/role', select('Preview employer role', 'role', choices, self.role), 'Switch role', 'secondary')
            assistant_shortcut = self.dashboard_chat() if not error and self.path in {'/employer', '/home'} else ''
            inbox = self.dashboard_inbox() if not error and self.path in {'/employer', '/home'} else ''
            sidebar = (f'<a class="brand" href="{nav[0][0]}">{logo()}</a><div class="workspace"><div><strong>'
                       f'{"Platform workspace" if self.role == "admin" else "Cedar Works"}</strong><small>{e(identity)}</small></div></div>'
                       f'<nav aria-label="Main navigation">{nav_html}</nav><div class="sidebar-footer"><a class="nav-link" href="/help">Help &amp; support</a>'
                       f'{self.action("/logout", "Sign out")}</div>')
            layout = (f'<div class="layout"><aside class="sidebar" id="sidebar">{sidebar}</aside>'
                      f'<div class="workspace-content"><header class="topbar"><div class="topbar-start"><a href="#sidebar" class="mobile-menu">Menu</a>'
                      f'<span>{e(title)}</span></div><div class="account">{assistant_shortcut}{role_form}<span class="avatar" aria-hidden="true">'
                      f'{e("".join(part[0] for part in identity.split()[:2]))}</span></div></header><main id="main">{feedback}{inbox}{body}</main></div></div>')
        return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
                f'<title>{e(title)} · Onboard</title><link rel="stylesheet" href="/styles.css"></head><body>'
                f'<a class="skip-link" href="#main">Skip to content</a>{layout}</body></html>')

    def person(self):
        person_id = self.session.get('hire_id') if self.role == 'joiner' else self.query.get('id', self.session.get('hire_id'))
        return self.state['hires'].get(person_id) or next(iter(self.state['hires'].values()))

    def candidate_select(self, path, person, **params):
        choices = [(item['id'], item['name']) for item in self.state['hires'].values()]
        extra = ''.join(hidden(name, value) for name, value in params.items())
        return f'<form class="picker-form" action="{path}">{extra}{select("New joiner", "id", choices, person["id"])}<button class="button secondary">Open</button></form>'

    def access(self, path):
        request = self.state['access'].get(self.session.get('request_id')) or {}
        back = '<div class="auth-links"><a class="auth-link" href="/">Back to login options</a></div>'
        roles = ('<div class="login-choices"><section class="login-choice"><span class="icon" aria-hidden="true">♧</span><h2>Employee</h2>'
                 '<p>Register with your offer name and email or continue onboarding.</p><a class="button primary" href="/employee-login">Employee sign in</a>'
                 '<a class="auth-link" href="/signup">Register as an employee</a></section><section class="login-choice"><span class="icon" aria-hidden="true">▥</span>'
                 '<h2>Employer</h2><p>Import joining rosters and track onboarding.</p><a class="button primary" href="/employer-login">Employer sign in</a></section></div>')
        if path == '/':
            return 'Welcome to Onboard', heading('Welcome to Onboard', 'Choose how you want to access onboarding.') + roles
        if path in {'/employee-login', '/employer-login'}:
            employer = path == '/employer-login'
            title = 'Employer sign in' if employer else 'Employee sign in'
            sample = '<p class="sample-hint"><strong>Demo employer:</strong> hr@cedar.example<br><strong>Password:</strong> OnboardDemo!24</p>' if employer else ''
            notice = chip('Access granted') + ' ' if not employer and request.get('status') == 'Approved' else ''
            fields = field('Email address', 'email', request.get('email', '') if not employer else '', 'email', 'required autocomplete="username" maxlength="254"') + field('Password', 'password', kind='password', attrs='required autocomplete="current-password" maxlength="128"')
            extra = f'<div class="auth-links"><a class="auth-link" href="{ "/employer-application" if employer else "/signup"}">{"Register an employer" if employer else "Register as an employee"}</a></div>'
            return title, heading(title) + notice + sample + self.form(path, fields, 'Sign in') + extra + back
        if path == '/signup':
            title = 'Register for employee access'
            description = 'Enter your full name and email as they appear on the Excel roster your employer imported.'
            fields = field('Full name on your offer letter', 'name', attrs='required maxlength="100" autocomplete="name"')
            fields += field('Email on your offer', 'email', kind='email', attrs='required maxlength="254" autocomplete="username"')
            fields += field('Create password', 'password', kind='password', attrs='required minlength="8" maxlength="128" autocomplete="new-password"')
            fields += '<small>Use a sample password with at least eight characters.</small>'
            return title, heading(title, description) + self.form(path, fields, 'Register') + back
        if path == '/pending':
            if request.get('status') == 'Approved':
                title = 'Your access is confirmed'
                return title, heading(title, 'Sign in to continue onboarding.') + link('Employee sign in', '/employee-login', 'primary')
            title = 'Registration rejected'
            note = 'Your name and email did not match an imported roster entry. Check them against your offer letter before trying again.'
            return title, heading(title, note) + link('Try registration again', '/signup', 'primary') + back
        title = 'Employer application'
        fields = field('Company name', 'name', attrs='required maxlength="100"') + field('Work domain', 'domain', attrs='required maxlength="100"') + field('Hiring contact email', 'email', kind='email', attrs='required')
        return title, heading(title, 'Send your company details to the platform administrator.') + self.form(path, fields, 'Request approval') + back

    def access_review(self, request):
        granted = request['status'] == 'Approved'
        result = 'Access granted' if granted else 'Rejected'
        person = self.state['hires'].get(request.get('hire_id'))
        batch = self.state.get('batches', {}).get(person.get('batch'), {}) if person else {}
        details = facts([('Submitted name', request['name']), ('Submitted email', request['email']),
                         ('Joining batch', batch.get('name', '—')),
                         ('Start date', date_label(person['start']) if person else '—')])
        if (file := request.get('submitted_offer')):
            details += f'<div class="actions">{link("Download previous attachment", url("/download-submitted-offer", id=request["id"]))}<small>{e(file["name"])}</small></div>'
        reason = ('The employee can sign in and continue onboarding.' if granted
                  else 'The name and email did not match an imported roster entry.')
        return heading('Registration result', reason, link('Back to access results', '/permissions')) + panel('Submitted details', chip(result) + details)

    def candidate_card(self, name, chart, description, waiting, action):
        return (f'<article class="candidate-card">{chart}<div class="candidate-summary"><h3>{e(name)}</h3>'
                f'<small>{e(description)}</small><p>{e(waiting)}</p></div><div class="candidate-actions">{action}</div></article>')

    def task_list(self, person, tasks, return_to):
        if not tasks:
            return empty('No tasks in this view.')
        rows = []
        for task in tasks:
            task_id = task['id']
            editable = (task['owner'] == self.role or self.hr and task['owner'] != 'joiner') and task_id not in LINKED_TASKS.keys() | MANAGED_TASKS
            if task_id in LINKED_TASKS and self.role == 'joiner' and not task['done']:
                action = link('Open', LINKED_TASKS[task_id])
            elif editable:
                action = self.action('/task-status', 'Reopen' if task['done'] else 'Complete', id=person['id'], task=task_id, back=return_to)
            else:
                action = chip('Complete' if task['done'] else 'Pending')
            highlighted = ' focused-row' if self.query.get('task') == task_id else ''
            rows.append(f'<li id="task-{e(task_id)}" class="{highlighted.strip()}"><span class="task-mark {"complete" if task["done"] else ""}" '
                        f'aria-hidden="true">{"✓" if task["done"] else ""}</span><div><strong>{e(task["title"])}</strong><small>'
                        f'{e(ROLES[task["owner"]])} · {e(date_label(person["start"], task["offset"]))}</small></div><div class="task-action">{action}</div></li>')
        return f'<ul class="task-list">{"".join(rows)}</ul>'

    def first_day(self, person, info):
        count = sum(bool(task and task['done']) for _, task in info['readiness'])
        rows = []
        for label, task in info['readiness']:
            status = 'Ready' if task and task['done'] else 'Pending' if task else 'Unassigned'
            note = f'<small>Waiting on {e(ROLES[task["owner"]])}</small>' if status == 'Pending' else ''
            action = link('Open task', url('/candidate', id=person['id'], tab='Tasks', task=task['id']) + f'#task-{task["id"]}') if status == 'Pending' and (self.hr or self.role == task['owner']) else ''
            rows.append(f'<div><strong>{e(label)}</strong>{note}</div>{chip(status)}{action}')
        return f'<div class="section-head"><h3>First-day readiness</h3>{chip("Ready" if count == 4 else f"{count} of 4 ready")}</div>{lines(rows)}'

    def progress_details(self, person, info):
        remaining = lines([f'<div><strong>{e(task["title"])}</strong><small>Due {e(date_label(person["start"], task["offset"]))}</small></div>' for task in info['remaining']]) if info['remaining'] else empty('All candidate tasks are complete.')
        files = []
        for document in info['replacements']:
            action = link('Review document', url('/documents', id=person['id'], file=document['id'])) if self.hr else ''
            files.append(f'<div><strong>{e(document["name"])}</strong><p>{e(document.get("correction"))}</p></div>{action}')
        return (f'<div class="progress-detail">{ring(info["completed"], info["total"])}<div><strong>{info["completed"]} of {info["total"]} candidate tasks complete</strong>'
                f'<p>{e(info["waiting"])}</p></div></div><div class="progress-checklists"><section><h3>Not completed</h3>{remaining}</section>'
                f'<section><h3>Needs resubmission</h3>{lines(files) if files else empty("No documents need resubmission.")}</section></div>')

    def candidate_activity(self, person):
        access = access_for(self.state, person) or {}
        entries = sorted(person['activity'] + access.get('activity', []), key=lambda item: item['at'], reverse=True)
        if not entries:
            return empty('New activity will appear here.')
        rows = []
        for entry in entries:
            stamp = datetime.fromisoformat(entry['at']).astimezone().strftime('%b %d · %H:%M')
            action = link('Review document', url('/documents', id=person['id'], file=entry['document_id'])) if self.hr and entry.get('document_id') else ''
            rows.append(f'<li><strong>{e(entry["title"])}</strong><small>{e(entry["actor"])} · {e(stamp)}</small><p>{e(entry["detail"])}</p>{action}</li>')
        return f'<ol class="activity-list">{"".join(rows)}</ol>'

    def candidate(self):
        person = self.person()
        person_id = person['id']
        info = progress(self.state, person)
        labels = ['Progress', 'First day', 'Activity', 'Tasks', 'Messages']
        if self.hr:
            labels.append('Documents')
        if self.role in {'hr', 'leader', 'manager'}:
            labels.append('Feedback')
        active = self.query.get('tab', 'Progress')
        if active not in labels:
            active = 'Progress'
        path = url('/candidate', id=person_id, tab=active)
        render = {
            'Progress': lambda: self.progress_details(person, info), 'First day': lambda: self.first_day(person, info),
            'Activity': lambda: self.candidate_activity(person),
            'Tasks': lambda: self.task_list(person, [task for task in person['tasks'] if self.hr or task['owner'] == self.role], path),
            'Documents': lambda: link('Open document review', url('/documents', id=person_id)),
            'Messages': lambda: link('Open messages', url('/messages', id=person_id)),
            'Feedback': lambda: lines([f'<div><strong>{e(track)} · {e(feedback["rating"])}/5</strong><p>{e(feedback["comment"])}</p></div>'
                                       for track, feedback in person['feedback'].items() if self.hr or track == ('Project' if self.role == 'manager' else 'Company')]) if person['feedback'] else empty('No feedback has been submitted.'),
        }
        actions = self.action('/issue-offer', 'Issue sample offer', 'primary', id=person_id) if self.role in {'hr', 'recruiter'} and person['offer'] == 'Not issued' else ''
        if self.role in {'hr', 'manager'}:
            actions += link('Edit joining details', url('/joining', id=person_id))
        if self.hr:
            actions += self.action('/onboarding-status', 'Approve onboarding' if person['status'] == 'Pending' else 'Return to pending', id=person_id)
        summary = facts([('Onboarding approval', person['status']), ('Offer', person['offer']), ('Company buddy', person['company_buddy'] or 'Unassigned'),
                         ('Project buddy', person['project_buddy'] or 'Unassigned'), ('Site', person['venue'] or 'To be confirmed'),
                         ('Team', person.get('team') or 'Unassigned'), ('Location', person.get('location') or 'Unassigned')])
        identity = panel(person['name'], f'<div class="record-meta">{chip(info["status"])}<span>Starts {e(date_label(person["start"]))}</span></div><div class="actions">{actions}</div>')
        details = panel('Candidate progress', tabs([(label, url('/candidate', id=person_id, tab=label)) for label in labels], active) + render[active]())
        return heading('Joiner record', 'Track first-day readiness, tasks, corrections, and activity.', self.candidate_select('/candidate', person, tab=active)) + f'<div class="columns"><div class="stack">{identity}{details}</div>{panel("Joining summary", summary)}</div>'

    def documents(self):
        person = self.person()
        rows = []
        for file in person['documents']:
            file_id = file['id']
            path = url('/download', id=person['id'], file=file_id)
            note = f'<p>{e(file["correction"])}</p>' if file.get('correction') else ''
            actions = link('Download', path)
            if file['status'] not in {'Reviewed', 'Needs resubmission'}:
                actions += self.action('/document-reviewed', 'Mark reviewed', id=person['id'], file=file_id)
            if file['status'] != 'Needs resubmission':
                actions += link('Request correction', url('/document-correction', id=person['id'], file=file_id))
            focused = ' focused-row' if self.query.get('file') == file_id else ''
            rows.append(f'<li id="document-{e(file_id)}" class="document-row{focused}"><div><strong>{e(file["name"])}</strong><small>{e(file["kind"])}</small>{note}</div>'
                        f'{chip(file["status"])}<div class="row-actions">{actions}</div></li>')
        details = [(label, person['forms'][key]) for section in FORM_FIELDS.values() for label, key in section if person['forms'].get(key)]
        docs = f'<ul class="simple-list document-list">{"".join(rows)}</ul>' if rows else empty('No documents submitted for review.')
        verification = chip(person['verification'])
        if person['verification'] != 'Reviewed':
            verification += '<div class="actions">' + self.action('/verification', 'Record verification request' if person['verification'] == 'Not requested' else 'Mark verification reviewed', id=person['id']) + '</div>'
        return (heading('Document review', f'Review submissions and request corrections for {person["name"]}.', self.candidate_select('/documents', person))
                + f'<div class="columns">{panel("Submitted documents", docs)}<div class="stack">{panel("Background verification", verification)}'
                f'{panel("Employee form details", facts(details) if details else empty("No form details saved yet."))}</div></div>')

    def employee_corrections(self, person, kind=''):
        rows = [f'<div><strong>{e(file["name"])}</strong><p>{e(file.get("correction"))}</p></div>{link("Resubmit document", url("/resubmit", file=file["id"]), "primary")}'
                for file in corrections(person) if not kind or file['kind'] == kind]
        return panel('Needs resubmission', lines(rows), 'correction-panel') if rows else ''

    def buddy(self, name, project=False):
        title = 'Project buddy' if project else 'Company buddy'
        initials = ''.join(part[0] for part in name.split()[:2]) if name else '·'
        body = (f'<div class="person-card"><span class="avatar" aria-hidden="true">{e(initials)}</span><div><strong>{e(name or "Awaiting assignment")}</strong>'
                f'<small>{title}</small></div></div>{link("Open messages", "/messages")}')
        return panel(f'Your {title.lower()}', body)

    def employee_home(self):
        person = self.person()
        info = progress(self.state, person)
        first = info['remaining'][0] if info['remaining'] else None
        target = LINKED_TASKS.get(first['id'], '/ready' if first['track'] == 'Before joining' else '/' + first['track'].lower()) if first else '/feedback'
        welcome = (f'<div class="page-label">{e(person["employer"])} / Employee onboarding</div><section class="welcome"><div><h1>Welcome, {e(person["name"].split()[0])}.</h1>'
                   '<p>Your checklist, joining details, and people to contact in one place.</p>'
                   f'{link("Continue onboarding", target, "primary")}</div><div class="welcome-art" aria-hidden="true"><div class="art-ring"></div>'
                   '<div class="art-sheet"><span>✓</span><i></i><i></i><i></i></div><div class="art-check">✓</div></div></section>')
        metrics = ('<div class="metrics">' + panel('Start date', f'<strong>{e(date_label(person["start"]))}</strong>') + panel('Onboarding status', chip(info['status']))
                   + panel('Your progress', f'<div class="progress-detail">{ring(info["completed"], info["total"])}<strong>{info["completed"]} of {info["total"]} tasks</strong></div>') + '</div>')
        todo = panel('Your next steps', self.task_list(person, info['remaining'][:5], '/home'))
        side = panel('First day', facts([('Date', date_label(person['start'])), ('Location', person['venue'] or 'To be confirmed')]) + '<div class="actions">' + link('See joining details', '/ready') + '</div>')
        checklist = submission_checklist(person)
        complete = sum(status in {'Uploaded', 'Reviewed', 'Not applicable'} for _, _, status in checklist)
        submissions = panel('Forms and documents', f'<p>{complete} of {len(checklist)} pre-joining items ready</p>'
                            f'<div class="actions">{link("Open submission checklist", "/details")}</div>')
        return welcome + metrics + f'<div class="columns"><div class="stack">{self.employee_corrections(person)}{todo}</div><div class="stack">{submissions}{side}{self.buddy(person["company_buddy"])}</div></div>'

    def offer_page(self):
        person = self.person()
        preview = (f'<div class="offer-preview"><div class="brand">{logo()}</div><h3>Employment offer</h3><p>Prepared for <strong>{e(person["name"])}</strong></p>'
                   f'<p>Expected start date {e(date_label(person["start"]))}</p><p>{e(person["employer"])} welcomes you to review this sample offer.</p></div>')
        if person['offer'] == 'Not issued':
            preview = empty('Your recruiter will post the offer here when it is ready.')
        action = ''
        requested = self.employee_corrections(person, 'Signed offer')
        if person['offer'] != 'Not issued':
            action = '<div class="actions">' + link('Download sample offer', '/download-offer') + '</div>'
        if person['offer'] == 'Issued' and not requested:
            upload = field('Signed offer', 'file', kind='file', attrs='accept=".pdf,.doc,.docx" required')
            action += self.form('/offer', upload, 'Return signed offer', upload=True)
        return heading('Offer letter', 'Review your sample offer and return the signed copy.') + f'<div class="columns">{panel("Offer document", preview)}<div class="stack">{panel("Offer status", chip(person["offer"]) + action)}{requested}</div></div>'

    def submission_field(self, person, label, name):
        saved = person['forms'].get(name, '')
        if name in {'address', 'declaration'}:
            return area(label, name, saved)
        kind = 'tel' if name == 'phone' else 'email' if name == 'reference_email' else 'text'
        attrs = 'readonly' if name == 'name' else 'maxlength="500"'
        return field(label, name, person['name'] if name == 'name' else saved, kind, attrs)

    def details(self):
        person = self.person()
        section = self.query.get('section', 'Personal details')
        if section not in FORM_FIELDS:
            section = 'Personal details'
        hints = {
            'Personal details': 'Attach a file with your personal information and address.',
            'Employment': 'Attach your previous employment details. Ask HR what to provide if this is your first job.',
            'Education': 'Attach a file with your education details.',
            'Payroll': 'Attach the bank details form used for salary setup. Use fictional information in this demo.',
            'Application': 'Attach the completed employment application form provided by your employer.',
            'Declarations': 'Attach your completed criminal history declaration. Use fictional information in this demo.',
            'References': 'Attach the contact details of your references for the background check.',
            'Documents': 'Attach your work permit or visa if required. If it does not apply to you, mark it not applicable.',
            'Income tax declaration': 'After joining, upload the declaration form supplied by your employer when requested.',
        }
        profile = ''.join(self.submission_field(person, label, name) for label, name in FORM_FIELDS[section] if name != 'visa_applicability')
        file_kind = SUBMISSION_FILES[section]
        tax = section == 'Income tax declaration'
        file = field(f'File for {file_kind}', 'file', kind='file', attrs='accept=".pdf,.png,.jpg,.jpeg,.doc,.docx" required')
        fields = hidden('section', section) + hidden('intent', 'upload') + file
        attachments = [f'<div><strong>{e(item["kind"])}</strong><small>{e(item["name"])}</small></div>{chip(item["status"])}'
                       for item in person['documents'] if item['kind'] != 'Signed offer']
        checklist = submission_checklist(person)
        rows = [f'<div><strong>{e(item_label)}</strong></div>{chip(status)}{link("Upload" if status == "Missing" else "Open", url("/details", section=name))}'
                for name, item_label, status in checklist]
        legacy = person['forms_submitted'] and any(status == 'Missing' for _, _, status in checklist)
        summary = ('<p class="muted">Your earlier submission is saved. The updated checklist shows any newly added items to complete.</p>' if legacy else '')
        tab_names = {'Documents': 'Work permit or visa'}
        editor = tabs([(tab_names.get(name, name), url('/details', section=name)) for name in FORM_FIELDS], tab_names.get(section, section))
        if section in hints:
            editor += f'<p class="muted">{e(hints[section])}</p>'
        if section == 'Application' or tax:
            editor += '<div class="actions">' + link('Ask HR for the form', '/messages') + '</div>'
        editor += self.form('/details', fields, 'Upload file', upload=True)
        if section == 'Documents' and person['forms'].get('visa_applicability') != 'Not applicable':
            editor += '<div class="actions">' + self.action('/details', 'Mark not applicable', section=section, intent='draft', visa_applicability='Not applicable') + '</div>'
        if profile:
            draft_fields = hidden('section', section) + hidden('intent', 'draft') + f'<div class="form-grid">{profile}</div>'
            editor += '<details class="optional-details"><summary>Add details (optional)</summary>' + self.form('/details', draft_fields, 'Save details', 'secondary') + '</details>'
        submit_status = chip('Submitted') if person['forms_submitted'] and not legacy and not any(status == 'Needs resubmission' for _, _, status in checklist) else ''
        submit_all = '<div class="actions">' + self.action('/details', 'Submit documents', 'primary', section='Documents', intent='submit') + '</div>'
        side = (panel('Pre-joining submission checklist', summary + submit_status + lines(rows) + submit_all, 'submission-checklist')
                + panel('Uploaded documents', lines(attachments) if attachments else empty('No documents attached.')))
        return (heading('Forms and documents', 'Upload the files from your onboarding checklist and track their status.')
                + f'<div class="columns"><div class="stack">{panel("Upload documents", editor)}{self.employee_corrections(person)}</div><div class="stack">{side}</div></div>')

    def track(self, track):
        person = self.person()
        path = {'Before joining': '/ready', 'Company': '/company', 'Project': '/project'}[track]
        title = 'Getting ready' if track == 'Before joining' else f'{track} onboarding'
        checklist = panel('Readiness checklist' if path == '/ready' else f'{track} checklist', self.task_list(person, [task for task in person['tasks'] if task['track'] == track], path))
        if path == '/ready':
            welcome = next((item for item in self.state['content'] if item['type'] == 'Welcome'), None)
            side = panel('Joining details', facts([('Start date', date_label(person['start'])), ('Location', person['venue'] or 'To be confirmed')]))
            if welcome:
                side += panel(welcome['title'], f'<p>{e(welcome["body"])}</p>')
        elif path == '/company':
            side = panel('Company resources', lines([f'<div><strong>{e(item["title"])}</strong><p>{e(item["body"])}</p></div>' for item in self.state['content'] if item['type'] == 'Policy']))
            first_week = ['Flexible benefits plan', 'Medical insurance plan', 'Provident fund account opening or transfer']
            first_week = [f'<strong>{e(item)}</strong>' for item in first_week]
            first_week.insert(2, '<div><strong>Income tax declaration</strong></div>' + link('Open', url('/details', section='Income tax declaration')))
            side += panel('First-week setup', lines(first_week))
        else:
            side = panel('Project details', facts([('Time-entry code', person['work_code'] or 'To be assigned'), ('Budgeted hours', person['hours'] or 'To be assigned')]) + '<div class="actions">' + link('Request access', '/request') + '</div>')
        side += self.buddy(person['project_buddy'] if path == '/project' else person['company_buddy'], path == '/project')
        return title, heading(title, 'See assigned tasks and what is ready.') + f'<div class="columns">{checklist}<div class="stack">{side}</div></div>'

    def feedback(self):
        person = self.person()
        track = self.query.get('track', 'Company')
        if track not in {'Company', 'Project'}:
            track = 'Company'
        current = person['feedback'].get(track, {})
        fields = hidden('track', track) + select('How was your onboarding?', 'rating', [(str(n), f'{n}/5') for n in range(5, 0, -1)], current.get('rating', '5')) + area('What should we keep or improve?', 'comment', current.get('comment', ''))
        survey = tabs([(name, url('/feedback', track=name)) for name in ('Company', 'Project')], track) + (chip('Submitted') if current else '') + self.form('/feedback', fields, 'Update feedback' if current else 'Submit feedback')
        milestones = facts([('Networking', date_label(person['start'], 42)), ('Informal check-in', date_label(person['start'], 77)), ('Final feedback', date_label(person['start'], 84))])
        return heading('Onboarding feedback', 'Share company and project feedback at week 12.') + f'<div class="columns">{panel("Feedback survey", survey)}{panel("Upcoming milestones", milestones)}</div>'

    def dashboard_inbox(self):
        if self.role == 'joiner':
            count = len(unread_messages(self.person(), 'employee'))
            target = '/messages'
        else:
            count = sum(len(unread_messages(person, 'employer')) for person in self.state['hires'].values())
            target = url('/messages', view='inbox')
        badge = chip(unread_label(count)) if count else f'<span class="muted">{unread_label(count)}</span>'
        return (f'<section class="panel dashboard-inbox" aria-label="Inbox"><div class="row-actions"><h2>Inbox</h2>{badge}</div>'
                f'{link("Open inbox", target, "primary" if count else "secondary")}</section>')

    def employer_inbox(self, people):
        conversations = [(person, len(unread_messages(person, 'employer'))) for person in people if person['messages']]
        conversations.sort(key=lambda entry: not entry[1])
        count = sum(unread for _, unread in conversations)
        rows = []
        for person, unread in conversations:
            path = url('/messages', id=person['id'])
            status = chip(unread_label(unread)) if unread else ''
            rows.append(f'<div><a href="{e(path)}"><strong>{e(person["name"])}</strong></a><small>{e(person["email"])}</small></div>{status}')
        content = lines(rows) if rows else empty('No employee conversations yet.')
        return (heading('Inbox', unread_label(count), link('Messages & requests', '/messages'))
                + panel('Employee conversations', content, 'inbox-conversations'))

    def messages(self):
        employer = self.role != 'joiner'
        people = sorted(self.state['hires'].values(), key=lambda person: (person['name'].casefold(), person['email'])) if employer else []
        if employer and self.query.get('view') == 'inbox' and not self.query.get('id'):
            return self.employer_inbox(people)
        employee_id = self.query.get('id', 'all')
        person = self.state['hires'].get(employee_id) if employer else self.person()
        everyone = person is None
        audience = person['id'] if person else 'all'
        choices = [('all', 'Everyone')] + [(item['id'], f'{item["name"]} ({item["email"]})') for item in people]

        if everyone:
            by_broadcast = {item['broadcast']: item for employee in people for item in employee['messages'] if item.get('broadcast')}
            messages = list(by_broadcast.values())
        else:
            messages = person['messages']
        conversation = ''.join(self.message_card(item, employer and everyone) for item in messages)
        chat = '<div class="conversation">' + (conversation or empty('No messages to everyone yet.' if everyone else 'No messages yet.')) + '</div>'
        if self.state['communications']:
            recipient = select('Send to', 'id', [('', 'Choose a recipient'), *choices], '' if everyone else audience, 'required') if employer else ''
            compose = self.form('/messages', recipient + area('Message', 'text', required=True), 'Send message')
        else:
            compose = empty('Messaging is paused for this workspace.')

        scope = ''
        if employer:
            selector = (f'<form class="picker-form" action="/messages">{select("View messages and requests for", "id", choices, audience)}'
                        '<button class="button secondary">View</button></form>')
            scope = panel('Employee view', selector, 'message-scope')
        requests = self.message_requests(people if everyone else [person], everyone)
        threads = panel('Messages to everyone' if everyone else f'Conversation with {person["name"]}' if employer else 'Conversation', chat)
        composer = panel('Send a message', compose)
        inbox = link('Inbox', url('/messages', view='inbox')) if employer else ''
        return (heading('Messages & requests', 'Message everyone or an individual employee, and review their requests.' if employer else 'Keep in touch with your onboarding team.', inbox)
                + scope + f'<div class="columns"><div class="stack">{composer}{threads}</div>{requests}</div>')

    def assistant_reply(self, turn, latest=False):
        links = ''.join(link(label, path) for label, path in turn['links'])
        return (f'<article class="assistant-turn" {"id=latest" if latest else ""}>'
                f'<div class="assistant-question"><strong>You</strong><p>{e(turn["question"])}</p></div>'
                f'<div class="assistant-reply"><div class="row-actions"><strong>Onboard</strong>{chip(turn["source"])}</div>'
                f'<p>{e(turn["answer"])}</p>{f"<div class=row-actions>{links}</div>" if links else ""}</div></article>')

    def assistant_compose(self, dashboard=False):
        fields = '<label class="field">Your question<textarea name="question" rows="3" maxlength="600" required></textarea></label>'
        return self.form('/assistant', (hidden('return_to', 'dashboard') if dashboard else '') + fields, 'Send question')

    def dashboard_chat(self):
        transcript = assistant_history(self.state, self.session)
        latest = self.assistant_reply(transcript[-1]) if transcript else ''
        expanded = ' open' if self.query.get('chat') == 'open' else ''
        return (f'<details id="dashboard-chat" class="dashboard-chat"{expanded}>'
                '<summary class="button secondary">Ask AI</summary><section class="panel dashboard-chat-panel" aria-label="Onboard chat">'
                f'<div class="assistant-toolbar"><h2>Onboard chat</h2>{link("Open full chat", "/assistant")}</div>'
                f'{latest}{self.assistant_compose(dashboard=True)}</section></details>')

    def assistant(self):
        transcript = assistant_history(self.state, self.session)
        description = ('Ask about your next task, start date, or how to replace a document.' if self.role == 'joiner'
                       else 'Ask about employee onboarding, joining batches, and team tasks.')
        suggestions = SUGGESTIONS.get(self.role, SUGGESTIONS['team'])
        prompts = '<div class="row-actions assistant-prompts">' + ''.join(self.action('/assistant', prompt, question=prompt) for prompt in suggestions) + '</div>'
        turns = ''.join(self.assistant_reply(turn, latest=index == len(transcript) - 1) for index, turn in enumerate(transcript))
        mode = 'AI model configured' if gateway_configured() else 'Onboard guide mode'
        mode_hint = ('General questions may go to the AI provider. Onboard answers from employee records stay local.' if gateway_configured()
                     else 'Ask about your onboarding or use a suggested question below.')
        reset = self.action('/assistant', 'Clear chat', action='clear') if transcript else ''
        content = f'<div class="assistant-toolbar">{chip(mode)}{reset}</div><p class="muted">{mode_hint}</p>{prompts}{turns}{self.assistant_compose()}'
        return heading('AI assistant', description) + panel('Onboard chat', content, 'assistant-panel')

    def message_card(self, item, overview):
        badge = chip('Everyone') if item.get('broadcast') else ''
        count = f'<small>Sent to {item["recipient_count"]} employees</small>' if overview else ''
        return f'<div class="message"><div class="row-actions"><strong>{e(item["author"])}</strong>{badge}</div>{count}<p>{e(item["text"])}</p></div>'

    def message_requests(self, people, everyone):
        entries = [(person, item) for person in people for item in person['requests']]
        entries.sort(key=lambda pair: pair[1]['status'] != 'Open')
        rows = []
        for person, item in entries:
            author = f'<small>{e(person["name"])}</small>' if everyone else ''
            content = f'<div><strong>{e(item["title"])}</strong>{author}<p>{e(item["detail"])}</p></div>'
            actions = link('Open conversation', url('/messages', id=person['id'])) if everyone else ''
            if self.role != 'joiner' and item['status'] == 'Open':
                actions += self.action('/request-resolved', 'Resolve', id=person['id'], request=item['id'], view='all' if everyone else '')
            rows.append(content + chip(item['status']) + (f'<div class="row-actions">{actions}</div>' if actions else ''))
        action = link('New request', '/request') if self.role == 'joiner' else ''
        return panel('Requests from everyone' if everyone else 'Requests', (lines(rows) if rows else empty('No requests yet.')) + action, 'message-requests')

    def document_editor(self, path, person, file):
        if path == '/resubmit':
            kind = '.pdf,.doc,.docx' if file['kind'] == 'Signed offer' else '.pdf,.png,.jpg,.jpeg,.doc,.docx'
            fields = hidden('file_id', file['id']) + field('Replacement document', 'file', kind='file', attrs=f'accept="{kind}" required')
            note = f'<div class="correction-note"><strong>{e(file["name"])}</strong><p>{e(file.get("correction"))}</p></div>'
            back = '/offer' if file['kind'] == 'Signed offer' else '/details'
            return 'Resubmit document', heading('Resubmit document', 'Upload the replacement requested by your employer.', link('Back', back)) + panel('Employer note', note + self.form(path, fields, 'Submit replacement', upload=True))
        fields = hidden('id', person['id']) + hidden('file_id', file['id']) + area('What should the joiner correct?', 'note', required=True)
        return 'Request a correction', heading('Request a correction', file['name'], link('Back to documents', url('/documents', id=person['id']))) + panel('Correction note', self.form(path, fields, 'Send correction request'))

    def simple_editor(self, path):
        person = self.person()
        if path == '/joining':
            title, action = 'Edit joining details', 'Save details'
            back = url('/candidate', id=person['id'])
            fields = hidden('id', person['id'])
            if self.hr:
                fields += field('Company buddy', 'company_buddy', person['company_buddy'], attrs='maxlength="100"') + field('Joining venue', 'venue', person['venue'], attrs='maxlength="150"')
            fields += field('Project buddy', 'project_buddy', person['project_buddy'], attrs='maxlength="100"') + field('Time-entry code', 'work_code', person['work_code'], attrs='maxlength="100"') + field('Budgeted hours', 'hours', person['hours'], attrs='maxlength="100"')
        elif path == '/request':
            title, action, back = 'New request', 'Send request', '/messages'
            fields = field('Subject', 'title', attrs='required maxlength="100"') + area('What do you need?', 'detail', required=True)
        else:
            title, action = 'Help & support', 'Send request'
            back = '/home' if self.role == 'joiner' else '/admin' if self.role == 'admin' else '/employer'
            fields = field('Subject', 'title', attrs='required maxlength="100"') + area('What happened?', 'detail', required=True)
        return title, heading(title, actions=link('Back', back)) + panel('Details', self.form(path, fields, action))

    def templates(self):
        rows = []
        for task in self.state['template']:
            rows.append(f'<tr><td>{e(task["title"])}</td><td>{e(task["track"])}</td><td>{task["offset"]}</td><td>{e(ROLES[task["owner"]])}</td>'
                        f'<td>{link("Edit", url("/template-step", id=task["id"]))}</td></tr>')
        table = ('<div class="table-wrap"><table><thead><tr><th>Step</th><th>Track</th><th>Days from start</th><th>Assignee</th><th>Action</th></tr></thead>'
                 f'<tbody>{"".join(rows)}</tbody></table></div>')
        actions = '<div class="actions">' + chip(self.state['template_status']) + self.action('/publish-template', 'Publish template') + '</div>'
        return heading('Journey templates', 'Edit the checklist for future joiners.', link('Add step', '/template-step', 'primary')) + panel('Standard onboarding', actions + table)

    def content(self):
        rows = [f'<div><strong>{e(item["title"])}</strong><small>{e(item["type"])}</small><p>{e(item["body"])}</p></div>'
                f'{link("Edit", url("/content-edit", id=item["id"]))}' for item in self.state['content']]
        return heading('Forms & content', 'Manage welcome materials, policies, forms, and survey instructions.', link('New content', '/content-edit', 'primary')) + panel('Content library', lines(rows))

    def template_editor(self, path):
        item_id = self.query.get('id', '')
        if path == '/template-step':
            item = next((task for task in self.state['template'] if task['id'] == item_id), {})
            title = 'Edit step' if item else 'Add step'
            fields = field('Step name', 'title', item.get('title', ''), attrs='required maxlength="100"')
            fields += select('Track', 'track', [(value, value) for value in ('Before joining', 'Company', 'Project')], item.get('track', 'Before joining'))
            fields += field('Days from start', 'offset', item.get('offset', 0), 'number', 'required min="-365" max="365"')
            fields += select('Assignee', 'owner', [(key, label) for key, label in ROLES.items() if key != 'admin'], item.get('owner', 'hr'))
            back = '/templates'
        else:
            item = next((entry for entry in self.state['content'] if entry['id'] == item_id), {})
            title = 'Edit content' if item else 'New content'
            fields = field('Title', 'title', item.get('title', ''), attrs='required maxlength="100"')
            fields += select('Category', 'type', [(value, value) for value in ('Welcome', 'Policy', 'Form', 'Survey')], item.get('type', 'Welcome'))
            fields += area('Content', 'body', item.get('body', ''), True)
            back = '/content'
        return title, heading(title, actions=link('Back', back)) + panel('Details', self.form(path, hidden('id', item_id) + fields, 'Save'))

    def platform(self):
        if self.path == '/admin':
            rows = []
            for item in self.state['employers']:
                actions = ''
                if item['status'] != 'Approved':
                    actions = self.action('/employer-approve', 'Approve employer', 'primary', id=item['id']) + self.action('/employer-changes', 'Request changes', id=item['id'])
                rows.append(f'<div><strong>{e(item["name"])}</strong><small>{e(item["domain"])} · {e(item["email"])}</small></div>{chip(item["status"])}<div class="row-actions">{actions}</div>')
            return 'Employer approvals', heading('Employer approvals', 'Review employer applications.') + panel('Employer applications', lines(rows))
        sites = [f'<div><strong>{e(item["name"])}</strong></div>{chip("Active" if item["active"] else "Paused")}'
                 f'{self.action("/site-status", "Pause site" if item["active"] else "Activate site", id=item["id"])}'
                 for item in self.state['employers'] if item['status'] == 'Approved']
        sites_html = lines(sites) + '<div class="actions">' + self.action('/messaging-status', 'Pause messaging' if self.state['communications'] else 'Enable messaging') + '</div>'
        tickets = [f'<div><strong>{e(item["title"])}</strong><p>{e(item["detail"])}</p><small>{e(item["from"])}</small></div>{chip(item["status"])}'
                   + (self.action('/support-resolved', 'Resolve', id=item['id']) if item['status'] == 'Open' else '') for item in self.state['support']]
        return 'Platform settings & support', heading('Platform settings & support', 'Manage employer sites, messaging, and support.') + f'<div class="columns">{panel("Employer sites", sites_html)}{panel("Support queue", lines(tickets) if tickets else empty("No support requests yet."))}</div>'
