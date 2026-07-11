# cPanel / CloudLinux Deployment Recovery

These notes record the working setup used to recover the Namecheap/cPanel
deployment after the app showed `Index of /` or LiteSpeed 404 pages.

## Main Question Bank

A fresh application was created with a new app root:

```bash
cloudlinux-selector create --json \
  --interpreter python \
  --domain qb.papercuts.school \
  --app-root qbapp-live \
  --app-uri / \
  --version 3.10 \
  --startup-file passenger_wsgi.py \
  --entry-point application
```

Expected result:

```json
{"result": "success"}
```

Project files were copied into the new application:

```bash
rsync -a \
  --exclude '.git' \
  --exclude '.htaccess' \
  --exclude '__pycache__' \
  --exclude 'public' \
  /home/papesbdy/qbapp2/ \
  /home/papesbdy/qbapp-live/
```

Python dependencies were installed:

```bash
cloudlinux-selector install-modules --json \
  --interpreter python \
  --domain qb.papercuts.school \
  --app-root qbapp-live \
  --requirements-file requirements.txt
```

In `cPanel -> Domains -> qb.papercuts.school`, the document root was changed to:

```text
qbapp-live/public
```

Permissions were corrected:

```bash
chmod 755 /home/papesbdy/qbapp-live
chmod 755 /home/papesbdy/qbapp-live/public
```

Final `passenger_wsgi.py` contents:

```python
import os
import sys

APP_ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, APP_ROOT)
os.chdir(APP_ROOT)

from app import app as application
```

The project's `app.py` imports the real Flask app:

```python
from apps.question_bank.application import app
```

Restart command:

```bash
cloudlinux-selector restart --json \
  --interpreter python \
  --domain qb.papercuts.school \
  --app-root qbapp-live
```

Final working configuration:

```text
Application root: qbapp-live
Document root: qbapp-live/public
Startup file: passenger_wsgi.py
Entry point: application
Python: 3.10
Virtual environment: /home/papesbdy/virtualenv/qbapp-live/3.10
```

## Student Review

The review app runs:

```text
/home/papesbdy/reviewapp/appStudent.py
```

Final `passenger_wsgi.py` contents:

```python
import os
import sys

APP_ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, APP_ROOT)
os.chdir(APP_ROOT)

from appStudent import app as application
```

The CloudLinux entry point was corrected:

```bash
cloudlinux-selector set --json \
  --interpreter python \
  --domain review.papercuts.school \
  --app-root reviewapp \
  --entry-point application \
  --startup-file passenger_wsgi.py
```

Permissions were corrected:

```bash
chmod 755 /home/papesbdy/reviewapp
```

Restart command:

```bash
cloudlinux-selector restart --json \
  --interpreter python \
  --domain review.papercuts.school \
  --app-root reviewapp
```

Final working configuration:

```text
Application root: reviewapp
Document root: review.papercuts.school
Startup file: passenger_wsgi.py
Entry point: application
Python: 3.10
Virtual environment: /home/papesbdy/virtualenv/reviewapp/3.10
```

## Lessons Learned

- The Flask application root and the domain document root are different.
- For the main Question Bank, the working app root is `qbapp-live` and the working document root is `qbapp-live/public`.
- CloudLinux should manage the document-root `.htaccess`.
- `passenger_wsgi.py` must import the actual Flask object as `application`.
- Application directories normally need permission `755`.
- Avoid using `rsync -a` without checking permissions afterwards.
- Do not delete a virtual environment while its application is still registered.
- The most useful diagnostic command was:

```bash
cloudlinux-selector get --json --interpreter python
```

- Seeing `It works! Python v3.10.20` means Passenger works, but the real Flask app has not yet been imported.
- A plain LiteSpeed 404 or `Index of /` usually means the request is not reaching Flask at all.
- A Flask or Passenger 500 usually means routing works, but the application import or dependency loading failed.
