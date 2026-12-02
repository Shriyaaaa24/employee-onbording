"""Employer screens for Excel intake, batch approvals, and work queues."""

from datetime import date

from onboard_batch import STATES, WINDOWS, candidate_filters, queue_filters
from onboard_model import ROLES, date_label
from onboard_views import Views, chip, e, empty, field, heading, hidden, lines, link, panel, ring, select, tabs, url

PAGE_SIZE = 20


def page_slice(rows, query, path):
    pages = max(1, (len(rows) + PAGE_SIZE - 1) // PAGE_SIZE)
    try:
        page = min(pages, max(1, int(query.get('page', '1'))))
    except ValueError:
        page = 1
    start = (page - 1) * PAGE_SIZE
    finish = min(len(rows), start + PAGE_SIZE)
    kept = {key: value for key, value in query.items() if key != 'page' and value}
    controls = (link('Previous', url(path, **kept, page=page - 1)) if page > 1 else '')
    controls += (link('Next', url(path, **kept, page=page + 1)) if page < pages else '')
    label = f'{start + 1}–{finish} of {len(rows)}' if rows else '0 results'
    footer = f'<div class="page-controls"><span>{label}</span><div class="row-actions">{controls}</div></div>'
    return rows[start:finish], footer


def table(headers, rows):
    head = ''.join(f'<th scope="col">{e(name)}</th>' for name in headers)
    return f'<div class="table-wrap"><table><thead><tr>{head}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>'


def filter_form(path, fields, reset=None):
    return f'<form class="batch-filters" action="{e(path)}">{fields}<div class="row-actions"><button class="button primary">Apply filters</button>{link("Clear", reset or path)}</div></form>'


def metrics(items):
    return '<div class="metrics">' + ''.join(panel(label, f'<strong class="metric-number">{number}</strong>') for label, number in items) + '</div>'


class BatchViews(Views):
    def batch_choices(self):
        batches = self.state.get('batches', {})
        return [('', 'All joining batches')] + sorted(((item['id'], item['name']) for item in batches.values()), key=lambda pair: pair[1].casefold())

    def batch_field(self):
        return select('Joining batch', 'batch', self.batch_choices(), self.query.get('batch', ''))

    def team_location(self):
        people = self.state['hires'].values()
        return ''.join(select(label, name, [('', f'All {label.lower()}s')] + [(item, item) for item in
                              sorted({person[name] for person in people if person.get(name)}, key=str.casefold)], self.query.get(name, ''))
                       for name, label in [('team', 'Team'), ('location', 'Location')])

    def dashboard(self):
        people = candidate_filters(self.state, {})
        rejected = sum(request['status'] == 'Declined' for request in self.state['access'].values())
        upcoming = candidate_filters(self.state, {'window': '7', 'ready': 'no'})
        counts = {name: sum(info['status'] == name for _, info, _ in people) for name in STATES}
        corrections = sum(file['status'] == 'Resubmitted' for person, _, _ in people for file in person['documents'])
        laptops = len(queue_filters(self.state, {'due': 'week', 'task': 'laptop'}, 'it'))
        overdue_query = {'due': 'overdue', 'owner': 'all'}
        overdue = len(queue_filters(self.state, overdue_query, '' if self.hr else self.role))
        groups = []
        if self.hr:
            groups.extend([(corrections, 'replacements uploaded', link('Open replacements', '/candidates?needs=resubmitted')),
                           (laptops, 'laptops due in the next 7 days', link('Open IT queue', '/queue?owner=it&due=week&task=laptop'))])
        groups.append((overdue, 'overdue tasks', link('Open task queue', url('/queue', **overdue_query))))
        groups = [(count, label, action) for count, label, action in groups if count]
        notices = lines([f'<div><strong>{count} {e(label)}</strong></div>{action}' for count, label, action in groups]) if groups else empty('You’re up to date.')
        notices = ('<section class="notifications-popover" id="notifications" popover role="dialog" aria-labelledby="notification-title">'
                   '<div class="dialog-heading"><h2 id="notification-title">Notifications</h2><button class="button secondary" autofocus '
                   f'popovertarget="notifications" popovertargetaction="hide">Close</button></div>{notices}</section>')
        action = f'<button class="button secondary" popovertarget="notifications">Notifications ({sum(count for count, _, _ in groups)})</button>'
        stat_rows = [('Completed', counts['Completed']), ('Not started', counts['Not started'])]
        if self.hr:
            stat_rows.append(('Rejected registrations', rejected))
        stats = '<dl class="dashboard-stats">' + ''.join(f'<div><dt>{label}</dt><dd>{count}</dd></div>' for label, count in stat_rows) + '</dl>'
        overview = f'<div class="onboarding-overview">{ring(counts["Ongoing"], len(people), "ongoing", True)}{stats}</div>'
        candidates = ''.join(self.candidate_card(person['name'], ring(info['completed'], info['total']), f'{info["status"]} · Starts {date_label(person["start"])}',
                                                  info['waiting'], link('View progress', url('/candidate', id=person['id']))) for person, info, _ in people[:5])
        listing = f'<div class="candidate-list">{candidates}</div><div class="actions">{link("View all candidates", "/candidates")}</div>'
        alert = (f'<div class="batch-alert"><strong>{len(upcoming)} starting soon and not ready</strong>'
                 f'{link("View joiners", "/candidates?window=7&ready=no")}</div>') if upcoming else ''
        return (heading('Employer dashboard', 'Monitor onboarding batches and follow up on the work that needs attention.', action) + alert
                + f'<div class="columns dashboard-columns">{panel("Onboarding overview", overview)}{panel("Candidates", listing)}</div>') + notices

    def directory(self):
        people = candidate_filters(self.state, self.query)
        if self.query.get('needs') == 'resubmitted':
            people = [row for row in people if any(file['status'] == 'Resubmitted' for file in row[0]['documents'])]
        fields = field('Search candidates', 'q', self.query.get('q', ''), 'search') + self.batch_field() + self.team_location()
        fields += select('Start date', 'window', WINDOWS, self.query.get('window', ''))
        fields += select('Day-one readiness', 'ready', [('', 'Any readiness'), ('yes', 'Ready'), ('no', 'Not ready')], self.query.get('ready', ''))
        fields += select('Onboarding status', 'status', [('', 'Any status')] + [(name, name) for name in STATES], self.query.get('status', ''))
        if self.hr:
            fields += select('Documents', 'needs', [('', 'All documents'), ('resubmitted', 'Replacement uploaded')], self.query.get('needs', ''))
        selected, footer = page_slice(people, self.query, '/candidates')
        rows = []
        for person, info, ready in selected:
            percent = round(info['completed'] * 100 / info['total']) if info['total'] else 0
            meter = f'<div class="table-progress"><progress value="{percent}" max="100" aria-label="Candidate progress"></progress><span>{percent}%</span></div>'
            if self.hr and self.query.get('needs') == 'resubmitted':
                replacement = next(file for file in person['documents'] if file['status'] == 'Resubmitted')
                action = link('Review document', url('/documents', id=person['id'], file=replacement['id']))
            else:
                action = link('View progress', url('/candidate', id=person['id']))
            rows.append(f'<tr><td><strong>{e(person["name"])}</strong><small>{e(person["email"])}</small></td>'
                        f'<td>{e(date_label(person["start"]))}</td><td>{e(person.get("team") or "—")}<small>{e(person.get("location"))}</small></td>'
                        f'<td>{meter}{chip(info["status"])}</td><td>{chip("Ready" if ready else "Not ready")}</td>'
                        f'<td>{e(info["waiting"])}</td><td>{action}</td></tr>')
        listing = table(['Candidate', 'Start date', 'Team & location', 'Progress', 'First day', 'Next action', 'Actions'], rows) if rows else empty('No candidates match these filters.')
        return heading('Candidate directory', 'Find joiners by batch, start date, team, readiness, or status.') + panel('Candidate filters', filter_form('/candidates', fields)) + panel('Candidates', listing + footer, 'batch-panel')

    def batches(self):
        batch_id = self.query.get('batch') or next(iter(self.state.get('batches', {})), '')
        batch = self.state.get('batches', {}).get(batch_id)
        actions = link('Import Excel', '/batch-import', 'primary') if self.hr else ''
        choices = [item for item in self.batch_choices() if item[0]]
        if not batch:
            return heading('Joining batches', 'Bring employees with a shared intake into one workspace.', actions) + panel('Joining batches', empty('No batches yet. Import an Excel roster to create one.'))
        people = candidate_filters(self.state, {'batch': batch_id})
        counts = {name: sum(info['status'] == name for _, info, _ in people) for name in STATES}
        colors = ['#b94318', '#3b775a', '#d8c1b5', '#ecb77e']
        stops, cursor = [], 0
        for color, name in zip(colors, STATES):
            stop = cursor + counts[name] * 100 / max(len(people), 1)
            if stop > cursor:
                stops.append(f'{color} {cursor:.2f}% {stop:.2f}%')
            cursor = stop
        gradient = ', '.join(stops) if stops else '#f3e1d6 0% 100%'
        accessible = ', '.join(f'{counts[name]} {name.lower()}' for name in STATES)
        chart = (f'<div class="progress-ring large-ring batch-ring" role="img" aria-label="{e(accessible)}" style="background:conic-gradient({gradient})">'
                 f'<div><strong>{len(people)}</strong><small>joiners</small></div></div>')
        legend = '<dl class="dashboard-stats">' + ''.join(f'<div><dt><span class="legend-color" style="--swatch:{color}"></span>{name}</dt><dd>{counts[name]}</dd></div>' for color, name in zip(colors, STATES)) + '</dl>'
        upcoming = candidate_filters(self.state, {'batch': batch_id, 'window': '7', 'ready': 'no'})
        alert = f'<div class="batch-alert"><strong>{len(upcoming)} starting soon and not ready</strong>{link("View joiners", url("/candidates", batch=batch_id, window="7", ready="no"))}</div>' if upcoming else ''
        links = link('Open candidate directory', url('/candidates', batch=batch_id)) + link('Open team queue', url('/queue', batch=batch_id))
        if self.hr:
            links += link('View access results', url('/permissions', batch=batch_id)) + link('Assign batch task', url('/batch-task', batch=batch_id))
        choose = filter_form('/batches', select('Joining batch', 'batch', choices, batch_id))
        return heading('Joining batches', 'Track readiness and onboarding for each intake.', actions) + choose + alert + panel(batch['name'], f'<div class="onboarding-overview batch-overview">{chart}{legend}</div><div class="actions">{links}</div>')

    def intake(self):
        fields = field('Batch name', 'batch_name', attrs='required maxlength="100" placeholder="December intake"')
        fields += field('Excel or CSV file', 'file', kind='file', attrs='required accept=".xlsx,.csv"')
        fields += '<label class="check-field"><input type="checkbox" name="issued" value="yes" required> These rows are from issued offers.</label>'
        guide = ('<p>Use the first visible sheet. Include Full name, Email, Start date, Team, and Location. Use Excel dates or YYYY-MM-DD.</p>'
                 '<div class="row-actions">' + link('Download roster CSV template', '/batch-template') + link('Download 100 sample joiners', '/batch-sample') + '</div>')
        return heading('Import Excel', 'Upload an intake roster and review errors before creating joiner records.', link('Back to batches', '/batches')) + panel('Upload issued offers', guide + self.form('/batch-import', fields, 'Review import', upload=True))

    def review_import(self, review):
        errors = [row for row in review['rows'] if row['issues']]
        clean = [row for row in review['rows'] if not row['issues']]
        cards = metrics([('Rows in file', len(review['rows'])), ('Ready', len(clean)), ('To fix', len(errors))])
        if review.get('committed'):
            count = review.get('imported', 0)
            batch = review.get('batch')
            next_step = '<div class="row-actions">' + (link('Open batch', url('/batches', batch=batch), 'primary') if batch else '') + link('Import another file', '/batch-import') + '</div>'
            cards = metrics([('Rows in file', len(review['rows'])), ('Imported', count), ('To fix', len(errors))])
            good = ''
        else:
            next_step = '<div class="row-actions">' + (self.action('/batch-commit', f'Import {len(clean)} valid rows', 'primary') if clean else '') + link('Upload a different file', '/batch-import') + '</div>'
            good_rows = [f'<tr><td>{row["row"]}</td><td>{e(row["name"])}</td><td>{e(row["email"])}</td><td>{e(date_label(row["start"]))}</td><td>{e(row["team"])}</td></tr>' for row in clean[:10]]
            good = panel('Valid row preview', table(['Row', 'Name', 'Email', 'Start date', 'Team'], good_rows), 'batch-panel') if good_rows else ''
        bad_rows = [f'<tr><td>{row["row"]}</td><td>{e(row["name"] or "—")}</td><td>{e(" · ".join(row["issues"]))}</td></tr>' for row in errors[:20]]
        exceptions = panel('Rows to fix', table(['Row', 'Candidate', 'Issue'], bad_rows) + '<div class="actions">' + link('Download errors', '/batch-errors') + '</div>', 'batch-panel') if errors else ''
        title = 'Import complete' if review.get('committed') else 'Review Excel import'
        return title, heading(title, f'{review["batch_name"]} · {review["filename"]}', next_step) + cards + exceptions + good

    def permissions(self):
        labels = {'': 'All results', 'Approved': 'Access granted', 'Declined': 'Rejected'}
        status = self.query.get('status', '')
        status = status if status in labels else ''
        batch = self.query.get('batch', '')
        records = self.state['access'].values()
        if batch:
            emails = {person['email'] for person in self.state['hires'].values() if person.get('batch') == batch}
            records = [item for item in records if item['email'] in emails]
        results = [item for item in records if not status or item['status'] == status]
        selected, footer = page_slice(list(reversed(results)), self.query, '/permissions')
        rows = []
        for request in selected:
            result = 'Access granted' if request['status'] == 'Approved' else 'Rejected'
            rows.append(f'<tr><td><strong>{e(request["name"])}</strong></td><td>{e(request["email"])}</td>'
                        f'<td>{chip(result)}</td><td>{link("View result", url("/review-access", id=request["id"]))}</td></tr>')
        selector = filter_form('/permissions', self.batch_field() + hidden('status', status), url('/permissions', status=status))
        states_html = tabs([(label, url('/permissions', status=name, batch=batch)) for name, label in labels.items()], labels[status])
        listing = table(['Submitted name', 'Email', 'Result', 'Details'], rows) if rows else empty('No registrations in this view.')
        return heading('Access results', 'View employee registration results. New registrations are checked against the imported roster.') + panel('Registrations', selector + states_html + listing + footer)

    def team_queue(self):
        selected_role = self.query.get('owner', 'all') if self.hr else self.role
        queue_roles = {'all': 'All roles', **{key: value for key, value in ROLES.items() if key != 'admin'}}
        if selected_role not in queue_roles:
            selected_role = 'all'
        owner = '' if selected_role == 'all' else selected_role
        fields = field('Search candidates', 'q', self.query.get('q', ''), 'search') + self.batch_field() + self.team_location()
        if self.hr:
            fields += select('Assigned role', 'owner', list(queue_roles.items()), selected_role)
        tasks = {task['id']: task['title'] for person in self.state['hires'].values() for task in person['tasks'] if not owner or task['owner'] == owner}
        fields += select('Task', 'task', [('', 'All tasks')] + sorted(tasks.items(), key=lambda item: item[1]), self.query.get('task', ''))
        fields += select('Due date', 'due', [('', 'Any due date'), ('week', 'Next 7 days'), ('overdue', 'Overdue')], self.query.get('due', ''))
        fields += select('Status', 'status', [('', 'Open'), ('complete', 'Complete'), ('all', 'All statuses')], self.query.get('status', ''))
        people = queue_filters(self.state, self.query, owner)
        selected, pagination = page_slice(people, self.query, '/queue')
        rows = []
        for person, task, deadline in selected:
            status = 'Complete' if task['done'] else 'Overdue' if deadline < date.today() else 'Open'
            route = url('/candidate', id=person['id'], tab='Tasks', task=task['id']) + f'#task-{task["id"]}'
            rows.append(f'<tr><td><strong>{e(person["name"])}</strong><small>{e(person.get("team"))} · {e(person.get("location"))}</small></td>'
                        f'<td>{e(task["title"])}<small>{e(ROLES[task["owner"]])}</small></td><td>{e(date_label(deadline.isoformat()))}</td><td>{chip(status)}</td><td>{link("Open task", route)}</td></tr>')
        scope = {key: value for key, value in self.query.items() if key not in {'due', 'status'}}
        late = len(queue_filters(self.state, dict(scope, due='overdue'), owner))
        upcoming = len(queue_filters(self.state, dict(scope, due='week'), owner))
        listing = table(['Candidate', 'Task', 'Due', 'Status', 'Actions'], rows) if rows else empty('No tasks match these filters.')
        return heading('Team task queue', f'{queue_roles[selected_role]} · See assignments across joiners and focus on upcoming work.') + metrics([('Matching tasks', len(people)), ('Due in next 7 days', upcoming), ('Overdue', late)]) + panel('Queue filters', filter_form('/queue', fields)) + panel('Tasks', listing + pagination, 'batch-panel')

    def batch_task(self):
        choices = [item for item in self.batch_choices() if item[0]]
        if not choices:
            return heading('Assign batch task', actions=link('Back to batches', '/batches')) + panel('Joining batches', empty('Import a joining batch before assigning tasks.'))
        selected = self.query.get('batch') or choices[0][0]
        batch = self.state['batches'].get(selected)
        fields = select('Joining batch', 'batch', choices, selected)
        fields += field('Task name', 'title', attrs='required maxlength="100"')
        fields += select('Assigned role', 'owner', [(key, value) for key, value in ROLES.items() if key != 'admin'], 'hr')
        fields += select('Track', 'track', [(name, name) for name in ('Before joining', 'Company', 'Project')], 'Before joining')
        fields += field('Days from start', 'offset', '-7', 'number', 'required min="-365" max="365"')
        fields += field('Location (optional)', 'location', attrs='maxlength="80" placeholder="Leave blank for everyone in the batch"')
        assignments = (batch or {}).get('assignments', [])
        current = [f'<div><strong>{e(task["title"])}</strong><small>{e(ROLES[task["owner"]])} · {e(task["location"] or "All locations")}</small></div>' for task in assignments]
        return (heading('Assign batch task', 'Imported joiners reuse the published checklist. Add a shared or location-specific task here.', link('Back to batches', '/batches'))
                + panel('New batch task', self.form('/batch-task', fields, 'Apply to batch')) + panel('Batch-specific tasks', lines(current) if current else empty('No extra tasks assigned.'), 'batch-panel'))
