"""Local onboarding answers and an optional gateway-backed chat response."""

import json
import os
import re
from collections import Counter
from dataclasses import dataclass
from datetime import date, timedelta
from urllib.error import URLError
from urllib.request import Request, urlopen

from onboard_model import LINKED_TASKS, ROLES, corrections, date_label, due, progress, submission_checklist, unread_messages

HISTORY_LIMIT = 12


@dataclass(frozen=True)
class Topic:
    prompts: tuple[str, ...]
    reply: str
    links: tuple[tuple[str, str], ...] = ()
    record: str = ''


EMPLOYEE = (
    Topic(('what should i do next', 'my next task', 'what do i still need to finish', 'my progress', 'my checklist', 'tasks due', 'what is pending', 'how much have i completed'),
          'Your onboarding checklist shows which of your tasks are due and what to do next.', (('My onboarding', '/home'),), 'tasks'),
    Topic(('when do i start', 'start date', 'first day', 'joining date', 'office location', 'where should i go', 'readiness', 'laptop', 'badge'),
          'Getting ready shows your start date, joining location, and first-day checklist.', (('Getting ready', '/ready'),), 'first_day'),
    Topic(('replace a document', 'upload corrected document', 'resubmit', 'correction', 'rejected file', 'needs resubmission'),
          'Open Needs resubmission on My onboarding. Select Resubmit document to see HR’s note and upload a replacement.', (('My onboarding', '/home'),), 'corrections'),
    Topic(('return signed offer', 'offer letter', 'download offer', 'sign my offer'),
          'Open Offer letter to download the sample offer and return the signed copy. If HR requests a correction, use Resubmit document on that page.', (('Offer letter', '/offer'),)),
    Topic(('add my details', 'upload documents', 'which documents do i need', 'missing documents', 'personal details', 'employment education payroll', 'forms'),
          'Open Forms & documents, select an item, and upload its file. If the visa or work permit does not apply, use Not applicable. When the checklist is ready, choose Submit documents.', (('Forms & documents', '/details'),), 'documents'),
    Topic(('inbox', 'unread messages', 'new messages', 'message from hr', 'did hr reply', 'check messages'),
          'Open Inbox from My onboarding to read messages and reply to your onboarding team.', (('Open inbox', '/messages'),), 'inbox'),
    Topic(('who is my buddy', 'buddy', 'who to contact', 'ask hr', 'message', 'get help', 'raise a request'),
          'Use Messages & requests to contact your onboarding team or send a new request.', (('Messages & requests', '/messages'),), 'contacts'),
    Topic(('orientation', 'company onboarding', 'benefits', 'policies', 'timesheets', 'training'),
          'Company onboarding lists company orientation, policy and benefits tasks, and required training.', (('Company onboarding', '/company'),)),
    Topic(('project onboarding', 'project buddy', 'project tools', 'repository access', 'time entry code', 'budgeted hours'),
          'Project onboarding shows the project checklist, buddy, and time-entry details. Use Request access to ask for tools or documents.', (('Project onboarding', '/project'),)),
    Topic(('give feedback', 'feedback survey', 'week 12', 'company feedback', 'project feedback'),
          'Open Feedback to submit separate company and project surveys. The final feedback milestone is at week 12.', (('Feedback', '/feedback'),)),
)

TEAM = (
    Topic(('who is not ready', 'first day readiness', 'starting soon', 'candidate status', 'how many joiners', 'onboarding progress', 'candidate directory'),
          'The candidate directory filters by joining batch, start window, team, location, status, and readiness. Open a candidate for their progress and activity.', (('Candidate directory', '/candidates'),), 'overview'),
    Topic(('what tasks are overdue', 'team queue', 'assigned task', 'due date', 'laptop task', 'it queue', 'my tasks'),
          'Use Team task queue to filter by batch, team, task, and due date. Open a task to see it in the candidate’s record.', (('Overdue task queue', '/queue?due=overdue'),), 'queue'),
    Topic(('message everyone', 'send a private message', 'announce', 'messages', 'requests', 'contact employee', 'resolve request'),
          'In Messages & requests, use Send to to choose Everyone or an individual employee. Use Employee view to review and resolve requests for that audience.', (('Messages & requests', '/messages'),)),
    Topic(('inbox', 'unread messages', 'new replies', 'employee replies', 'who replied', 'unread replies'),
          'Open Inbox from the employer dashboard to see conversations with unread replies first. Opening a conversation marks its replies as read.', (('Open inbox', '/messages?view=inbox'),), 'inbox'),
    Topic(('joining batches', 'find a batch', 'filter by batch', 'batch progress'),
          'Joining batches shows the status breakdown and first-day readiness. Open a batch to see its candidate directory or team queue.', (('Joining batches', '/batches'),)),
)

HR = (
    Topic(('how do i import an excel roster', 'excel import', 'upload csv', 'csv template', 'duplicate rows', 'validate spreadsheet', 'download template'),
          'Go to Joining batches → Import Excel. Download the roster CSV template or upload an Excel or CSV file with Full name, Email, Start date, Team, and Location. Review any row errors before importing.', (('Import Excel', '/batch-import'), ('Download CSV template', '/batch-template'))),
    Topic(('why was registration rejected', 'name mismatch', 'rejected registration', 'access results', 'grant access', 'employee cannot register', 'approve registration'),
          'Registration checks the full name and email against the same imported roster row. A match grants access automatically. A mismatch is rejected and the employee can correct the details and retry.', (('Access results', '/permissions'),)),
    Topic(('document replacement', 'review a document', 'needs resubmission', 'request correction', 'review replacement', 'resubmitted files'),
          'Open Document review to download submissions, request a correction with a note, or mark a replacement reviewed. Notifications links to replacements waiting for review.', (('Document review', '/documents'),)),
    Topic(('edit checklist', 'journey template', 'publish template', 'assign a batch task', 'location specific tasks'),
          'Journey templates controls the checklist for future joiners. For a current intake, open the joining batch and select Assign batch task.', (('Journey templates', '/templates'), ('Joining batches', '/batches'))),
)


SUGGESTIONS = {
    'joiner': ('What should I do next?', 'Which documents do I need?', 'Do I have any unread messages?'),
    'hr': ('How do I import an Excel roster?', 'Who is not ready for day one?', 'Do I have any unread replies?'),
    'team': ('What tasks are overdue?', 'How do I message one employee?', 'How do I see batch progress?'),
}


def tokens(text):
    filler = {'a', 'an', 'i', 'the', 'to', 'for', 'is', 'do', 'my', 'how', 'in', 'can', 'where', 'on', 'of', 'me', 'please', 'any'}
    shorthand = {'msg': 'message', 'msgs': 'message', 'messages': 'message', 'docs': 'document', 'documents': 'document'}
    return tuple(shorthand.get(word, word) for word in re.findall(r'[a-z0-9]+', text.casefold()) if word not in filler)


def best_topic(question, topics):
    query = tokens(question)
    words = set(query)
    phrase = f' {" ".join(query)} '

    def score(topic):
        scores = []
        for example in topic.prompts:
            match = tokens(example)
            common = words.intersection(match)
            if query == match:
                scores.append((3, len(common), 1))
            elif f' {" ".join(match)} ' in phrase:
                scores.append((2 if len(common) > 1 else 1, len(common), 1))
            elif len(common) >= 2 and len(common) / len(set(match)) >= 0.6:
                scores.append((2, len(common), len(common) / len(words.union(match))))
        return max(scores, default=(0, 0, 0))

    ranked = [(score(topic), topic) for topic in topics]
    confidence, topic = max(ranked, key=lambda entry: entry[0])
    return topic if confidence[0] else None


def history(state, session, create=False):
    role = session['role']
    if role == 'joiner':
        person = state['hires'][session['hire_id']]
        return person.setdefault('assistant_history', []) if create else person.get('assistant_history', [])
    scope = f'{role}:{session["csrf"]}'
    chats = state.setdefault('assistant_chats', {}) if create else state.get('assistant_chats', {})
    if create and scope not in chats:
        while len(chats) >= 32:
            chats.pop(next(iter(chats)))
        chats[scope] = []
    return chats.get(scope, [])


def personal_answer(state, person, topic):
    if topic.record == 'tasks':
        info = progress(state, person)
        text = f'You have finished {info["completed"]} of {info["total"]} onboarding tasks.'
        task = min(info['remaining'], key=lambda item: item['offset'], default=None)
        if not task:
            return text + ' Your assigned employee checklist is complete.', topic.links
        page = LINKED_TASKS.get(task['id']) or {'Before joining': '/ready', 'Company': '/company', 'Project': '/project'}[task['track']]
        return text + f' Your next task is {task["title"]}, due {date_label(person["start"], task["offset"])}.', (('Open next task', page),)
    if topic.record == 'first_day':
        ready = sum(bool(task and task['done']) for _, task in progress(state, person)['readiness'])
        venue = f'Your joining venue is {person["venue"]}.' if person['venue'] else 'Your joining venue is still to be confirmed.'
        return f'Your start date is {date_label(person["start"])}. {venue} {ready} of 4 first-day items are ready.', topic.links
    if topic.record == 'corrections':
        count = len(corrections(person))
        prefix = f'You have {count} document{"s" if count != 1 else ""} to resubmit. ' if count else 'You have no documents awaiting resubmission. '
        return prefix + topic.reply, topic.links
    if topic.record == 'documents':
        missing = [label for _, label, status in submission_checklist(person) if status == 'Missing']
        needed = f'Still missing: {", ".join(missing)}.' if missing else 'No checklist uploads are missing.'
        return f'{needed} {topic.reply}', topic.links
    if topic.record == 'inbox':
        count = len(unread_messages(person, 'employee'))
        return f'You have {count} unread {"message" if count == 1 else "messages"}. {topic.reply}', topic.links
    buddy = person['company_buddy']
    return (f'Your company buddy is {buddy}. ' if buddy else 'Your company buddy is still to be assigned. ') + topic.reply, topic.links


def local_record_answer(state, session, topic):
    role = session['role']
    if role == 'joiner':
        return personal_answer(state, state['hires'][session['hire_id']], topic)
    people, today = state['hires'].values(), date.today()
    if topic.record == 'inbox':
        counts = [len(unread_messages(person, 'employer')) for person in people]
        replies = sum(counts)
        conversations = sum(bool(count) for count in counts)
        return (f'{replies} unread employee {"reply" if replies == 1 else "replies"} across '
                f'{conversations} {"conversation" if conversations == 1 else "conversations"}. {topic.reply}', topic.links)
    if topic.record == 'overview':
        records = [(person, progress(state, person)) for person in people]
        counts = Counter(info['status'] for _, info in records)
        not_ready = sum(today <= due(person['start']) <= today + timedelta(days=7)
                        and not all(task and task['done'] for _, task in info['readiness']) for person, info in records)
        response = (f'{len(people)} joiners are in the candidate directory. {counts["Ongoing"]} are onboarding and '
                    f'{counts["Completed"]} have completed onboarding. {not_ready} start within 7 days and are missing first-day items.')
        return response, topic.links + (('Starting soon and not ready', '/candidates?window=7&ready=no'),)
    total = sum(not task['done'] and (role == 'hr' or task['owner'] == role) and due(person['start'], task['offset']) < today
                for person in people for task in person['tasks'])
    return f'{total} open overdue tasks are visible to {ROLES[role]}. ' + topic.reply, topic.links


def gateway_configured():
    return bool(os.getenv('AI_GATEWAY_API_KEY') and os.getenv('ONBOARD_AI_MODEL'))


def gateway_answer(question, topics):
    if not gateway_configured():
        return None
    guide = '\n'.join(topic.reply for topic in topics)
    instructions = ('You are the Onboard help assistant. Answer the current question using only this reference. Be concise and use plain text. '
                    'If the reference does not answer the question, say so and direct the user to Messages & requests. '
                    'You cannot access records or change anything. Do not invent people, dates, or workflow steps.\nReference:\n' + guide)
    payload = dict(model=os.environ['ONBOARD_AI_MODEL'], max_tokens=350,
                   messages=[dict(role='system', content=instructions), dict(role='user', content=question)])
    request = Request('https://ai-gateway.vercel.sh/v1/chat/completions', data=json.dumps(payload).encode(), method='POST',
                      headers={'Authorization': f'Bearer {os.environ["AI_GATEWAY_API_KEY"]}', 'Content-Type': 'application/json'})
    try:
        with urlopen(request, timeout=8) as response:
            reply = json.load(response)['choices'][0]['message']['content']
        return reply.strip()[:1600] if isinstance(reply, str) and reply.strip() else None
    except (URLError, TimeoutError, OSError, ValueError, IndexError, KeyError, TypeError):
        return None


def answer(state, session, question):
    role = session['role']
    topics = EMPLOYEE if role == 'joiner' else HR + TEAM if role == 'hr' else TEAM
    topic = best_topic(question, topics)
    if topic and topic.record:
        response, links = local_record_answer(state, session, topic)
        return dict(question=question, answer=response, links=links, source='Onboard data')
    generated = gateway_answer(question, topics)
    if generated:
        return dict(question=question, answer=generated, links=topic.links if topic else (), source='AI response')
    if topic:
        return dict(question=question, answer=topic.reply, links=topic.links, source='Onboard guide')
    suggestions = SUGGESTIONS.get(role, SUGGESTIONS['team'])
    response = 'I can help with onboarding questions. Try one of these: ' + ' · '.join(suggestions)
    return dict(question=question, answer=response, links=(('Messages & requests', '/messages'),), source='Onboard guide')
