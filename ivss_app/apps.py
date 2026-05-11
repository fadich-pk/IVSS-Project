from django.apps import AppConfig


class IvssAppConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'ivss_app'
    label = 'ivss_app'
    
    def ready(self):
        import ivss_app.signals
