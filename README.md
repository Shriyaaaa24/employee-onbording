# Onboard

Onboard is a white-and-orange employee onboarding prototype. The new joiner, employer team and platform administrator share a sample workspace. The role selector lets you try each handoff from the same browser.

## Run locally

From this folder, run `python -m http.server 8000 --bind 127.0.0.1` and open [Onboard](http://127.0.0.1:8000). The project uses plain HTML, CSS and JavaScript with no installation or build step.

## Try a handoff

1. Use the default new joiner to return a signed sample offer and submit sample forms.
2. Switch to **HR Onboarding** to review the files, update joining details or request a correction. Switch to **IT**, **Office Admin** or **Project manager** to update assigned tasks.
3. Switch back to **New joiner** to see the updated checklist, send a request, and submit feedback on both tracks.
4. Use **Account access** to try employer registration, then switch to **Platform admin** to approve it and manage support requests.

This is a browser-local demo. Changes and sample files are saved in that browser only. Role switching simulates each workspace with no authentication or server-side access controls. Invitations, verification requests, and messages stay within the demo. Use fictional data and files. The detailed checklist is the basis for the prototype timeline, including formal feedback in week 12. Overall approval is a manual HR action in this prototype.
