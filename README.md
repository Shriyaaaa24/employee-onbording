# Onboard

Onboard is a white-and-orange employee onboarding demo with separate employee and employer sign-in. The employer grants employee access through Permissions before the employee can enter the workspace.

## Run locally

Use Python 3.12 or later. From this folder, run `py app.py` on Windows or `python3 app.py` on other systems. Open [Onboard](http://127.0.0.1:8765/). Onboard uses Python's standard library, with server-rendered HTML and CSS. There are no third-party packages to install.

## Try a handoff

1. On the welcome page, select **Request employee access**. Enter **Avery Rao**, **avery@example.com**, and the sample start date shown on the page. Create a sample password with at least eight characters. Wait for the **Pending approval** confirmation.
2. Go back to the login options and sign in as the employer with **hr@cedar.example** and **OnboardDemo!24**. You can use a different browser profile for the employer if you want to keep both sessions open.
3. Open **Permissions**, review Avery’s request against the sample offer, and click **Approve access**. Use **Sign out** to return to the welcome page.
4. Sign in as Avery using the email and password you entered in step 1. Add your details, save a draft, or submit the completed sections. You can also open the onboarding checklist or offer letter from the workspace.

The employer demo account can preview team roles such as IT or Project manager. Sign in through the employer form with **admin@onboard.example** and **OnboardAdmin!24** to review employer applications or support requests as the platform administrator.

## Employer dashboard and corrections

- **Permissions** shows **Approve access** beside a matching pending request. Individual onboarding starts with the employee’s access request. The employee enters their offer details and attaches a sample offer letter if there is no issued record. HR can download and confirm that submission or request a correction. The employee updates the same request before resubmitting it.
- **Notifications** links to pending access requests, resubmitted documents, and overdue tasks. The dashboard counts candidates with active onboarding. A candidate’s own ring measures completed employee tasks. The record also has **First day** and **Activity** tabs.
- In **Document review**, HR can request a correction with a note. The employee opens **Needs resubmission** on their dashboard, offer page, or details page and uploads a replacement. HR can then review it from Notifications.

## Run a joining batch of 100

1. Sign in as HR and open **Joining batches → Import Excel**. Choose an `.xlsx` file or UTF-8 CSV. The first visible Excel sheet needs **Full name**, **Email**, **Start date**, **Team**, and **Location** headers. Use an Excel date or `YYYY-MM-DD`. The upload screen includes a blank CSV template and a file with 100 fictional joiners to try.
2. Review the valid rows and download the error report for duplicates or missing details. Confirm to create the valid joiner records. Re-uploads skip email addresses that were already imported. Importing records issued offers without sending email.
3. In **Permissions**, optionally filter by batch, then select matching pending requests or review them all. Confirm the bulk decision. Onboard rechecks each selected request and leaves mismatches and missing offers in their individual review queues.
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

The demo locates an issued offer by email and checks the name and start date the employee submitted. Names are compared without letter case and extra whitespace. Access approval and overall onboarding approval are separate decisions. The checklist includes final feedback in week 12.
