#!/usr/bin/env python
"""
Debug script for video classification
"""
import os
import sys
import django

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'ivss_backend.settings')
django.setup()

from ivss_app.video_processor import VideoProcessor
from ivss_app.models import Video, Detection

def debug_classification():
    """Debug the video classification process"""
    with open('debug_output.txt', 'w') as f:
        try:
            # Get the video
            video = Video.objects.get(id='dd70d425-e30a-4cca-8640-50e3d31e1c90')
            f.write(f"Video: {video.title}, file: {video.video_file.path}\n")

            # Check if file exists
            if os.path.exists(video.video_file.path):
                f.write("Video file exists\n")
            else:
                f.write("Video file does not exist\n")
                return

            # Check existing detections
            existing_detections = Detection.objects.filter(video=video)
            f.write(f"Existing detections: {existing_detections.count()}\n")

            # Create processor and run classification
            processor = VideoProcessor(str(video.id))
            f.write("Created VideoProcessor\n")

            # Run the classification method
            processor._ensure_video_classification()
            f.write("Classification method completed successfully\n")

            # Check detections after
            after_detections = Detection.objects.filter(video=video)
            f.write(f"Detections after classification: {after_detections.count()}\n")

            for d in after_detections:
                f.write(f"Detection: {d.id} - {d.anomaly_type} - {d.description[:100]}\n")

        except Exception as e:
            f.write(f"Error: {str(e)}\n")
            import traceback
            f.write(traceback.format_exc())

if __name__ == "__main__":
    debug_classification()
