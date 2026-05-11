# ivss_app/serializers.py
from rest_framework import serializers
from .models import Video, Detection, LiveSession, Notification
from accounts.models import UserProfile

class VideoSerializer(serializers.ModelSerializer):
    user = serializers.StringRelatedField(read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    
    def validate_video_file(self, value):
        # Check file size (max 50MB)
        if value.size > 50 * 1024 * 1024:  # 50MB in bytes
            raise serializers.ValidationError('File size exceeds 50MB limit.')
        return value
    
    class Meta:
        model = Video
        fields = ['id', 'title', 'video_file', 'upload_time', 'status', 
                  'status_display', 'duration', 'file_size', 'user', 'fps',
                  'total_frames', 'processed_frames', 'progress_percentage', 'error_message']
        read_only_fields = ['id', 'upload_time', 'status', 'user', 'duration', 
                           'file_size', 'fps', 'total_frames', 'processed_frames', 
                           'progress_percentage', 'error_message']

class DetectionSerializer(serializers.ModelSerializer):
    video_title = serializers.CharField(source='video.title', read_only=True)
    anomaly_type_display = serializers.CharField(source='get_anomaly_type_display', read_only=True)
    # Add this line for proper time formatting:
    created_at = serializers.DateTimeField(format='%Y-%m-%d %H:%M:%S')
    frame_url = serializers.SerializerMethodField()

    def get_frame_url(self, obj):
        """Get the full URL for the detection frame"""
        if obj.frame_path:
            from django.conf import settings
            # Return the media URL for the frame
            return f"{settings.MEDIA_URL}{obj.frame_path}"
        return None

    class Meta:
        model = Detection
        fields = ['id', 'video', 'video_title', 'anomaly_type', 'anomaly_type_display',
                  'confidence', 'timestamp', 'created_at', 'description',
                  'is_false_alarm', 'feedback', 'source', 'bounding_box', 'frame_path', 'frame_url',
                  'corrected_anomaly_type', 'corrected_object_label']
        read_only_fields = ['id', 'created_at', 'corrected_anomaly_type', 'corrected_object_label']

class LiveSessionSerializer(serializers.ModelSerializer):
    user = serializers.StringRelatedField(read_only=True)
    
    class Meta:
        model = LiveSession
        fields = ['id', 'session_id', 'start_time', 'end_time', 
                  'is_active', 'detected_anomalies', 'user']
        read_only_fields = ['id', 'start_time', 'user']


class NotificationSerializer(serializers.ModelSerializer):
    """Serializer for notifications"""
    notification_type_display = serializers.CharField(source='get_notification_type_display', read_only=True)
    
    class Meta:
        model = Notification
        fields = ['id', 'notification_type', 'notification_type_display', 'title', 
                  'message', 'link', 'is_read', 'created_at']
        read_only_fields = ['id', 'created_at']