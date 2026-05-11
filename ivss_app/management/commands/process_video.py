from django.core.management.base import BaseCommand
from ivss_app.video_processor import VideoProcessor
from ivss_app.models import Video
import logging

logger = logging.getLogger(__name__)

class Command(BaseCommand):
    help = 'Manually process a video by ID'

    def add_arguments(self, parser):
        parser.add_argument('video_id', type=str, help='ID of the video to process')

    def handle(self, *args, **options):
        video_id = options['video_id']
        
        try:
            # Get the video
            video = Video.objects.get(id=video_id)
            self.stdout.write(f"Found video: {video.title}")
            self.stdout.write(f"Current status: {video.status}")
            
            # Update status to show processing has started
            video.status = 'analyzing'
            video.save()
            
            # Process the video
            processor = VideoProcessor(video_id)
            processor.process_video()
            
            # Check final status
            video.refresh_from_db()
            self.stdout.write(
                self.style.SUCCESS(
                    f'Successfully processed video {video_id}. '
                    f'Final status: {video.status}'
                )
            )
            
            # Show detection results
            detections = video.detections.all()
            if detections.exists():
                self.stdout.write(
                    self.style.SUCCESS(
                        f'Found {detections.count()} anomalies in the video:'
                    )
                )
                for detection in detections:
                    self.stdout.write(
                        f'  - {detection.get_anomaly_type_display()}: '
                        f'{detection.confidence:.2%} confidence at '
                        f'{detection.timestamp:.2f}s'
                    )
            else:
                self.stdout.write(
                    self.style.WARNING(
                        'No anomalies detected in the video.'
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
            # Update video status to failed
            try:
                video = Video.objects.get(id=video_id)
                video.status = 'failed'
                video.error_message = str(e)
                video.save()
            except:
                pass