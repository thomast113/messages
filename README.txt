DILLY'S MESSAGES — local prototype
Open index.html in a browser for the offline demonstration. It does not send emails.
For live iCloud mail, on a trusted computer with Python installed:
1. Open a terminal in this folder and run: python -m pip install -r requirements.txt
2. Generate an Apple app-specific password at account.apple.com (two-factor authentication required). Do not share it in chat.
3. Set the environment variable ICLOUD_APP_PASSWORD to that password (macOS/Linux: read -s ICLOUD_APP_PASSWORD; export ICLOUD_APP_PASSWORD; Windows PowerShell: $env:ICLOUD_APP_PASSWORD = Read-Host 'App password').
4. Run python app.py and open http://127.0.0.1:8765 on that computer.
Only dillyskitchensketty@icloud.com is configured. The server listens on localhost only. Do not expose it publicly without a proper authenticated HTTPS deployment and security review. No live connection was tested. The current prototype loads the newest 150 messages per inbox/sent/archive folder, groups by email address, and replies to the latest incoming message in each conversation. Subjects remain visible. It does not yet support attachments, background push notifications, archive actions, or choosing an older thread to reply to. Demo changes are temporary. The people filter uses mailing-list headers, so some promotions may still appear. Verify actual sent-folder behavior with a test email before business use.
