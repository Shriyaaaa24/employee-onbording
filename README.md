# Onboard

Onboard is a white-and-orange employee onboarding demo with separate employee and employer sign-in. The employer grants employee access through Permissions before the employee can enter the workspace.

## Run locally

From this folder, run `python -m http.server 8000 --bind 127.0.0.1` and open [Onboard](http://127.0.0.1:8000). The project uses plain HTML, CSS and JavaScript with no installation or build step.

## Try a handoff

1. On the welcome page, select **Request employee access** and use **Avery Rao** and **avery@example.com**. Create a sample password with at least eight characters. Wait for the **Pending approval** confirmation.
2. In the same browser, go back to the login options and sign in as the employer with **hr@cedar.example** and **OnboardDemo!24**.
3. Open **Permissions**, review Avery’s request against the sample offer, and click **Approve access**. Use **Sign out** to return to the welcome page.
4. Sign in as Avery using the email and password you entered in step 1. Add your details, save a draft, or submit the completed sections. You can also open the onboarding checklist or offer letter from the workspace.

The employer demo account can preview team roles such as IT or Project manager. Sign in through the employer form with **admin@onboard.example** and **OnboardAdmin!24** to review employer applications or support requests as the platform administrator.

This is a browser-local demo. Requests, hashed employee passwords, details, and sample files stay in that browser profile. Sign-in and approval are simulated in the browser. Use fictional data, files, and passwords. The demo matches a request to an issued offer by email and compares the name after ignoring letter case and extra whitespace. Access approval and overall onboarding approval are separate decisions. The checklist includes final feedback in week 12.
