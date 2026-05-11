from django.core.management.base import BaseCommand
from ivss_app.video_processor import VideoProcessor
from ivss_app.models import Video
import logging

logger = logging.getLogger(__name__)

class Command(BaseCommand):
    help = 'Debug video processing'

    def add_arguments(self, parser):
        parser.add_argument('video_id', type=str, help='ID of the video to process')

    def handle(self, *args, **options):
        video_id = options['video_id']
        
        try:
            # Get the video
            video = Video.objects.get(id=video_id)
            self.stdout.write(f"Found video: {video.title}")
            self.stdout.write(f"Current status: {video.status}")
            
            # Process the video
            processor = VideoProcessor(video_id)
            processor.process_video()
            
            # Check final status
            video.refresh_from_db()
            self.stdout.write(
                self.style.SUCCESS(
                    f'Processing completed. Final status: {video.status}'
                )
            )
                
        except Video.DoesNotExist:
            self.stdout.write(
                self.style.ERROR(f'Video with ID {video_id} does not exist')
            )
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'Error processing video: {str(e)}')
            )
            import traceback
            traceback.print_exc()