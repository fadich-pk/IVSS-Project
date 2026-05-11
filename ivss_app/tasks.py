"""
Background tasks for the IVSS application
"""
import logging
from asgiref.sync import sync_to_async, async_to_sync
from channels.layers import get_channel_layer
from django.contrib.auth import get_user_model
from .models import Notification

logger = logging.getLogger(__name__)
User = get_user_model()
channel_layer = get_channel_layer()


def create_notification(user, notification_type, title, message, link=''):
    """
    Create a notification and broadcast it via WebSocket if user is online
    """
    try:
        # Create notification in database
        notification = Notification.objects.create(
            user=user,
            notification_type=notification_type,
            title=title,
            message=message,
            link=link
        )
        
        # Broadcast to all connected WebSocket clients for notifications
        async def broadcast_notification():
            try:
                # Send to the general notifications group that all clients can join
                await channel_layer.group_send(
                    "notifications",  # Broadcast to general notifications group
                    {
                        "type": "notification_message",
                        "notification": {
                            "id": str(notification.id),
                            "title": title,
                            "message": message,
                            "type": notification_type,
                            "link": link,
                            "timestamp": notification.created_at.isoformat(),
                            "read": notification.is_read,
                            "notification_type": notification_type,  # Include notification_type for frontend processing
                            "created_at": notification.created_at.isoformat(),
                            "is_read": notification.is_read
                        }
                    }
                )
            except Exception as e:
                logger.error(f"Error broadcasting notification: {e}")
        
        # Run the async broadcast function using async_to_sync
        try:
            async_to_sync(broadcast_notification)()
        except Exception as e:
            logger.error(f"Error running async broadcast: {e}")
        
        return notification
        
    except Exception as e:
        logger.error(f"Error creating notification: {e}")
        return None


def create_live_monitoring_notification(title, message, notification_type='detection'):
    """
    Create a notification specifically for live monitoring events
    """
    try:
        notification = Notification.objects.create(
            user=None,  # Demo mode - no specific user
            notification_type=notification_type,
            title=title,
            message=message,
            link='/surveillance'
        )
        
        # Broadcast to all connected WebSocket clients
        async def broadcast_to_all():
            try:
                await channel_layer.group_send(
                    "live_monitoring",  # Send live monitoring notifications to separate group
                    {
                        "type": "notification_message",
                        "notification": {
                            "id": str(notification.id),
                            "title": title,
                            "message": message,
                            "type": notification_type,
                            "link": '/surveillance',
                            "timestamp": notification.created_at.isoformat(),
                            "read": notification.is_read,
                            "notification_type": notification_type,  # Include notification_type for frontend processing
                            "created_at": notification.created_at.isoformat(),
                            "is_read": notification.is_read
                        }
                    }
                )
            except Exception as e:
                logger.error(f"Error broadcasting live monitoring notification: {e}")
        
        # Run the async broadcast function using async_to_sync
        try:
            async_to_sync(broadcast_to_all)()
        except Exception as e:
            logger.error(f"Error running async broadcast: {e}")
        
        return notification
        
    except Exception as e:
        logger.error(f"Error creating live monitoring notification: {e}")
        return None


def process_video_task(video_id):
    """
    Placeholder for video processing task
    """
    from .video_processor import start_video_processing
    start_video_processing(video_id)


def send_notification_email(notification_id):
    """
    Placeholder for sending notification emails
    """
    # This is a placeholder function for email notifications
    # In a production system, this would send actual email notifications
    pass


def trigger_model_retraining(feedback_text=None, anomaly_type=None, is_false_alarm=None, corrected_anomaly_type=None, corrected_object_label=None):
    """
    Placeholder for triggering model retraining
    """
    # This is a placeholder function for model retraining
    # In a production system, this would trigger actual model retraining
    logger.info(f"Model retraining triggered with feedback: {feedback_text}, anomaly_type: {anomaly_type}, is_false_alarm: {is_false_alarm}")


# Add delay method to make it compatible with Celery-style calls
class DelayedTask:
    def __init__(self, func):
        self.func = func
    
    def delay(self, *args, **kwargs):
        # Call the function directly when Celery is not available
        try:
            return self.func(*args, **kwargs)
        except Exception as e:
            logger.error(f"Error executing delayed task: {e}")
            return None


# Create delayed versions of the functions
trigger_model_retraining.delay = DelayedTask(trigger_model_retraining).delay