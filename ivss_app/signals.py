import os
import json
import logging
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.conf import settings
from .models import Detection

logger = logging.getLogger(__name__)

@receiver(post_save, sender=Detection)
def handle_false_alarm_marked(sender, instance, created, **kwargs):
    """
    Signal handler for when a detection is saved.
    If it's marked as a false alarm, add it to the false positive dataset.
    """
    if not created and instance.is_false_alarm:
        try:
            # Add to false positive dataset
            add_to_false_positive_dataset(instance)
        except Exception as e:
            logger.error(f"Error adding detection {instance.id} to false positive dataset: {str(e)}")

def add_to_false_positive_dataset(detection):
    """
    Add a false positive detection to the dataset for model retraining.
    """
    # Define dataset directory
    dataset_dir = os.path.join(settings.BASE_DIR, 'false_positive_dataset')
    os.makedirs(dataset_dir, exist_ok=True)
    
    # Define metadata file path
    metadata_file = os.path.join(dataset_dir, 'false_positives_metadata.json')
    
    # Load existing metadata if it exists
    false_positive_data = []
    if os.path.exists(metadata_file):
        try:
            with open(metadata_file, 'r') as f:
                false_positive_data = json.load(f)
        except Exception as e:
            logger.error(f"Error loading existing false positive metadata: {str(e)}")
    
    # Check if detection is already in the dataset
    existing_entry = next((item for item in false_positive_data if item['id'] == str(detection.id)), None)
    
    if not existing_entry:
        # Add new entry
        false_positive_data.append({
            'id': str(detection.id),
            'video_id': str(detection.video.id) if detection.video else None,
            'frame_path': detection.frame_path,
            'anomaly_type': detection.anomaly_type,
            'confidence': detection.confidence,
            'timestamp': detection.timestamp,
            'feedback': detection.feedback,
            'bounding_box': detection.bounding_box,
            'marked_at': detection.updated_at.isoformat() if hasattr(detection, 'updated_at') else None
        })
        
        # Save updated metadata
        try:
            with open(metadata_file, 'w') as f:
                json.dump(false_positive_data, f, indent=2)
            logger.info(f"Added detection {detection.id} to false positive dataset")
        except Exception as e:
            logger.error(f"Error saving false positive metadata: {str(e)}")
    
    # In a real implementation, you would also:
    # 1. Copy the actual frame image to the dataset directory
    # 2. Create/update a training manifest file
    # 3. Add to a training queue for model retraining
    # 4. Notify a model retraining service