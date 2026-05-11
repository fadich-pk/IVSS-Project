import os
from django.core.management.base import BaseCommand
from django.conf import settings
from accounts.models import User
from ivss_app.models import Video, Detection

class Command(BaseCommand):
    help = 'Delete all user data and accounts from the system'

    def add_arguments(self, parser):
        parser.add_argument(
            '--confirm',
            action='store_true',
            help='Confirm deletion of all user data',
        )

    def handle(self, *args, **options):
        if not options['confirm']:
            self.stdout.write(
                self.style.WARNING(
                    'WARNING: This will delete ALL user accounts and associated data!\n'
                    'Run with --confirm to proceed.'
                )
            )
            return

        # Count records before deletion
        user_count = User.objects.count()
        video_count = Video.objects.count()
        detection_count = Detection.objects.count()

        self.stdout.write(
            f'Deleting {user_count} users, {video_count} videos, {detection_count} detections...'
        )

        # Delete all detections first (due to foreign key constraints)
        Detection.objects.all().delete()
        
        # Delete all videos
        Video.objects.all().delete()
        
        # Delete all users
        User.objects.all().delete()

        # Clear media files if they exist
        media_root = settings.MEDIA_ROOT
        if os.path.exists(media_root):
            # Note: We're not deleting the entire media directory as it might contain other files
            # In a production environment, you'd want to be more careful about this
            self.stdout.write(
                self.style.WARNING(
                    f'Media files remain in {media_root}. '
                    'Manual cleanup may be required.'
                )
            )

        self.stdout.write(
            self.style.SUCCESS(
                'Successfully deleted all user data and accounts!'
            )
        )