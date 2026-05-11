""" 
Initialize Celery app for Django
"""
# Only import Celery if it's installed
try:
    from .celery import app as celery_app
    __all__ = ('celery_app',)
except ImportError:
    # Celery not installed yet
    __all__ = ()
