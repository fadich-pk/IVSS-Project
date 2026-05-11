import logging
from django.core.management.base import BaseCommand
from ivss_app.models import Notification

logger = logging.getLogger(__name__)

class Command(BaseCommand):
    help = 'Clear all notifications from the database'

    def handle(self, *args, **options):
        try:
            # Count notifications before deletion
            count = Notification.objects.count()
            
            # Delete all notifications
            Notification.objects.all().delete()
            
            self.stdout.write(
                self.style.SUCCESS(
                    f'Successfully deleted {count} notifications'
                )
            )
            
        except Exception as e:
            logger.error(f"Error clearing notifications: {e}")
            self.stdout.write(
                self.style.ERROR(
                    f'Error clearing notifications: {e}'
                )
            )