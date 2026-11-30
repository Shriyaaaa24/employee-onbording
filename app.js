const { roles, newHire, initial, dateFor } = OnboardData;
const app = document.querySelector('#app');
const dialog = document.querySelector('#dialog');
const notice = document.querySelector('#notice');
const storageKey = 'onboard-demo-v1';
const sessionKey = 'onboard-session-v1';
function readSession() {
  try { return JSON.parse(sessionStorage.getItem(sessionKey)); }
  catch { return null; }
}
function readState() {
  let data;
  try { data = JSON.parse(localStorage.getItem(storageKey)) || initial(); }
  catch { data = initial(); }
  data.accessRequests ??= [];
  return data;
}
let session = readSession();
let state = readState();
let pendingRequestId = sessionStorage.getItem('onboard-pending-v1');
let reviewedRequestId = sessionStorage.getItem('onboard-review-v1');
let permissionsView = 'Pending';
let accessError = '';
let recordTab = 'Tasks';
let surveyTrack = 'Company';
let formSection = 'Personal details';
let noticeTimer;

const icons = {
  home: '⌂', calendar: '▦', file: '▤', check: '✓', company: '▥', project: '◇',
  chat: '☏', feedback: '☆', people: '♧', settings: '⚙', library: '▧', help: '?',
  arrow: '↗', clock: '◷', offers: '▱', case: '▣', lock: '◈'
};
const joinerNav = [
  ['home', 'My onboarding', 'home'], ['offer', 'Offer letter', 'offers'], ['forms', 'My details', 'file'],
  ['ready', 'Getting ready', 'calendar'], ['company', 'Company onboarding', 'company'],
  ['project', 'Project onboarding', 'project'], ['messages', 'Messages & requests', 'chat'], ['feedback', 'Feedback', 'feedback']
];
const employerNav = [
  ['employer', 'Employer dashboard', 'home'], ['permissions', 'Permissions', 'lock'], ['record', 'Joiner record', 'people'], ['tasks', 'Assigned tasks', 'check'],
  ['review', 'Document review', 'file'], ['messages', 'Messages & requests', 'chat'], ['templates', 'Journey templates', 'calendar'],
  ['content', 'Forms & content', 'library']
];
const adminNav = [['approvals', 'Employer approvals', 'company'], ['settings', 'Settings & support', 'settings']];
const accessPages = ['signin', 'employee-login', 'employer-login', 'signup', 'pending', 'application'];
const employerRoles = Object.entries(roles).filter(([role]) => !['joiner', 'admin'].includes(role));

function esc(value = '') {
  return String(value).replace(/[&<>"']/g, character => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[character]);
}

function icon(name) { return `<span class="icon" aria-hidden="true">${icons[name] || '·'}</span>`; }
function chip(text) { return `<span class="chip ${['Complete', 'Approved', 'Reviewed', 'Published', 'Active', 'Submitted', 'Returned', 'Resolved'].includes(text) ? 'good' : 'waiting'}">${esc(text)}</span>`; }
function button(label, action, kind = 'primary', id = '') { return `<button class="button ${kind}" type="button" data-action="${action}" data-id="${esc(id)}">${esc(label)}</button>`; }
function link(label, page, kind = 'secondary') { return `<a class="button ${kind}" href="#${page}">${esc(label)}</a>`; }
function heading(title, detail, action = '') { return `<header class="page-heading"><div><h1>${esc(title)}</h1><p>${esc(detail)}</p></div>${action}</header>`; }
function panel(title, body, extra = '') { return `<section class="panel ${extra}"><h2>${esc(title)}</h2>${body}</section>`; }
function empty(message) { return `<p class="empty">${esc(message)}</p>`; }
function input(label, name, value = '', options = '') { return `<label class="field">${esc(label)}<input name="${name}" value="${esc(value)}" ${options}></label>`; }
function optionList(values, selected) { return values.map(([value, label]) => `<option value="${esc(value)}" ${selected === value ? 'selected' : ''}>${esc(label)}</option>`).join(''); }
function select(label, name, values, selected) { return `<label class="field">${esc(label)}<select name="${name}">${optionList(values, selected)}</select></label>`; }
function textarea(label, name, value = '', options = '') { return `<label class="field">${esc(label)}<textarea name="${name}" ${options}>${esc(value)}</textarea></label>`; }
function submit(label) { return `<button class="button primary" type="submit">${esc(label)}</button>`; }
function form(name, body, label) { return `<form data-form="${name}" class="form">${body}${label ? `<div class="actions">${submit(label)}</div>` : ''}</form>`; }
function tabs(values, current, action) { return `<div class="tabs" role="group" aria-label="Choose a view">${values.map(value => `<button type="button" data-action="${action}" data-id="${esc(value)}" aria-pressed="${current === value}">${esc(value)}</button>`).join('')}</div>`; }
function hire() {
  const id = session?.kind === 'employee' ? session.hireId : state.activeHire;
  return state.hires.find(person => person.id === id) || (session?.kind === 'employee' ? undefined : state.hires[0]);
}
function isEmployer() { return state.role !== 'joiner' && state.role !== 'admin'; }
function isHR() { return state.role === 'hr'; }
function navItems() {
  if (state.role === 'joiner') return joinerNav;
  if (state.role === 'admin') return adminNav;
  return employerNav.filter(([key]) => isHR() || !['permissions', 'templates', 'content', 'review'].includes(key));
}

function save() {
  const { role, activeHire, ...data } = state;
  localStorage.setItem(storageKey, JSON.stringify(data));
  if (session?.kind === 'employer') Object.assign(session, { role, activeHire });
  if (session) sessionStorage.setItem(sessionKey, JSON.stringify(session));
}

function syncSession() {
  if (session?.kind === 'employee') {
    const request = state.accessRequests.find(item => item.id === session.requestId);
    if (!request || request.status !== 'Approved' || request.hireId !== session.hireId || !hire()) session = null;
  } else if (session?.kind !== 'employer' || !Object.hasOwn(roles, session.role) || session.role === 'joiner') {
    session = null;
  }
  if (!session) sessionStorage.removeItem(sessionKey);
  state.role = session?.kind === 'employer' ? session.role : 'joiner';
  state.activeHire = session?.kind === 'employer' ? session.activeHire : session?.hireId;
}
function flash(message) {
  notice.textContent = message;
  notice.hidden = false;
  clearTimeout(noticeTimer);
  noticeTimer = setTimeout(() => { notice.hidden = true; }, 3600);
}
function go(page) {
  accessError = '';
  if (location.hash !== `#${page}`) history.pushState(null, '', `#${page}`);
  render();
  document.querySelector('main')?.focus({ preventScroll: true });
  window.scrollTo(0, 0);
}
function pageKey() {
  const key = location.hash.slice(1);
  if (!session) {
    if (key === 'pending' && !state.accessRequests.some(request => request.id === pendingRequestId)) return 'signup';
    return accessPages.includes(key) ? key : 'signin';
  }
  if (key === 'permission-request' && isHR()) return key;
  return [...navItems().map(item => item[0]), 'help'].includes(key) ? key : navItems()[0][0];
}

function logo() { return `<span class="brand-mark" aria-hidden="true">↗</span><span>Onboard</span>`; }
function shell(page, body) {
  const links = navItems().map(([key, label, symbol]) => `<a href="#${key}" class="nav-link ${page === key ? 'selected' : ''}" ${page === key ? 'aria-current="page"' : ''}>${icon(symbol)}${esc(label)}</a>`).join('');
  const name = state.role === 'joiner' ? hire().name : roles[state.role];
  return `<div class="layout">
    <aside class="sidebar" id="sidebar"><a class="brand" href="#${navItems()[0][0]}">${logo()}</a>
      <div class="workspace">${icon(state.role === 'admin' ? 'settings' : 'company')}<div><strong>${state.role === 'admin' ? 'Platform workspace' : esc(hire().employer)}</strong><small>${state.role === 'joiner' ? 'Employee workspace' : esc(roles[state.role])}</small></div></div>
      <nav aria-label="Main navigation">${links}</nav><div class="sidebar-footer"><a class="nav-link" href="#help">${icon('help')}Help & support</a>${button('Sign out', 'sign-out', 'secondary')}</div>
    </aside>
    <div class="workspace-content"><header class="topbar"><div class="topbar-start">${button('Menu', 'menu', 'secondary')}<span>${esc(page === 'permission-request' ? 'Permissions' : navItems().find(([key]) => key === page)?.[1] || 'Help & support')}</span></div><div class="account"><span class="demo-label">Demo workspace</span>${isEmployer() ? `<label class="role-control"><span class="sr-only">Preview employer role</span><select id="role-select" aria-label="Preview employer role">${optionList(employerRoles, state.role)}</select></label>` : ''}<span class="avatar" title="${esc(name)}" aria-hidden="true">${esc(name.split(' ').slice(0, 2).map(part => part[0]).join(''))}</span></div></header>
      <main id="main" tabindex="-1">${body}</main></div></div>`;
}

function taskList(tasks, options = {}) {
  if (!tasks.length) return empty('No tasks in this view.');
  return `<ul class="task-list">${tasks.map(task => {
    const editable = task.owner === state.role || (isHR() && task.owner !== 'joiner');
    const canToggle = editable && !task.page && !['company-buddy', 'project-buddy', 'joining-details', 'work-code'].includes(task.id);
    let action = chip(task.done ? 'Complete' : options.waiting || 'Pending');
    if (task.page && state.role === 'joiner' && !task.done) {
      action = task.page === 'feedback' ? button('Open', 'open-feedback', 'secondary', task.track) : link('Open', task.page);
    } else if (canToggle) {
      action = button(task.done ? 'Reopen' : 'Complete', 'toggle-task', 'secondary', task.id);
    }
    return `<li><span class="task-mark ${task.done ? 'complete' : ''}" aria-hidden="true">${task.done ? '✓' : ''}</span><div><strong>${esc(task.title)}</strong><small>${esc(roles[task.owner])} · ${esc(dateFor(hire().start, task.offset))}</small></div><div class="task-action">${action}</div></li>`;
  }).join('')}</ul>`;
}

function buddyCard(label, name, description) {
  return `<div class="person-card"><span class="avatar">${name ? esc(name.split(' ').map(part => part[0]).join('').slice(0, 2)) : '·'}</span><div><strong>${esc(name || 'Awaiting assignment')}</strong><small>${esc(label)}</small></div></div><p class="muted">${esc(description)}</p>${link('Open messages', 'messages')}`;
}

function homePage() {
  const person = hire();
  const own = person.tasks.filter(task => task.owner === 'joiner');
  const done = own.filter(task => task.done).length;
  const next = own.find(task => !task.done);
  const percent = own.length ? Math.round(done * 100 / own.length) : 100;
  return `<div class="page-label">${esc(person.employer)} / Employee onboarding</div>
    <section class="welcome"><div><h1>Welcome, ${esc(person.name.split(' ')[0])}.</h1><p>Your checklist, joining details, and people to contact in one place.</p>${next ? (next.page ? link('Continue onboarding', next.page, 'primary') : link('Continue onboarding', next.track === 'Before joining' ? 'ready' : next.track.toLowerCase(), 'primary')) : link('Review your feedback', 'feedback', 'primary')}</div>
    <div class="welcome-art" aria-hidden="true"><div class="art-ring"></div><div class="art-sheet"><span>✓</span><i></i><i></i><i></i></div><div class="art-check">✓</div></div></section>
    <div class="metrics"><div class="panel metric">${icon('calendar')}<div><span>Start date</span><strong>${esc(dateFor(person.start))}</strong></div></div><div class="panel metric">${icon('clock')}<div><span>Onboarding status</span>${chip(person.status)}</div></div><div class="panel metric">${icon('check')}<div><span>Your progress</span><strong>${done} of ${own.length} tasks</strong><progress aria-label="Your progress" value="${percent}" max="100">${percent}%</progress></div></div></div>
    <div class="columns">${panel('Your next steps', taskList(own.filter(task => !task.done).slice(0, 5)))}<div class="stack">${panel('First day', `<dl class="details"><dt>Date</dt><dd>${esc(dateFor(person.start))}</dd><dt>Location</dt><dd>${esc(person.venue || 'To be confirmed')}</dd></dl>${link('See joining details', 'ready')}`)}${panel('Your company buddy', buddyCard('Company buddy', person.companyBuddy, 'Ask about your first day, the office, or anything you need before joining.'))}</div></div>`;
}

function offerPage() {
  const person = hire();
  const available = person.offer !== 'Not issued';
  const preview = available ? `<div class="offer-preview"><div class="brand">${logo()}</div><h3>Employment offer</h3><p>Prepared for <strong>${esc(person.name)}</strong></p><p>Expected start date ${esc(dateFor(person.start))}</p><p>${esc(person.employer)} welcomes you to review this sample offer.</p></div>` : empty('Your recruiter will post the offer here when it is ready.');
  return heading('Offer letter', 'Review your offer and return the signed copy.') + `<div class="columns">${panel('Offer document', preview)}${panel('Offer status', `${chip(person.offer)}${available ? `<div class="stack action-stack">${button('Download sample offer', 'download-offer', 'secondary')}${person.offer === 'Issued' ? form('return-offer', `<label class="field">Signed offer<input name="file" type="file" accept=".pdf,.doc,.docx" required></label>`, 'Return signed offer') : ''}</div>` : ''}`)}</div>`;
}

const formFields = {
  'Personal details': [['Full name', 'name'], ['Phone number', 'phone'], ['Address', 'address']], Employment: [['Previous employer', 'employer'], ['Job title', 'title']],
  Education: [['Institution', 'school'], ['Qualification', 'qualification']], Payroll: [['Bank name', 'bank'], ['Payroll reference', 'payroll']],
  References: [['Reference name', 'reference'], ['Reference email', 'referenceEmail'], ['Declaration notes', 'declaration']], Documents: []
};

function formsPage() {
  const person = hire();
  const fields = formFields[formSection].map(([label, key]) => input(label, key, key === 'name' ? person.name : person.forms[key] || '', key === 'name' ? 'readonly' : key === 'phone' ? 'type="tel"' : '')).join('');
  const uploaded = person.uploads.filter(upload => upload.kind === 'Onboarding document');
  const attachment = formSection === 'Documents' ? '<label class="field">Supporting document, such as a visa or work permit<input type="file" name="file" accept=".pdf,.png,.jpg,.jpeg,.doc,.docx"></label>' : '';
  const formBody = `<div class="form-grid">${fields}</div>${attachment}<div class="actions"><button class="button primary" type="submit" name="intent" value="${formSection === 'Documents' ? 'submit' : 'next'}">${formSection === 'Documents' ? 'Submit details' : 'Save and continue'}</button><button class="button secondary" type="submit" name="intent" value="draft">Save draft</button></div>`;
  return heading('Add your details', `Welcome, ${person.name.split(' ')[0]}. Complete your details and attach any supporting documents.`) + `<div class="columns">${panel('Your information', tabs(Object.keys(formFields), formSection, 'form-section') + form('joiner-forms', formBody))}${panel('Submission status', `${chip(person.tasks.find(task => task.id === 'forms')?.done ? 'Submitted' : 'Pending')}${uploaded.length ? `<ul class="simple-list">${uploaded.map(file => `<li>${esc(file.name)} ${chip(file.status)}</li>`).join('')}</ul>` : empty('No documents attached.')}`)}</div>`;
}

function readyPage() {
  const person = hire();
  const welcome = state.content.find(item => item.type === 'Welcome');
  return heading('Getting ready', 'Everything you need before your first day.') + `<div class="columns">${panel('Readiness checklist', taskList(person.tasks.filter(task => task.track === 'Before joining')))}<div class="stack">${panel('Joining details', `<dl class="details"><dt>Start date</dt><dd>${esc(dateFor(person.start))}</dd><dt>Location</dt><dd>${esc(person.venue || 'To be confirmed')}</dd></dl>`)}${panel(welcome?.title || 'Welcome', `<p>${esc(welcome?.body || 'Your company overview will appear here.')}</p>`)}${panel('Your company buddy', buddyCard('Company buddy', person.companyBuddy, 'Get help with relocation or first-day questions.'))}</div></div>`;
}

function trackPage(track) {
  const person = hire();
  const isProject = track === 'Project';
  return heading(`${track} onboarding`, isProject ? 'Get access, meet your team, and start your assignment.' : 'Get settled with company orientation, policies, and benefits.') + `<div class="columns">${panel(`${track} checklist`, taskList(person.tasks.filter(task => task.track === track)))}<div class="stack">${isProject ? panel('Project details', `<dl class="details"><dt>Time-entry code</dt><dd>${esc(person.workCode || 'To be assigned')}</dd><dt>Budgeted hours</dt><dd>${esc(person.hours || 'To be assigned')}</dd></dl>${button('Request access', 'new-request')}`) : panel('Company resources', `<ul class="simple-list">${state.content.filter(item => item.type === 'Policy').map(item => `<li><strong>${esc(item.title)}</strong><p>${esc(item.body)}</p></li>`).join('')}</ul>`)}${panel(isProject ? 'Your project buddy' : 'Your company buddy', buddyCard(isProject ? 'Project buddy' : 'Company buddy', isProject ? person.projectBuddy : person.companyBuddy, isProject ? 'Get help with access, project practices, and introductions.' : 'Get help finding the right person or resource.'))}</div></div>`;
}

function messagesPage() {
  const person = hire();
  const canReply = state.role === 'joiner' || state.communications;
  return heading('Messages & requests', state.role === 'joiner' ? 'Get help from your onboarding team.' : `Manage onboarding communication for ${person.name}.`) + `<div class="columns">${panel('Conversation', `<div class="conversation">${person.messages.length ? person.messages.map(message => `<div class="message"><strong>${esc(message.author)}</strong><p>${esc(message.text)}</p></div>`).join('') : empty('No messages yet.')}</div>${canReply && state.communications ? form('message', textarea('Message', 'text', '', 'required maxlength="1000" rows="3"'), 'Send message') : empty('Messaging is paused for this workspace.')}`)}${panel('Requests', `${person.requests.length ? `<ul class="simple-list">${person.requests.map(item => `<li><div><strong>${esc(item.title)}</strong><p>${esc(item.detail)}</p></div>${chip(item.status)}${isEmployer() && item.status === 'Open' ? button('Resolve', 'resolve-request', 'secondary', item.id) : ''}</li>`).join('')}</ul>` : empty('No requests yet.')}${state.role === 'joiner' ? button('New request', 'new-request', 'secondary') : ''}`)}</div>`;
}

function feedbackPage() {
  const person = hire();
  const existing = person.feedback[surveyTrack];
  const milestone = (label, offset) => `<div><strong>${label}</strong><small>${esc(dateFor(person.start, offset))}</small></div>`;
  return heading('Onboarding feedback', 'Share how company and project onboarding went.') + `<div class="columns">${panel('Feedback survey', tabs(['Company', 'Project'], surveyTrack, 'survey-track') + (existing ? `<p>${chip('Submitted')}</p>` : '') + form('feedback', select('How was your onboarding?', 'rating', [['5', '5 · Excellent'], ['4', '4 · Good'], ['3', '3 · Okay'], ['2', '2 · Needs improvement'], ['1', '1 · Poor']], existing?.rating || '5') + textarea('What should we keep or improve?', 'comment', existing?.comment || '', 'maxlength="1000" rows="5"'), existing ? 'Update feedback' : 'Submit feedback'))}${panel('Upcoming milestones', `<div class="milestones">${milestone('Networking event', 42)}${milestone('Informal check-in', 77)}${milestone('Final feedback', 84)}</div>`)}</div>`;
}

function employerPage() {
  const people = state.hires;
  const rows = people.map(person => `<tr><td><button type="button" class="text-button" data-action="open-record" data-id="${esc(person.id)}">${esc(person.name)}</button><small>${esc(person.email)}</small></td><td>${esc(dateFor(person.start))}</td><td>${esc(person.employer)}</td><td>${chip(person.status)}</td></tr>`).join('');
  return heading('Employer dashboard', 'Track starts, assign work, and follow up with new joiners.', ['hr', 'recruiter'].includes(state.role) ? button('Invite joiner', 'invite') : '') + `<div class="metrics"><div class="panel metric">${icon('people')}<div><span>New joiners</span><strong>${people.length}</strong></div></div><div class="panel metric">${icon('clock')}<div><span>Pending</span><strong>${people.filter(person => person.status === 'Pending').length}</strong></div></div><div class="panel metric">${icon('check')}<div><span>Approved</span><strong>${people.filter(person => person.status === 'Approved').length}</strong></div></div></div>${panel('New joiners', `<div class="table-wrap"><table><thead><tr><th>Name</th><th>Start date</th><th>Employer</th><th>Overall status</th></tr></thead><tbody>${rows}</tbody></table></div>`)}`;
}

function permissionsPage() {
  const requests = state.accessRequests.filter(request => request.status === permissionsView);
  const rows = requests.map(request => `<tr><td><strong>${esc(request.name)}</strong></td><td>${esc(request.email)}</td><td>${chip(request.status === 'Pending' ? 'Pending approval' : request.status)}</td><td>${button('Review', 'open-permission', 'secondary', request.id)}</td></tr>`).join('');
  return heading('Employee access requests', 'Review requests from new joiners before granting access.') + panel('Permissions', tabs(['Pending', 'Approved', 'Declined'], permissionsView, 'permission-tab') + (rows ? `<div class="table-wrap"><table><thead><tr><th scope="col">Submitted name</th><th scope="col">Email</th><th scope="col">Status</th><th scope="col">Action</th></tr></thead><tbody>${rows}</tbody></table></div>` : empty(`No ${permissionsView.toLowerCase()} requests.`)));
}

function permissionRequestPage() {
  const request = state.accessRequests.find(item => item.id === reviewedRequestId);
  if (!request) return permissionsPage();
  const offer = OnboardAuth.offerFor(state.hires, request);
  const matching = OnboardAuth.offerMatches(offer, request);
  const description = !offer ? 'No issued offer was found for this email.' : matching ? 'The name and email match an issued offer.' : 'The submitted name differs from the offer letter.';
  return heading('Review access request', 'Compare the employee’s signup with the offer before approving.', link('Back to permissions', 'permissions')) + `<div class="columns">${panel('Request details', `<dl class="details"><dt>Submitted name</dt><dd>${esc(request.name)}</dd><dt>Name on offer letter</dt><dd>${esc(offer?.name || 'No issued offer found')}</dd><dt>Email address</dt><dd>${esc(request.email)}</dd><dt>Offer email</dt><dd>${esc(offer?.email || '—')}</dd><dt>Employer</dt><dd>${esc(offer?.employer || '—')}</dd></dl>`)}${panel('Access decision', `${chip(request.status === 'Pending' ? 'Pending approval' : request.status)}<p class="decision-detail">${description}</p>${request.status === 'Pending' ? `<div class="actions">${matching ? button('Approve access', 'approve-access', 'primary', request.id) : ''}${button('Decline request', 'decline-access', 'secondary', request.id)}</div>` : ''}`)}</div>`;
}

function hireSelect() {
  return `<label class="picker">New joiner<select id="hire-select">${optionList(state.hires.map(person => [person.id, person.name]), hire().id)}</select></label>`;
}

function recordPage() {
  const person = hire();
  const accessTasks = isHR() ? person.tasks : person.tasks.filter(task => task.owner === state.role);
  const recordTabs = isHR() ? ['Tasks', 'Documents', 'Messages', 'Feedback'] : ['Tasks', 'Messages', ...(['leader', 'manager'].includes(state.role) ? ['Feedback'] : [])];
  if (!recordTabs.includes(recordTab)) recordTab = 'Tasks';
  const content = {
    Tasks: () => taskList(accessTasks), Documents: () => `<p>${esc(person.uploads.length)} document(s) received.</p>${link('Open document review', 'review')}`,
    Messages: () => link('Open messages', 'messages'), Feedback: () => {
      const entries = Object.entries(person.feedback).filter(([track]) => isHR() || track === (state.role === 'manager' ? 'Project' : 'Company'));
      return entries.length ? `<ul class="simple-list">${entries.map(([track, entry]) => `<li><div><strong>${esc(track)} · ${esc(entry.rating)}/5</strong><p>${esc(entry.comment || 'No comments')}</p></div></li>`).join('')}</ul>` : empty('No feedback has been submitted for this view.');
    }
  };
  const actions = [
    ['hr', 'recruiter'].includes(state.role) && person.offer === 'Not issued' ? button('Issue sample offer', 'issue-offer') : '',
    isHR() || state.role === 'manager' ? button('Edit joining details', 'joining-details', 'secondary') : '',
    isHR() ? button(person.status === 'Pending' ? 'Approve onboarding' : 'Return to pending', 'approval', 'secondary') : ''
  ].join('');
  return heading('Joiner record', 'Follow the offer, readiness, and onboarding milestones.', hireSelect()) + `<div class="columns"><div class="stack">${panel(person.name, `<div class="record-meta">${chip(person.status)} <span>${esc(dateFor(person.start))}</span></div><div class="actions">${actions}</div>`)}${panel('Onboarding activity', tabs(recordTabs, recordTab, 'record-tab') + content[recordTab]())}</div>${panel('Joining summary', `<dl class="details"><dt>Offer</dt><dd>${esc(person.offer)}</dd><dt>Company buddy</dt><dd>${esc(person.companyBuddy || 'Unassigned')}</dd><dt>Project buddy</dt><dd>${esc(person.projectBuddy || 'Unassigned')}</dd><dt>Site</dt><dd>${esc(person.venue || 'To be confirmed')}</dd></dl>`)}</div>`;
}

function tasksPage() {
  return heading('Assigned tasks', `${roles[state.role]} checklist for ${hire().name}.`, hireSelect()) + panel('Tasks for this role', taskList(hire().tasks.filter(task => task.owner === state.role)));
}

function reviewPage() {
  const person = hire();
  const submissions = Object.entries(person.forms);
  const docs = person.uploads.length ? `<ul class="simple-list">${person.uploads.map(file => `<li><div><strong>${esc(file.name)}</strong><small>${esc(file.kind)}</small></div>${chip(file.status)}<div class="actions">${button('Download', 'download-document', 'secondary', file.id)}${file.status !== 'Reviewed' ? button('Mark reviewed', 'review-file', 'secondary', file.id) : ''}${file.status !== 'Correction requested' ? button('Request correction', 'correction', 'secondary', file.id) : ''}</div></li>`).join('')}</ul>` : empty('No documents submitted for review.');
  return heading('Document review', 'Review supporting files and request corrections.', hireSelect()) + `<div class="columns">${panel('Submitted documents', docs)}<div class="stack">${panel('Background verification', `<p>${chip(person.verification)}</p>${person.verification === 'Not requested' ? button('Record verification request', 'verification') : person.verification === 'Requested' ? button('Mark verification reviewed', 'verification') : ''}`)}${panel('Submitted form details', submissions.length ? `<dl class="details">${submissions.map(([name, value]) => `<dt>${esc(Object.values(formFields).flat().find(([, key]) => key === name)?.[0] || name)}</dt><dd>${esc(value)}</dd>`).join('')}</dl>` : empty('No form details saved yet.'))}</div></div>`;
}

function templatesPage() {
  const template = state.template;
  const rows = template.tasks.map(task => `<tr><td>${esc(task.title)}</td><td>${esc(task.track)}</td><td>${task.offset}</td><td>${esc(roles[task.owner])}</td><td>${button('Edit', 'edit-template-task', 'secondary', task.id)}</td></tr>`).join('');
  return heading('Journey templates', 'Set due dates and role owners for new onboarding plans.', button('Add step', 'edit-template-task')) + panel(template.name, `<div class="actions">${chip(template.state)} ${button('Publish template', 'publish-template', 'secondary')}</div><div class="table-wrap"><table><thead><tr><th>Step</th><th>Track</th><th>Days from start</th><th>Assignee</th><th>Action</th></tr></thead><tbody>${rows}</tbody></table></div>`);
}

function contentPage() {
  return heading('Forms & content', 'Manage welcome material, policies, forms, and survey instructions.', button('New content', 'edit-content')) + panel('Content library', `<ul class="simple-list">${state.content.map(item => `<li><div><strong>${esc(item.title)}</strong><small>${esc(item.type)}</small><p>${esc(item.body)}</p></div>${button('Edit', 'edit-content', 'secondary', item.id)}</li>`).join('')}</ul>`);
}

function approvalsPage() {
  return heading('Employer approvals', 'Review employer applications and decide who can use Onboard.') + panel('Employer applications', `<ul class="simple-list">${state.employers.map(item => `<li><div><strong>${esc(item.name)}</strong><small>${esc(item.domain)} · ${esc(item.email)}</small></div>${chip(item.status)}${item.status !== 'Approved' ? `<div class="actions">${button('Approve employer', 'approve-employer', 'primary', item.id)}${item.status !== 'Changes requested' ? button('Request changes', 'employer-changes', 'secondary', item.id) : ''}</div>` : ''}</li>`).join('')}</ul>`);
}

function settingsPage() {
  return heading('Platform settings & support', 'Manage employer sites, messaging, and support requests.') + `<div class="columns">${panel('Employer sites', `<ul class="simple-list">${state.employers.filter(item => item.status === 'Approved').map(item => `<li><strong>${esc(item.name)}</strong>${chip(item.active ? 'Active' : 'Paused')}${button(item.active ? 'Pause site' : 'Activate site', 'toggle-site', 'secondary', item.id)}</li>`).join('')}</ul><div class="actions">${button(state.communications ? 'Pause messaging' : 'Enable messaging', 'toggle-messages', 'secondary')}</div>`)}${panel('Support queue', state.support.length ? `<ul class="simple-list">${state.support.map(item => `<li><div><strong>${esc(item.subject)}</strong><p>${esc(item.detail)}</p><small>${esc(item.from)}</small></div>${chip(item.status)}${item.status === 'Open' ? button('Resolve', 'resolve-support', 'secondary', item.id) : ''}</li>`).join('')}</ul>` : empty('No support requests yet.'))}</div>`;
}

function supportPage() {
  return heading('Help & support', 'Contact platform support about access or technical issues.') + panel('New support request', form('support', input('Subject', 'subject', '', 'required maxlength="100"') + textarea('What happened?', 'detail', '', 'required maxlength="1000" rows="5"'), 'Send request'));
}

function accessPage(page) {
  const request = state.accessRequests.find(item => item.id === pendingRequestId);
  const ready = request?.status === 'Approved';
  const loginFields = prefill => input('Email address', 'email', prefill || '', 'type="email" required autocomplete="username" maxlength="254"') + input('Password', 'password', '', 'type="password" required autocomplete="current-password" maxlength="128"');
  const back = '<a href="#signin" class="auth-link">Back to login options</a>';
  const sampleEmployee = state.hires.find(person => person.id === 'avery');
  const screens = {
    signin: ['Welcome to Onboard', 'Choose how you want to access onboarding.', `<div class="login-choices"><section class="login-choice">${icon('people')}<h2>Employee</h2><p>Request access or continue your onboarding.</p>${link('Employee sign in', 'employee-login', 'primary')}<a href="#signup" class="auth-link">Request employee access</a></section><section class="login-choice">${icon('company')}<h2>Employer</h2><p>Review employee access requests and manage onboarding.</p>${link('Employer sign in', 'employer-login', 'primary')}</section></div>`],
    signup: ['Request employee access', 'Enter your full name and email as they appear on your offer letter.', `<p class="sample-hint"><strong>Demo offer:</strong> ${esc(sampleEmployee?.name || 'Avery Rao')} · ${esc(sampleEmployee?.email || 'avery@example.com')}</p>` + form('employee-signup', input('Full name as shown on your offer letter', 'name', '', 'required maxlength="100" autocomplete="name"') + input('Email address', 'email', '', 'required type="email" autocomplete="username" maxlength="254"') + input('Create password', 'password', '', 'required type="password" minlength="8" maxlength="128" autocomplete="new-password" aria-describedby="password-hint"') + '<small id="password-hint">Use at least 8 characters. Choose a sample password for this demo.</small>', 'Submit for approval') + '<div class="auth-links"><a href="#employee-login" class="auth-link">Already requested access? Sign in</a></div>'],
    pending: [ready ? 'Your access is approved' : request?.status === 'Declined' ? 'Your request was declined' : 'Waiting for employer approval', ready ? 'You can now sign in and add your onboarding details.' : request?.status === 'Declined' ? 'Check the name and email on your offer letter before submitting a new request.' : 'Your request was sent to your employer. You can sign in once they approve it.', `<div class="access-state">${chip(ready ? 'Approved' : request?.status === 'Declined' ? 'Declined' : 'Pending approval')}</div>${request ? `<dl class="details access-summary"><dt>Name</dt><dd>${esc(request.name)}</dd><dt>Email</dt><dd>${esc(request.email)}</dd></dl>` : ''}<div class="actions">${request?.status === 'Declined' ? link('Request employee access', 'signup', 'primary') : link(ready ? 'Employee sign in' : 'Back to sign in', 'employee-login', ready ? 'primary' : 'secondary')}</div>`],
    'employee-login': ['Employee sign in', 'Sign in with the account your employer approved.', (ready ? `<div class="access-state">${chip('Approved')}</div>` : '') + form('employee-login', loginFields(request?.email), 'Sign in') + `<div class="auth-links"><a class="auth-link" href="#signup">Request employee access</a>${back}</div>`],
    'employer-login': ['Employer sign in', 'Sign in to review employee access requests.', '<p class="sample-hint"><strong>Demo employer:</strong> hr@cedar.example<br><strong>Password:</strong> OnboardDemo!24</p>' + form('employer-login', loginFields(), 'Sign in') + `<div class="auth-links">${back}<a class="auth-link" href="#application">Register an employer</a></div>`],
    application: ['Employer application', 'Send your company details to the platform administrator.', form('application', input('Company name', 'name', '', 'required maxlength="100"') + input('Work domain', 'domain', '', 'required maxlength="100"') + input('Hiring contact email', 'email', '', 'required type="email"'), 'Request approval') + `<div class="auth-links">${back}</div>`]
  };
  const [title, description, body] = screens[page];
  return `<div class="auth-layout"><header class="auth-top"><a class="brand" href="#signin">${logo()}</a><span>Demo workspace</span></header><main class="auth-main ${page === 'signin' ? 'auth-wide' : ''}" id="main" tabindex="-1"><section class="panel auth-panel"><h1>${title}</h1><p class="muted">${description}</p>${accessError ? `<p class="auth-error" role="alert">${esc(accessError)}</p>` : ''}${body}</section></main></div>`;
}

const view = {
  home: homePage, offer: offerPage, forms: formsPage, ready: readyPage, company: () => trackPage('Company'),
  project: () => trackPage('Project'), messages: messagesPage, feedback: feedbackPage, employer: employerPage,
  permissions: permissionsPage, 'permission-request': permissionRequestPage, record: recordPage, tasks: tasksPage, review: reviewPage, templates: templatesPage, content: contentPage,
  approvals: approvalsPage, settings: settingsPage, help: supportPage
};

function render() {
  syncSession();
  const page = pageKey();
  if (location.hash !== `#${page}`) history.replaceState(null, '', `#${page}`);
  app.innerHTML = accessPages.includes(page) ? accessPage(page) : shell(page, view[page]());
  document.title = `${app.querySelector('main h1')?.textContent || 'Onboarding'} · Onboard`;
}

function openDialog(title, body) {
  dialog.innerHTML = `<div class="dialog-heading"><h2 id="dialog-title">${esc(title)}</h2>${button('Close', 'close-dialog', 'secondary')}</div>${body}`;
  dialog.showModal();
}

function finish(message, page) {
  save();
  if (dialog.open) dialog.close();
  if (page) go(page);
  else render();
  flash(message);
}

function updateTask(id, done = true) {
  const task = hire().tasks.find(item => item.id === id);
  if (task) task.done = done;
}

function changeRole(role) {
  if (session?.kind !== 'employer' || session.role === 'admin' || !employerRoles.some(([key]) => key === role)) return;
  state.role = role;
  session.role = role;
  sessionStorage.setItem(sessionKey, JSON.stringify(session));
  recordTab = 'Tasks';
  go('employer');
  flash(`Viewing as ${roles[role]}.`);
}

function rememberRequest(request) {
  pendingRequestId = request.id;
  sessionStorage.setItem('onboard-pending-v1', request.id);
}

function setSession(value) {
  session = value;
  if (value) sessionStorage.setItem(sessionKey, JSON.stringify(value));
  syncSession();
}

function inviteFields() {
  return input('Full name', 'name', '', 'required maxlength="80"') + input('Email', 'email', '', 'type="email" required') + input('Start date', 'start', hire().start, 'type="date" required');
}

function createHire(details) {
  const email = OnboardAuth.email(details.email);
  const name = OnboardAuth.name(details.name);
  if (!name) throw new Error('Enter a full name.');
  if (state.hires.some(person => OnboardAuth.email(person.email) === email)) throw new Error('A joiner record already exists for this email.');
  const person = newHire({ ...details, name, email, id: crypto.randomUUID() });
  const tasks = state.template.state === 'Draft' ? state.template.publishedTasks : state.template.tasks;
  person.tasks = tasks.map(task => ({ ...task, done: false }));
  state.hires.push(person);
  state.activeHire = person.id;
}

function download(url, filename) {
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = filename;
  anchor.click();
}

async function addDocument(file, kind) {
  if (!file?.size) return;
  if (file.size > 750_000) throw new Error('Choose a sample file smaller than 750 KB.');
  const bytes = new Uint8Array(await file.arrayBuffer());
  let binary = '';
  for (const byte of bytes) binary += String.fromCharCode(byte);
  hire().uploads.push({ id: crypto.randomUUID(), name: file.name, data: btoa(binary), kind, status: 'Pending' });
}

const actions = {
  menu: () => document.querySelector('#sidebar').classList.toggle('open'),
  'close-dialog': () => dialog.close(),
  'sign-out': () => {
    setSession(null);
    pendingRequestId = null;
    reviewedRequestId = null;
    sessionStorage.removeItem('onboard-pending-v1');
    sessionStorage.removeItem('onboard-review-v1');
    go('signin');
  },
  'permission-tab': id => { permissionsView = id; render(); },
  'open-permission': id => {
    if (!isHR()) return;
    reviewedRequestId = id;
    sessionStorage.setItem('onboard-review-v1', id);
    go('permission-request');
  },
  'approve-access': id => {
    if (!isHR()) return;
    const request = state.accessRequests.find(item => item.id === id && item.status === 'Pending');
    if (!request) return;
    const offer = OnboardAuth.offerFor(state.hires, request);
    if (!OnboardAuth.offerMatches(offer, request)) return;
    Object.assign(request, { status: 'Approved', hireId: offer.id });
    permissionsView = 'Approved';
    finish('Employee access approved.', 'permissions');
  },
  'decline-access': id => {
    if (!isHR()) return;
    const request = state.accessRequests.find(item => item.id === id && item.status === 'Pending');
    if (!request) return;
    request.status = 'Declined';
    delete request.credential;
    permissionsView = 'Declined';
    finish('Employee access declined.', 'permissions');
  },
  'toggle-task': id => {
    const task = hire().tasks.find(item => item.id === id);
    if (!task || (task.owner !== state.role && !(isHR() && task.owner !== 'joiner'))) return;
    updateTask(id, !task.done);
    finish(task.done ? 'Task marked complete.' : 'Task reopened.');
  },
  'download-offer': () => {
    const person = hire();
    const url = URL.createObjectURL(new Blob([`Sample employment offer\n\nEmployer: ${person.employer}\nName: ${person.name}\nStart date: ${dateFor(person.start)}\n`], { type: 'text/plain' }));
    download(url, 'sample-employment-offer.txt');
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  },
  'form-section': id => { formSection = id; render(); },
  'survey-track': id => { surveyTrack = id; render(); },
  'open-feedback': id => { surveyTrack = id; go('feedback'); },
  'record-tab': id => { recordTab = id; render(); },
  'new-request': () => openDialog('New request', form('request', input('Subject', 'title', '', 'required maxlength="100"') + textarea('What do you need?', 'detail', '', 'required maxlength="1000" rows="4"'), 'Send request')),
  'resolve-request': id => {
    hire().requests.find(item => item.id === id).status = 'Resolved';
    finish('Request resolved.');
  },
  invite: () => openDialog('Invite a new joiner', form('invite', inviteFields(), 'Create joiner record')),
  'open-record': id => {
    state.activeHire = id;
    recordTab = 'Tasks';
    save();
    go('record');
  },
  'issue-offer': () => { hire().offer = 'Issued'; finish('Sample offer posted to the joiner workspace.'); },
  'joining-details': () => {
    const person = hire();
    const companyFields = isHR() ? input('Company buddy', 'companyBuddy', person.companyBuddy, 'maxlength="80"') + input('Joining venue', 'venue', person.venue, 'maxlength="120"') : '';
    const projectFields = input('Project buddy', 'projectBuddy', person.projectBuddy, 'maxlength="80"') + input('Time-entry code', 'workCode', person.workCode, 'maxlength="40"') + input('Budgeted hours', 'hours', person.hours, 'maxlength="40"');
    openDialog('Edit joining details', form('joining', companyFields + projectFields, 'Save details'));
  },
  approval: () => {
    const person = hire();
    const approving = person.status === 'Pending';
    openDialog(approving ? 'Approve onboarding' : 'Return to pending', `<p>This updates the overall onboarding status for ${esc(person.name)}.</p>${button(approving ? 'Confirm approval' : 'Confirm status change', 'confirm-approval')}`);
  },
  'confirm-approval': () => {
    hire().status = hire().status === 'Pending' ? 'Approved' : 'Pending';
    finish('Onboarding status updated.');
  },
  'download-document': id => {
    const file = hire().uploads.find(item => item.id === id);
    if (file?.data) download(`data:application/octet-stream;base64,${file.data}`, file.name);
  },
  'review-file': id => { hire().uploads.find(file => file.id === id).status = 'Reviewed'; finish('Document marked reviewed.'); },
  correction: id => openDialog('Request a correction', form('correction', `<input name="id" type="hidden" value="${esc(id)}">` + textarea('What should the joiner correct?', 'text', '', 'required maxlength="1000" rows="4"'), 'Send correction request')),
  verification: () => {
    hire().verification = hire().verification === 'Not requested' ? 'Requested' : 'Reviewed';
    finish('Local verification status updated.');
  },
  'edit-template-task': id => {
    const task = state.template.tasks.find(item => item.id === id);
    const fields = `<input name="id" type="hidden" value="${esc(id)}">` + input('Step name', 'title', task?.title, 'required maxlength="100"') + select('Track', 'track', ['Before joining', 'Company', 'Project'].map(track => [track, track]), task?.track) + input('Days from start', 'offset', task?.offset ?? 0, 'required type="number" min="-365" max="365" step="1"') + select('Assignee', 'owner', Object.entries(roles).filter(([role]) => role !== 'admin'), task?.owner);
    openDialog(task ? 'Edit step' : 'Add step', form('template-task', fields, 'Save step'));
  },
  'publish-template': () => { state.template.state = 'Published'; delete state.template.publishedTasks; finish('Template published for future joiners.'); },
  'edit-content': id => {
    const item = state.content.find(entry => entry.id === id);
    const fields = `<input name="id" type="hidden" value="${esc(id)}">` + input('Title', 'title', item?.title, 'required maxlength="100"') + select('Category', 'type', ['Welcome', 'Policy', 'Form', 'Survey'].map(type => [type, type]), item?.type) + textarea('Content', 'body', item?.body, 'required maxlength="1500" rows="5"');
    openDialog(item ? 'Edit content' : 'New content', form('content', fields, 'Save content'));
  },
  'approve-employer': id => {
    const item = state.employers.find(entry => entry.id === id);
    item.status = 'Approved';
    item.active = true;
    finish('Employer approved and site activated.');
  },
  'employer-changes': id => {
    state.employers.find(entry => entry.id === id).status = 'Changes requested';
    finish('Application marked for changes.');
  },
  'toggle-site': id => {
    const item = state.employers.find(entry => entry.id === id);
    item.active = !item.active;
    finish(item.active ? 'Employer site activated.' : 'Employer site paused.');
  },
  'toggle-messages': () => { state.communications = !state.communications; finish('Messaging setting saved.'); },
  'resolve-support': id => { state.support.find(item => item.id === id).status = 'Resolved'; finish('Support request resolved.'); }
};

const submitForms = {
  'return-offer': async ({ file }) => {
    if (!file?.size) throw new Error('Choose a signed sample file.');
    await addDocument(file, 'Signed offer');
    hire().offer = 'Returned';
    updateTask('offer');
    finish('Signed offer returned to your employer.');
  },
  'joiner-forms': async ({ file, ...fields }, intent) => {
    await addDocument(file, 'Onboarding document');
    Object.assign(hire().forms, fields);
    if (intent === 'submit') updateTask('forms');
    if (intent === 'next') {
      const sections = Object.keys(formFields);
      formSection = sections[sections.indexOf(formSection) + 1];
    }
    finish(intent === 'submit' ? 'Details submitted for review.' : intent === 'next' ? 'Details saved.' : 'Draft saved.');
  },
  message: ({ text }) => {
    if (!text.trim()) throw new Error('Enter a message first.');
    hire().messages.push({ author: state.role === 'joiner' ? hire().name : roles[state.role], text: text.trim() });
    finish('Message sent.');
  },
  request: fields => {
    hire().requests.push({ ...fields, id: crypto.randomUUID(), status: 'Open' });
    finish('Request sent.', 'messages');
  },
  feedback: fields => {
    hire().feedback[surveyTrack] = fields;
    updateTask(`${surveyTrack.toLowerCase()}-feedback`);
    finish(`${surveyTrack} feedback saved.`);
  },
  invite: fields => { createHire({ ...fields, employer: hire().employer }); finish('Joiner record created.', 'record'); },
  joining: fields => {
    Object.assign(hire(), fields);
    if ('companyBuddy' in fields) updateTask('company-buddy', Boolean(fields.companyBuddy.trim()));
    if ('venue' in fields) updateTask('joining-details', Boolean(fields.venue.trim()));
    updateTask('project-buddy', Boolean(fields.projectBuddy.trim()));
    updateTask('work-code', Boolean(fields.workCode.trim() && fields.hours.trim()));
    finish('Joining details saved.');
  },
  correction: ({ id, text }) => {
    const file = hire().uploads.find(item => item.id === id);
    file.status = 'Correction requested';
    if (file.kind === 'Signed offer') { hire().offer = 'Issued'; updateTask('offer', false); }
    else updateTask('forms', false);
    hire().messages.push({ author: 'HR Onboarding', text: `${file.name}: ${text.trim()}` });
    finish('Correction request sent.');
  },
  'template-task': ({ id, offset, ...fields }) => {
    const template = state.template;
    if (template.state === 'Published') template.publishedTasks = template.tasks.map(task => ({ ...task }));
    const existing = template.tasks.find(task => task.id === id);
    const values = { ...fields, offset: Number(offset) };
    if (existing) Object.assign(existing, values);
    else template.tasks.push({ ...values, id: crypto.randomUUID() });
    template.state = 'Draft';
    finish('Template draft updated.');
  },
  content: ({ id, ...fields }) => {
    const existing = state.content.find(item => item.id === id);
    if (existing) Object.assign(existing, fields);
    else state.content.push({ ...fields, id: crypto.randomUUID() });
    finish('Content saved.');
  },
  support: fields => {
    state.support.push({ ...fields, from: state.role === 'joiner' ? hire().name : roles[state.role], id: crypto.randomUUID(), status: 'Open' });
    finish('Support request sent.');
  },
  'employee-signup': async ({ name, email, password }) => {
    const submitted = { name: OnboardAuth.name(name), email: OnboardAuth.email(email) };
    if (!submitted.name || password.length < 8 || password.length > 128) throw new Error('Enter your full name and a password with at least 8 characters.');
    const credential = await OnboardAuth.credential(password);
    state = readState();
    syncSession();
    const previous = state.accessRequests.find(request => request.email === submitted.email);
    if (previous && previous.status !== 'Declined') throw new Error('An access request already exists for this email. Use employee sign-in to check its status.');
    const request = { ...submitted, credential, id: previous?.id || crypto.randomUUID(), status: 'Pending' };
    if (previous) Object.assign(previous, request);
    else state.accessRequests.push(request);
    rememberRequest(request);
    finish('Request submitted for employer approval.', 'pending');
  },
  'employee-login': async ({ email, password }) => {
    const address = OnboardAuth.email(email);
    const request = state.accessRequests.find(item => item.email === address);
    if (!request?.credential || !(await OnboardAuth.matches(password, request.credential))) throw new Error('Email or password is incorrect.');
    state = readState();
    syncSession();
    const current = state.accessRequests.find(item => item.id === request.id);
    if (!current || current.credential?.hash.join() !== request.credential.hash.join()) throw new Error('Please try signing in again.');
    rememberRequest(current);
    if (current.status !== 'Approved') { go('pending'); return; }
    setSession({ kind: 'employee', requestId: current.id, hireId: current.hireId });
    formSection = 'Personal details';
    surveyTrack = 'Company';
    go(hire()?.tasks.find(task => task.id === 'forms')?.done ? 'home' : 'forms');
  },
  'employer-login': ({ email, password }) => {
    const account = OnboardAuth.demoAccounts[OnboardAuth.email(email)];
    if (account?.password !== password) throw new Error('Email or password is incorrect.');
    setSession({ kind: 'employer', role: account.role, activeHire: state.hires[0]?.id });
    permissionsView = 'Pending';
    recordTab = 'Tasks';
    go(account.role === 'admin' ? 'approvals' : 'employer');
  },
  application: fields => {
    if (state.employers.some(item => item.domain.toLowerCase() === fields.domain.toLowerCase())) throw new Error('This work domain already has an application.');
    state.employers.push({ ...fields, id: crypto.randomUUID(), active: false, status: 'Pending' });
    finish('Employer application submitted.');
  }
};

document.addEventListener('click', event => {
  if (event.target.closest('.skip-link')) {
    event.preventDefault();
    document.querySelector('main')?.focus();
    return;
  }
  const button = event.target.closest('button[data-action]');
  if (!button) return;
  const snapshot = JSON.stringify(state);
  try { actions[button.dataset.action]?.(button.dataset.id); }
  catch { state = JSON.parse(snapshot); flash('The change could not be saved in this browser.'); }
});

document.addEventListener('submit', async event => {
  const handler = submitForms[event.target.dataset.form];
  if (!handler) return;
  event.preventDefault();
  const snapshot = JSON.stringify(state);
  const buttons = [...event.target.querySelectorAll('button[type="submit"]')];
  buttons.forEach(button => { button.disabled = true; });
  const fields = Object.fromEntries(new FormData(event.target));
  try { await handler(fields, event.submitter?.value); }
  catch (error) {
    state = JSON.parse(snapshot);
    const message = error.name === 'QuotaExceededError' ? 'Browser storage is full. Use smaller sample files.' : error.message;
    if (accessPages.includes(pageKey())) {
      accessError = message;
      const existing = app.querySelector('.auth-error');
      if (existing) existing.textContent = message;
      else app.querySelector('.auth-panel > p').insertAdjacentHTML('afterend', `<p class="auth-error" role="alert">${esc(message)}</p>`);
    } else flash(message);
  }
  finally { buttons.forEach(button => { button.disabled = false; }); }
});

document.addEventListener('change', event => {
  if (event.target.id === 'role-select') changeRole(event.target.value);
  if (event.target.id === 'hire-select') { state.activeHire = event.target.value; save(); render(); }
});

window.addEventListener('storage', event => {
  if (event.key !== storageKey) return;
  const previousSession = session;
  state = readState();
  syncSession();
  if (previousSession !== session || ['pending', 'permissions', 'permission-request'].includes(pageKey())) render();
});

window.addEventListener('hashchange', () => {
  accessError = '';
  render();
  document.querySelector('main')?.focus({ preventScroll: true });
  window.scrollTo(0, 0);
});
render();
