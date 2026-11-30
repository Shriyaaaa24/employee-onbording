# Onboard

Onboard is a white-and-orange employee onboarding demo with separate employee and employer sign-in. The employer grants employee access through Permissions before the employee can enter the workspace.

## Run locally

Use Python 3.12 or later. From this folder, run `py app.py` on Windows or `python3 app.py` on other systems. Open [Onboard](http://127.0.0.1:8765/). Onboard uses Python's standard library, with server-rendered HTML and CSS. There are no third-party packages to install.

## Try a handoff

1. On the welcome page, select **Request employee access** and use **Avery Rao** and **avery@example.com**. Create a sample password with at least eight characters. Wait for the **Pending approval** confirmation.
2. Go back to the login options and sign in as the employer with **hr@cedar.example** and **OnboardDemo!24**. You can use a different browser profile for the employer if you want to keep both sessions open.
3. Open **Permissions**, review Avery’s request against the sample offer, and click **Approve access**. Use **Sign out** to return to the welcome page.
4. Sign in as Avery using the email and password you entered in step 1. Add your details, save a draft, or submit the completed sections. You can also open the onboarding checklist or offer letter from the workspace.

The employer demo account can preview team roles such as IT or Project manager. Sign in through the employer form with **admin@onboard.example** and **OnboardAdmin!24** to review employer applications or support requests as the platform administrator.

## Employer dashboard and corrections

- **Permissions** shows **Approve access** beside a matching pending request. If there is no issued offer, choose **Verify offer** and enter the offer details. If the signup details differ, use **Request correction**. The employee signs in with their original credentials to update the same request and resubmit it.
- **Notifications** links to pending access requests, resubmitted documents, and overdue tasks. The dashboard counts candidates with active onboarding. A candidate’s own ring measures completed employee tasks. The record also has **First day** and **Activity** tabs.
- In **Document review**, HR can request a correction with a note. The employee opens **Needs resubmission** on their dashboard, offer page, or details page and uploads a replacement. HR can then review it from Notifications.

## Edit in VS Code

Open this repository folder in VS Code. With the Python extension and a Python 3.12+ interpreter installed, use **Run Onboard (Python)** in Run and Debug. You can also use `py app.py` in the VS Code terminal.

- `app.py` handles access, page routes, and form submissions.
- `onboard_model.py` contains sample data, persistence, and progress calculations.
- `onboard_views.py` renders pages and `styles.css` controls their appearance.

Restart the Python server after editing Python files. When sharing changes, use VS Code Source Control to pull the latest `main`, commit your edits, and push.

This local demo stores requests, hashed employee passwords, details, and sample files in `.onboard/demo.sqlite3`. That directory is excluded from Git. Use fictional data, files, and passwords. Run `py app.py --port 8766 --database .onboard/another-demo.sqlite3` for a separate sample database. Data from the earlier browser-only demo is separate. The Python demo starts with fresh sample records.

The demo matches a request to an issued offer by email and compares names after ignoring letter case and extra whitespace. Access approval and overall onboarding approval are separate decisions. The checklist includes final feedback in week 12.
