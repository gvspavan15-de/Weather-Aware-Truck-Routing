import os
from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "routeguard.settings")
application = get_wsgi_application()

# On Vercel serverless environments, SQLite lives in ephemeral /tmp, so ensure
# tables exist on cold start with zero manual step.
if os.getenv("VERCEL"):
    try:
        from django.core.management import call_command
        call_command("migrate", "--noinput", verbosity=0)
    except Exception:
        pass

app = application
