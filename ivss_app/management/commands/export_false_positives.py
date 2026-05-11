import os
import json
from django.core.management.base import BaseCommand
from django.conf import settings
from ivss_app.models import Detection

class Command(BaseCommand):
    help = 'Export false positive detections to a dataset for model retraining'

    def add_arguments(self, parser):
        parser.add_argument(
            '--output-dir',
            type=str,
            default=os.path.join(settings.BASE_DIR, 'false_positive_dataset'),
            help='Directory to export false positive frames'
        )

    def handle(self, *args, **options):
        # Get all false alarm detections
        false_alarms = Detection.objects.filter(is_false_alarm=True)
        
        if not false_alarms.exists():
            self.stdout.write(
                self.style.WARNING('No false alarm detections found.')
            )
            return

        # Create output directory
        output_dir = options['output_dir']
        os.makedirs(output_dir, exist_ok=True)
        
        # Export detection data
        false_positive_data = []
        for detection in false_alarms:
            # Copy frame image to dataset directory
            if detection.frame_path and os.path.exists(detection.frame_path):
                # In a real implementation, you would copy the frame image
                # to the dataset directory for retraining
                
                false_positive_data.append({
                    'id': str(detection.id),
                    'video_id': str(detection.video.id) if detection.video else None,
                    'frame_path': detection.frame_path,
                    'anomaly_type': detection.anomaly_type,
                    'confidence': detection.confidence,
                    'timestamp': detection.timestamp,
                    'feedback': detection.feedback,
                    'bounding_box': detection.bounding_box
                })
        
        # Save metadata to JSON file
        metadata_file = os.path.join(output_dir, 'false_positives_metadata.json')
        with open(metadata_file, 'w') as f:
            json.dump(false_positive_data, f, indent=2)
        
        self.stdout.write(
            self.style.SUCCESS(
                f'Successfully exported {len(false_positive_data)} false positive detections '
                f'to {output_dir}'
            )
        )
        
        # In a real implementation, you would also:
        # 1. Copy the actual frame images to the dataset directory
        # 2. Create a training manifest file
        # 3. Add to a training queue for model retraining
        # 4. Log the export for tracking purposes