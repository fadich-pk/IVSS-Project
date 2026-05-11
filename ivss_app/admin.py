from django.contrib import admin
from .models import Video, Detection, LiveSession

@admin.register(Video)
class VideoAdmin(admin.ModelAdmin):
    list_display = ('title', 'user', 'upload_time', 'status')
    list_filter = ('status', 'upload_time')
    search_fields = ('title', 'user__username')

@admin.register(Detection)
class DetectionAdmin(admin.ModelAdmin):
    list_display = ('anomaly_type', 'video', 'confidence', 'created_at')
    list_filter = ('anomaly_type', 'created_at')
    search_fields = ('video__title',)

@admin.register(LiveSession)
class LiveSessionAdmin(admin.ModelAdmin):
    list_display = ('user', 'session_id', 'start_time', 'is_active')
    list_filter = ('is_active', 'start_time')