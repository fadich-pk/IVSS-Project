from django.core.management.base import BaseCommand
from ivss_app.models import Video

class Command(BaseCommand):
    help = 'List all videos in the system'

    def handle(self, *args, **options):
        videos = Video.objects.all().order_by('-upload_time')
        
        if not videos.exists():
            self.stdout.write('No videos found in the system.')
            return
            
        self.stdout.write(f"Found {videos.count()} videos:")
        self.stdout.write("=" * 80)
        
        for video in videos:
            upload_time = video.upload_time.strftime('%Y-%m-%d %H:%M:%S') if video.upload_time else 'Unknown'
            file_size = f'{video.file_size:.2f}' if video.file_size else 'Unknown'
            
            self.stdout.write(
                f"ID: {video.id}\n"
                f"Title: {video.title or 'Untitled'}\n"
                f"Status: {video.get_status_display()} ({video.status})\n"
                f"Upload Time: {upload_time}\n"
                f"File Size: {file_size} MB\n"
                f"Detections: {video.detections.count()}\n"
                f"{'-' * 80}"
            )