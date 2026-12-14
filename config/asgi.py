"""
ASGI config for vizdoom_liveview project.
"""

import os

from django_asgi_realtime.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

# Serves HTTP and the WebSockets declared in urls.py
application = get_asgi_application()
