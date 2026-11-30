const OnboardData = (() => {
  const roles = {
    joiner: 'New joiner', recruiter: 'Recruiter', hr: 'HR Onboarding', it: 'IT',
    office: 'Office Admin', buddy: 'Company buddy', manager: 'Project manager',
    projectBuddy: 'Project buddy', leader: 'Practice leader', admin: 'Platform admin'
  };

  const taskDefinitions = [
    ['offer', 'Return signed offer', 'joiner', 'Before joining', -28, 'offer'],
    ['company-buddy', 'Assign a company buddy', 'hr', 'Before joining', -28],
    ['joining-details', 'Share joining details', 'hr', 'Before joining', -28],
    ['welcome-call', 'Make the welcome call', 'buddy', 'Before joining', -28],
    ['housing', 'Offer relocation help if needed', 'buddy', 'Before joining', -28],
    ['forms', 'Submit onboarding forms', 'joiner', 'Before joining', -28, 'forms'],
    ['welcome-content', 'Share the company overview', 'hr', 'Before joining', -14],
    ['laptop', 'Prepare laptop and email', 'it', 'Before joining', -7],
    ['access', 'Set up Wi-Fi and company access', 'it', 'Before joining', -7],
    ['badge', 'Prepare workspace and badge', 'office', 'Before joining', -7],
    ['pretraining', 'Complete pre-onboarding training', 'joiner', 'Before joining', -7],
    ['project-pretraining', 'Arrange project pre-training', 'manager', 'Before joining', -7],
    ['project-buddy', 'Assign a project buddy', 'manager', 'Before joining', -7],
    ['orientation', 'Run company orientation', 'hr', 'Company', 2],
    ['policies', 'Review policies and required training', 'joiner', 'Company', 4],
    ['intranet', 'Provide intranet and email list access', 'it', 'Company', 4],
    ['tour', 'Make introductions and arrange a tour', 'buddy', 'Company', 4],
    ['timesheets', 'Share timesheets and helpdesk links', 'hr', 'Company', 8],
    ['benefits', 'Complete benefits, tax and provident fund tasks', 'joiner', 'Company', 10],
    ['goals', 'Discuss goals and aspirations', 'leader', 'Company', 10],
    ['project-orientation', 'Run project orientation', 'manager', 'Project', 2],
    ['work-code', 'Assign work code and budgeted hours', 'manager', 'Project', 3],
    ['project-access', 'Share project documents and tool access', 'projectBuddy', 'Project', 3],
    ['project-training', 'Complete project training and review policies', 'joiner', 'Project', 5],
    ['project-intros', 'Make introductions and share calendars', 'projectBuddy', 'Project', 5],
    ['company-networking', 'Arrange company networking event', 'hr', 'Company', 42],
    ['project-networking', 'Arrange project networking event', 'projectBuddy', 'Project', 42],
    ['company-checkin', 'Hold informal company feedback check-in', 'leader', 'Company', 77],
    ['project-checkin', 'Hold informal project feedback check-in', 'manager', 'Project', 77],
    ['company-feedback', 'Submit company onboarding feedback', 'joiner', 'Company', 84, 'feedback'],
    ['project-feedback', 'Submit project onboarding feedback', 'joiner', 'Project', 84, 'feedback']
  ];

  function newHire({ id, name, email, start, employer = 'Cedar Works', example = false }) {
    const completed = ['company-buddy', 'joining-details', 'welcome-call', 'welcome-content'];
    return {
      id, name, email, start, employer, status: 'Pending', offer: example ? 'Issued' : 'Not issued',
      companyBuddy: example ? 'Alex Chen' : '', projectBuddy: example ? 'Jamie Park' : '',
      venue: example ? 'Cedar Works · Main office' : '', workCode: example ? 'PRJ-1042' : '',
      hours: example ? '40 hours per week' : '', forms: {}, uploads: [], verification: 'Not requested',
      feedback: {}, tasks: taskDefinitions.map(([id, title, owner, track, offset, page]) => ({
        id, title, owner, track, offset, page, done: example && completed.includes(id)
      })),
      messages: example ? [{ author: 'Alex Chen', text: 'Welcome, Avery! Send me a message if you have questions before your first day.' }] : [], requests: []
    };
  }

  function initial() {
    const start = new Date();
    start.setDate(start.getDate() + 20);
    const nextStart = new Date(start);
    nextStart.setDate(nextStart.getDate() + 7);
    return {
      role: 'joiner', activeHire: 'avery',
      hires: [
        newHire({ id: 'avery', name: 'Avery Rao', email: 'avery@example.com', start: localDate(start), example: true }),
        newHire({ id: 'liam', name: 'Liam Park', email: 'liam@example.com', start: localDate(nextStart) })
      ],
      employers: [
        { id: 'cedar', name: 'Cedar Works', domain: 'cedar.example', email: 'people@cedar.example', status: 'Approved', active: true },
        { id: 'pine', name: 'Pineholm Studio', domain: 'pineholm.example', email: 'hello@pineholm.example', status: 'Pending', active: false }
      ],
      template: { name: 'Standard onboarding', state: 'Published', tasks: taskDefinitions.map(([id, title, owner, track, offset, page]) => ({ id, title, owner, track, offset, page })) },
      content: [
        { id: 'welcome', title: 'Welcome to Cedar Works', type: 'Welcome', body: 'We’re glad you’re here. On your first day, meet your buddy and bring any questions to orientation.' },
        { id: 'policies', title: 'Employee handbook', type: 'Policy', body: 'Your HR Onboarding team will walk you through the company policies during orientation.' },
        { id: 'survey', title: 'Onboarding feedback', type: 'Survey', body: 'Share what went well and what could be better after your company and project onboarding.' }
      ], support: [], communications: true
    };
  }

  function localDate(date) {
    return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`;
  }

  function dateFor(start, offset = 0) {
    const date = new Date(`${start}T12:00:00`);
    date.setDate(date.getDate() + offset);
    return new Intl.DateTimeFormat('en', { month: 'short', day: 'numeric', year: 'numeric' }).format(date);
  }

  return { roles, newHire, initial, dateFor };
})();
