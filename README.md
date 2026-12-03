# Connect

Connect is a Django-based social app for campus communities. It includes a responsive feed, user profiles, media posts, 24-hour stories, follows, likes, comments direct messages, notifications, and PostgreSQL support. SQLite remains the default for local development.

## Features

- Responsive light and dark themes; the selected theme is remembered in the current browser.
- User registration with required country, region, and Terms/Privacy consent. Existing users can update those fields in **Settings**.
- Profile photos, bios, account privacy, and image/video posts.
- A horizontally scrollable story row; stories support an image or video, an optional caption, and expire from the feed after 24 hours.
- Create menu for posts and stories, plus post likes, comments, saves, and reposts. Saved posts are private to the saving account.
- Follow requests for private accounts, direct messages, and in-app notifications. Users can opt into email alerts for social activity.
- Terms of Service, Privacy Policy, and Copyright information pages.
- PostgreSQL as an opt-in database; SQLite remains the default.

The legal pages are starter text, not legal advice. Review and adapt them to the operator, jurisdiction, and actual data-handling practices before deployment.

## Requirements

- Python 3.11 or newer
- Dependencies from `requirements.txt`
- PostgreSQL only if you choose it instead of SQLite
- Redis recommended for production or multiple application workers

## Run locally on Windows

Open PowerShell in the project directory:

```powershell
cd path/to/folder
py -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py migrate
daphne config.asgi:application --bind 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000/`. If PowerShell blocks activation, run commands using `.\venv\Scripts\python.exe` instead of activating the environment.

`daphne` serves the ASGI application required for live WebSocket chat and notifications. Without `REDIS_URL`, the development channel layer is in-memory and is intended for a single process.

## Email (SMTP)

In development, if SMTP credentials are absent, Connect prints outgoing email to the server console. Django reads environment variables; a `.env` file is
not loaded automatically. To send real email, configure these variables in the same PowerShell session before starting Daphne:

```powershell
$env:EMAIL_HOST = "smtp.gmail.com"
$env:EMAIL_PORT = "587"
$env:EMAIL_USE_TLS = "true"
$env:EMAIL_USE_SSL = "false"
$env:EMAIL_HOST_USER = "your-address@example.com"
$env:EMAIL_HOST_PASSWORD = "your-provider-app-password"
$env:DEFAULT_FROM_EMAIL = "your-address@example.com"
$env:SITE_URL = "http://127.0.0.1:8000"
```

For Gmail, use an app password if required by your account; do not use or commit your normal account password. Use the host, port, and TLS/SSL option specified by your email provider. For production, configure SMTP credentials and a public HTTPS `SITE_URL` through the deployment platform’s secret/environment settings.

Registration sends a welcome email. Django’s password-reset flow uses the same SMTP configuration. Social activity email is optional and can be turned on in **Settings**; in-app notifications do not depend on email.

## Database selection

With `DATABASE_URL` unset, Django uses `db.sqlite3`. To use PostgreSQL, create an empty database and set a valid connection URL in PowerShell:

```powershell
$env:DATABASE_URL = "postgresql://USER:URL_ENCODED_PASSWORD@HOST:5432/DATABASE"
python manage.py migrate
```

Replace every placeholder with the values from your PostgreSQL server. If the password contains URL-reserved characters such as `@`, encode them in the URL (for example, `@` becomes `%40`). Do not share or commit the connection URL.

### Copy existing SQLite records to PostgreSQL

Back up the SQLite database and export its records while `DATABASE_URL` is unset. Use a timestamped backup/export name so existing files are not overwritten. Then point Django at the empty PostgreSQL database, migrate, and import in the same PowerShell session:

```powershell
$migrationStamp = Get-Date -Format "yyyyMMdd-HHmmss"
Copy-Item .\db.sqlite3 ".\db.sqlite3.$migrationStamp.backup"
Remove-Item Env:DATABASE_URL -ErrorAction SilentlyContinue
$export = ".\sqlite-export-$migrationStamp.json"
python manage.py dumpdata --natural-foreign --natural-primary --exclude contenttypes --exclude auth.permission --output $export

$env:DATABASE_URL = "postgresql://USER:URL_ENCODED_PASSWORD@HOST:5432/DATABASE"
python manage.py migrate
python manage.py loaddata $export
```

Keep the export private and delete it when it is no longer needed. The export contains database records; it does **not** copy uploaded files. Copy the full `media` directory, preserving its subdirectories, to the deployment that serves the imported database. Never point `DATABASE_URL` at a database you intend to preserve without first backing it up.

## Uploaded images and videos

Uploads are stored under `media/`; the database stores their relative paths. In local development, `DEBUG=True` serves media from `MEDIA_ROOT`. If a profile or post image is missing, verify that its file exists at the matching path inside `media/`. The interface shows a fallback when a referenced file cannot be loaded, but it cannot restore a file that was not copied or was deleted.

For production, set `DJANGO_DEBUG=false` and configure the web server or object storage to serve `MEDIA_URL` securely. Do not rely on Django’s development media server for a public deployment.

## Optional services

### Redis and WebSockets

Set `REDIS_URL` to a reachable Redis instance to use the Redis channel layer. Run the ASGI app with Daphne. Redis is recommended when deploying multiple workers; the in-memory channel layer does not coordinate across processes.

### Browser push notifications

Configure `VAPID_PUBLIC_KEY`, `VAPID_PRIVATE_KEY`, and `VAPID_ADMIN_EMAIL`. Browser push requires HTTPS in production; localhost is allowed for development.

## Deployment configuration

Set these variables in the hosting platform, not in source control:

- `DJANGO_SECRET_KEY`: a unique, random secret.
- `DJANGO_DEBUG`: `false` in production.
- `DJANGO_ALLOWED_HOSTS`: comma-separated allowed hostnames.
- `DJANGO_CSRF_TRUSTED_ORIGINS`: comma-separated HTTPS origins allowed to submit forms.
- `DATABASE_URL`: optional PostgreSQL URL; omit for SQLite.
- `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USE_TLS`, `EMAIL_USE_SSL`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL`, and `SITE_URL`.
- `REDIS_URL` and VAPID values if using those optional services.

Before deploying, run Django’s deployment checklist:

```powershell
python manage.py check --deploy
```

For Render, set the **Build Command** to:

```text
pip install -r requirements.txt && python manage.py collectstatic --noinput
```

Set the **Start Command** to:

```text
daphne -b 0.0.0.0 -p $PORT config.asgi:application
```

For a service hosted at `https://connect-0vne.onrender.com`, set
`DJANGO_ALLOWED_HOSTS=connect-0vne.onrender.com` and
`DJANGO_CSRF_TRUSTED_ORIGINS=https://connect-0vne.onrender.com`. Set
`DJANGO_DEBUG=false` and a private, unique `DJANGO_SECRET_KEY` as well. WhiteNoise
serves collected CSS, JavaScript, and other static assets after the build command
runs. Apply database migrations during deployment when the schema changes.

Configure HTTPS, secure media storage, backups, and monitoring for the deployment environment.

## Tests and migrations

Run the Django test suite and verify model migrations:

```powershell
python manage.py test
python manage.py makemigrations --check --dry-run
```

Apply new migrations before starting an updated app:

```powershell
python manage.py migrate
```