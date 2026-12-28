import os

from channels.routing import ProtocolTypeRouter
from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

django_http_application = get_asgi_application()

application = ProtocolTypeRouter(
    {
        "http": django_http_application,
    }
)
