#!/usr/bin/env python
"""
Management command to update existing detections with proper source field
"""
import os
import sys
from django.core.management.base import BaseCommand
from ivss_app.models import Detection

class Command(BaseCommand):
    help = 'Update existing detections with proper source field based on video relationship'

    def handle(self, *args, **options):
        self.stdout.write('Updating detection source fields...')
        
        # Update detections that have a video (uploaded video detections)
        uploaded_detections = Detection.objects.filter(video__isnull=False)
        updated_uploaded = 0
        for detection in uploaded_detections:
            detection.source = 'uploaded_video'
            detection.save()
            updated_uploaded += 1
        
        # Update detections that don't have a video (live monitoring detections)
        live_detections = Detection.objects.filter(video__isnull=True)
        updated_live = 0
        for detection in live_detections:
            detection.source = 'live_monitoring'
            detection.save()
            updated_live += 1
            
        self.stdout.write(
            self.style.SUCCESS(
                f'Successfully updated {updated_uploaded} uploaded video detections '
                f'and {updated_live} live monitoring detections'
            )
        )