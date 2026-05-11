"""
ASGI config for ivss_backend project.

It exposes the ASGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/4.2/howto/deployment/asgi/
"""

import os
import django
from django.core.asgi import get_asgi_application
from channels.routing import ProtocolTypeRouter, URLRouter
from channels.security.websocket import AllowedHostsOriginValidator
from channels.auth import AuthMiddlewareStack
from django.urls import path

# Setup Django before importing consumers
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'ivss_backend.settings')
django.setup()

# Now import consumers after Django is setup
from ivss_app.consumers_new import EfficientLiveStreamConsumer
from ivss_app.notification_consumer import NotificationConsumer

# Initialize Django ASGI application early to ensure the AppRegistry
# is populated before importing code that may import ORM models.
django_asgi_app = get_asgi_application()

application = ProtocolTypeRouter(
    {
        "http": django_asgi_app,
        "websocket": URLRouter([
            path("ws/live-stream/", EfficientLiveStreamConsumer.as_asgi()),
            path("ws/notifications/", NotificationConsumer.as_asgi()),
        ]),
    }
)