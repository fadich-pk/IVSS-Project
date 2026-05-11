from django.db import models
from django.contrib.auth.models import User
import uuid
import os

def video_upload_path(instance, filename):
    ext = filename.split('.')[-1]
    filename = f"{uuid.uuid4()}.{ext}"
    # Handle case where user is None (demo mode)
    if instance.user:
        return os.path.join('videos', str(instance.user.id), filename)
    else:
        # For anonymous uploads, store in a general directory
        return os.path.join('videos', 'anonymous', filename)

def frame_upload_path(instance, filename):
    ext = filename.split('.')[-1]
    filename = f"{uuid.uuid4()}.{ext}"
    # Handle case where video is None (e.g., live monitoring detections)
    if instance.video:
        return os.path.join('frames', str(instance.video.id), filename)
    else:
        # For live monitoring, store in a separate directory
        return os.path.join('frames', 'live', filename)

class Video(models.Model):
    STATUS_CHOICES = [
        ('uploaded', 'Uploaded'),
        ('extracting', 'Extracting Frames'),
        ('analyzing', 'Analyzing'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True)
    title = models.CharField(max_length=255)
    video_file = models.FileField(upload_to=video_upload_path)
    upload_time = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='uploaded')
    duration = models.FloatField(null=True, blank=True)
    file_size = models.FloatField(null=True, blank=True)
    fps = models.FloatField(null=True, blank=True)
    total_frames = models.IntegerField(null=True, blank=True)
    processed_frames = models.IntegerField(default=0)
    progress_percentage = models.FloatField(default=0.0)
    error_message = models.TextField(blank=True, null=True)
    
    class Meta:
        ordering = ['-upload_time']
    
    def __str__(self):
        if self.user:
            return f"{self.title} - {self.user.username}"
        else:
            return f"{self.title} - Anonymous"

class Detection(models.Model):
    ANOMALY_TYPES = [
        ('normal', 'Normal'),
        ('violence', 'Violence'),
        ('abandoned_object', 'Abandoned Object'),
        ('suspicious_activity', 'Suspicious Activity'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    video = models.ForeignKey(Video, on_delete=models.CASCADE, related_name='detections', null=True, blank=True)
    source = models.CharField(max_length=20, choices=[('uploaded_video', 'Uploaded Video'), ('live_monitoring', 'Live Monitoring')], default='uploaded_video')
    frame_path = models.CharField(max_length=500)
    anomaly_type = models.CharField(max_length=50, choices=ANOMALY_TYPES)
    confidence = models.FloatField()
    timestamp = models.FloatField()
    created_at = models.DateTimeField(auto_now_add=True)
    description = models.TextField()
    is_false_alarm = models.BooleanField(default=False)
    feedback = models.TextField(blank=True, null=True)
    bounding_box = models.JSONField(null=True, blank=True)
    corrected_anomaly_type = models.CharField(max_length=50, choices=ANOMALY_TYPES, null=True, blank=True)
    corrected_object_label = models.CharField(max_length=100, null=True, blank=True)
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.anomaly_type} at {self.timestamp}s"

class LiveSession(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    session_id = models.CharField(max_length=100, unique=True)
    start_time = models.DateTimeField(auto_now_add=True)
    end_time = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    detected_anomalies = models.IntegerField(default=0)
    
    def __str__(self):
        if self.user:
            return f"Live Session: {self.user.username}"
        else:
            return f"Live Session: Anonymous"


class Notification(models.Model):
    """User notifications for important events"""
    NOTIFICATION_TYPES = [
        ('detection', 'New Detection'),
        ('video_upload', 'Video Upload'),
        ('video_complete', 'Video Processing Complete'),
        ('video_failed', 'Video Processing Failed'),
        ('system', 'System Notification'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications', null=True, blank=True)
    notification_type = models.CharField(max_length=20, choices=NOTIFICATION_TYPES)
    title = models.CharField(max_length=200)
    message = models.TextField()
    link = models.CharField(max_length=200, blank=True)  # Optional link to related content
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        if self.user:
            return f"{self.title} - {self.user.username}"
        else:
            return f"{self.title} - Anonymous"