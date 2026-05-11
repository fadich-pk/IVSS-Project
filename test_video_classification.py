#!/usr/bin/env python
"""
Test script to verify that every uploaded video gets classified into one of the 4 anomaly types.
"""
import os
import sys
import django
from pathlib import Path

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'ivss_backend.settings')
django.setup()

from ivss_app.models import Video, Detection
from ivss_app.video_processor import VideoProcessor
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def test_video_classification():
    """
    Test that video processing creates classification output for every video.
    """
    logger.info("Starting video classification test...")

    # Get all videos in the database
    videos = Video.objects.all()

    if not videos.exists():
        logger.warning("No videos found in database. Creating a test video entry...")

        # Create a test video entry (without actual file for testing)
        test_video = Video.objects.create(
            title="Test Video for Classification",
            video_file="test_video.mp4",  # This won't exist, but we can test the logic
            status='uploaded'
        )
        videos = [test_video]

    results = []

    for video in videos:
        logger.info(f"Testing video: {video.title} (ID: {video.id})")

        try:
            # Check existing detections before processing
            existing_detections = Detection.objects.filter(video=video)
            logger.info(f"Existing detections before processing: {existing_detections.count()}")

            # Process the video (this will call _ensure_video_classification)
            processor = VideoProcessor(str(video.id))

            # Skip actual frame extraction for testing, just ensure classification
            processor._ensure_video_classification()

            # Check detections after processing
            after_detections = Detection.objects.filter(video=video)
            logger.info(f"Detections after processing: {after_detections.count()}")

            # Verify classification
            classification_found = False
            anomaly_types_found = set()

            for detection in after_detections:
                anomaly_types_found.add(detection.anomaly_type)

                # Check for overall classification detection
                if 'overall video classification' in detection.description.lower():
                    classification_found = True
                    logger.info(f"Found overall classification: {detection.anomaly_type} (confidence: {detection.confidence:.2f})")

            # Verify the classification is one of the 4 allowed types
            allowed_types = {'normal', 'violence', 'abandoned_object', 'suspicious_activity'}
            invalid_types = anomaly_types_found - allowed_types

            if invalid_types:
                logger.error(f"Found invalid anomaly types: {invalid_types}")
                results.append({
                    'video_id': video.id,
                    'video_title': video.title,
                    'status': 'FAILED',
                    'error': f'Invalid anomaly types found: {invalid_types}'
                })
            elif not classification_found:
                logger.error("No overall classification detection found")
                results.append({
                    'video_id': video.id,
                    'video_title': video.title,
                    'status': 'FAILED',
                    'error': 'No overall classification detection found'
                })
            else:
                logger.info(f"✓ Video {video.id} successfully classified")
                results.append({
                    'video_id': video.id,
                    'video_title': video.title,
                    'status': 'PASSED',
                    'anomaly_types': list(anomaly_types_found),
                    'classification_found': classification_found
                })

        except Exception as e:
            logger.error(f"Error testing video {video.id}: {str(e)}")
            results.append({
                'video_id': video.id,
                'video_title': video.title,
                'status': 'ERROR',
                'error': str(e)
            })

    # Summary
    logger.info("\n" + "="*50)
    logger.info("TEST RESULTS SUMMARY")
    logger.info("="*50)

    passed = 0
    failed = 0
    errors = 0

    for result in results:
        status = result['status']
        if status == 'PASSED':
            passed += 1
            logger.info(f"✓ {result['video_title']} (ID: {result['video_id']}) - PASSED")
            if 'anomaly_types' in result:
                logger.info(f"  Anomaly types found: {result['anomaly_types']}")
        elif status == 'FAILED':
            failed += 1
            logger.error(f"✗ {result['video_title']} (ID: {result['video_id']}) - FAILED: {result['error']}")
        else:
            errors += 1
            logger.error(f"✗ {result['video_title']} (ID: {result['video_id']}) - ERROR: {result['error']}")

    logger.info(f"\nTotal videos tested: {len(results)}")
    logger.info(f"Passed: {passed}")
    logger.info(f"Failed: {failed}")
    logger.info(f"Errors: {errors}")

    if failed == 0 and errors == 0:
        logger.info("✓ All tests passed! Video classification is working correctly.")
        return True
    else:
        logger.error("✗ Some tests failed. Video classification needs fixing.")
        return False

if __name__ == "__main__":
    success = test_video_classification()
    sys.exit(0 if success else 1)
