# Onboard

Onboard is a white-and-orange employee onboarding demo with separate employee and employer sign-in. New registrations are checked automatically against an imported Excel roster.

## Run locally

Use Python 3.12 or later. From this folder, run `py app.py` on Windows or `python3 app.py` on other systems. Open [Onboard](http://127.0.0.1:8765/). Onboard uses Python's standard library, with server-rendered HTML and CSS. There are no third-party packages to install.

## Try a handoff

1. Sign in as the employer with **hr@cedar.example** and **OnboardDemo!24**. Import an Excel roster from **Joining batches → Import Excel**, or use the downloadable sample CSV.
2. Sign out or use a different browser profile. On the welcome page, select **Register as an employee** and enter a name and email from the roster. Create a sample password with at least eight characters.
3. A match opens the employee dashboard. You can add your details, review the offer, and start assigned tasks. A mismatch is rejected immediately. Check the roster details and retry if needed.

The employer demo account can preview team roles such as IT or Project manager. Sign in through the employer form with **admin@onboard.example** and **OnboardAdmin!24** to review employer applications or support requests as the platform administrator.

## Employer dashboard and corrections

- **Access results** shows granted and rejected registrations for HR to view. A matching name and email grant access automatically. The candidate’s start date comes from the roster.
- **Notifications** links to resubmitted documents and overdue tasks. The dashboard counts candidates with active onboarding. A candidate’s own ring measures completed employee tasks. The record also has **First day** and **Activity** tabs.
- In **Messages & requests**, employers can send a message to **Everyone** in the candidate directory or select one employee. The **Everyone** view also groups requests across employees. Each employee can only see their own inbox and requests.
- **Inbox** on both dashboards counts new incoming messages. The employer inbox puts conversations with unread replies first. Opening a conversation clears its unread count for the recipient. Existing conversations remain available.
- Open **Ask AI** on either dashboard to chat in place, or use **AI assistant** in the sidebar to view the full conversation. Employees can ask about their own checklist, first day, documents, and unread messages. Employers can ask about roster imports, readiness, overdue tasks, and unread replies. The built-in guide runs locally without credentials.

## Optional AI model

Set `AI_GATEWAY_API_KEY` and `ONBOARD_AI_MODEL` in the terminal environment before running Onboard to enable generated answers for general help questions. Use a model ID from the [Gateway catalog](https://ai-gateway.vercel.sh/v1/models). The app uses the [Gateway’s Python-compatible Chat Completions endpoint](https://vercel.com/docs/ai-gateway/sdks-and-apis/python).

The model receives the current question and the relevant workspace help text. Personal record lookups run locally, and Onboard does not automatically send employee records or chat history to the model. The app uses the local guide if the model is unconfigured or unavailable.
- Employees upload each required file in **Forms & documents**. The pre-joining checklist covers personal information and address, previous employment, education, bank details, the employment application, the criminal history declaration, references, and work permit or visa documentation. Mark the permit or visa not applicable when appropriate. Use **Submit documents** once the checklist is ready. The signed offer and first-week income tax declaration have separate upload flows.
- In **Document review**, HR can request a correction with a note. The employee opens **Needs resubmission** on their dashboard, offer page, or forms page and uploads a replacement. HR can then review it from Notifications.

## Run a joining batch of 100

1. Sign in as HR and open **Joining batches → Import Excel**. Choose an `.xlsx` file or UTF-8 CSV. The first visible Excel sheet needs **Full name**, **Email**, **Start date**, **Team**, and **Location** headers. Use an Excel date or `YYYY-MM-DD`. Select **Download roster CSV template** on this page for a blank file, or **Download 100 sample joiners** to try a populated file.
2. Review the valid rows and download the error report for duplicates or missing details. Confirm to create the valid joiner records. Re-uploads skip email addresses that were already imported. Importing records issued offers without sending email.
3. Employees register using the full name and email from the imported roster. Access is granted or rejected immediately. HR can filter **Access results** by batch.
4. Open the **Candidate directory** to filter by batch, team, location, start window, readiness, onboarding status, or replacement. Use **Team task queue** for work across joiners, with filters for role, due date, and task. HR can add location-specific tasks from the batch overview.

The import accepts up to 2,000 rows per file and files up to 1.5 MB. Batch and task data use the same local SQLite demo database as individual onboarding.

## Edit in VS Code

Open this repository folder in VS Code. With the Python extension and a Python 3.12+ interpreter installed, use **Run Onboard (Python)** in Run and Debug. You can also use `py app.py` in the VS Code terminal.

- `app.py` handles access, page routes, and form submissions.
- `onboard_model.py` contains sample data, persistence, and progress calculations.
- `onboard_views.py` renders pages and `styles.css` controls their appearance.
- `onboard_batch.py` validates intake files and filters records, and `batch_views.py` renders the employer’s batch pages.

Restart the Python server after editing Python files. When sharing changes, use VS Code Source Control to pull the latest `main`, commit your edits, and push.

This local demo stores requests, hashed employee passwords, details, and sample files in `.onboard/demo.sqlite3`. That directory is excluded from Git. Use fictional data, files, and passwords. Run `py app.py --port 8766 --database .onboard/another-demo.sqlite3` for a separate sample database. Data from the earlier browser-only demo is separate. The Python demo starts with fresh sample records.

Names are compared without letter case and extra whitespace. Existing employee accounts keep their access. On startup, older pending requests are checked against the roster. Automatic registration access and overall onboarding completion are separate. The checklist includes final feedback in week 12.
