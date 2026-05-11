import logging
from django.core.management.base import BaseCommand
from django.core.exceptions import ObjectDoesNotExist
from ivss_app.models import Video
from ivss_app.video_processor import start_video_processing

logger = logging.getLogger(__name__)

class Command(BaseCommand):
    help = 'Manually trigger video processing for a specific video'

    def add_arguments(self, parser):
        parser.add_argument('video_id', type=str, help='UUID of the video to process')

    def handle(self, *args, **options):
        video_id = options['video_id']
        
        try:
            # Get the video
            video = Video.objects.get(id=video_id)
            
            # Check if video is already processed
            if video.status == 'completed':
                self.stdout.write(
                    self.style.WARNING(f'Video {video_id} is already processed.')
                )
                return
            
            # Update status to indicate processing is starting
            video.status = 'extracting'
            video.save()
            
            self.stdout.write(
                self.style.SUCCESS(f'Starting processing for video {video_id}')
            )
            
            # Start processing
            start_video_processing(video_id)
            
            self.stdout.write(
                self.style.SUCCESS(f'Processing started for video {video_id}')
            )
            
        except ObjectDoesNotExist:
            self.stdout.write(
                self.style.ERROR(f'Video with ID {video_id} does not exist')
            )
        except Exception as e:
            logger.error(f"Error triggering video processing: {str(e)}")
            self.stdout.write(
                self.style.ERROR(f'Failed to trigger processing: {str(e)}')
            )