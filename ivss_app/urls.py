from django.urls import path, include
from rest_framework.routers import DefaultRouter
from django.views.generic import TemplateView
from .views import VideoViewSet, DetectionViewSet, LiveSessionViewSet, NotificationViewSet, dashboard_metrics, train_detection_model, get_model_status, export_detections

router = DefaultRouter()
router.register(r'videos', VideoViewSet, basename='video')
router.register(r'detections', DetectionViewSet, basename='detection')
router.register(r'live-sessions', LiveSessionViewSet, basename='live-session')
router.register(r'notifications', NotificationViewSet, basename='notification')

urlpatterns = [
    path('', include(router.urls)),
    path('dashboard/', dashboard_metrics, name='dashboard_metrics'),
    path('train-model/', train_detection_model, name='train_model'),
    path('model-status/', get_model_status, name='model_status'),
    path('export_detections/', export_detections, name='export_detections'),
]