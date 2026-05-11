from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator

# Create your views here.
# ivss_app/views.py
from rest_framework import viewsets, status
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.pagination import PageNumberPagination
from django.shortcuts import get_object_or_404
from django.db import models
from django.utils import timezone
from datetime import timedelta
from .models import Video, Detection, LiveSession, Notification
from .serializers import VideoSerializer, DetectionSerializer, LiveSessionSerializer, NotificationSerializer
try:
    from .tasks import process_video_task, send_notification_email
    CELERY_AVAILABLE = True
    print("CELERY AVAILABLE: True")
except ImportError as e:
    CELERY_AVAILABLE = False
    print(f"CELERY AVAILABLE: False, Error: {e}")

# Always import threading-based processing as fallback
try:
    from .video_processor import start_video_processing
    THREADING_AVAILABLE = True
    print("THREADING PROCESSING: Available")
except ImportError as e:
    THREADING_AVAILABLE = False
    print(f"THREADING PROCESSING: Failed to import, Error: {e}")
    start_video_processing = None
from .ml_models.spatial_autoencoder import SpatialAutoencoder
from .ml_models.yolo_detector import YOLODetector
from .ml_models.frame_selector import FrameSelector
import uuid
import cv2
import base64
import json
import logging
import os

logger = logging.getLogger(__name__)

@method_decorator(csrf_exempt, name='dispatch')
class VideoViewSet(viewsets.ModelViewSet):
    serializer_class = VideoSerializer
    permission_classes = []  # No authentication required
    
    def get_queryset(self):
        # Return all videos (no user filtering)
        return Video.objects.all()
    
    def perform_create(self, serializer):
        # Save video without user (demo mode)
        video = serializer.save()

        logger.info(f"Video saved with ID: {video.id}, starting processing...")

        # Set status to processing before starting
        video.status = 'processing'
        video.save()

        # Skip notification creation - handled by frontend only (per requirements)
        # Create immediate notification for video upload (to update UI)
        # try:
        #     from .tasks import create_notification
        #     # Create upload notification to inform user that processing has started
        #     create_notification(
        #         user=video.user,  # Will be None in demo mode
        #         notification_type='video_upload',  # Using video_upload for upload notification
        #         title='Video Upload Successful',
        #         message=f'Your video "{video.title}" has been uploaded successfully. Processing started...',
        #         link=f'/detection?video_id={video.id}'
        #     )
        # except Exception as e:
        #     logger.error(f"Failed to create upload notification: {str(e)}")

        try:
            # Check if threading processing is available
            if start_video_processing is None:
                raise Exception("Threading processing not available - import failed")

            # Start video processing with threading (primary method for reliability)
            logger.info(f"Using threading to process video {video.id}")
            start_video_processing(str(video.id))
            logger.info(f"Started threading processing for video {video.id}")
        except Exception as e:
            logger.error(f"Failed to start video processing for video {video.id}: {str(e)}", exc_info=True)
            # Update video status to failed
            video.status = 'failed'
            video.error_message = f'Failed to start processing: {str(e)}'
            video.save()

        # Return the video instance to continue with normal DRF processing
        return video
    
    @action(detail=True, methods=['get'])
    def status(self, request, pk=None):
        """
        Get processing status of a video
        """
        video = self.get_object()
        return Response({
            'id': str(video.id),
            'status': video.status,
            'status_display': video.get_status_display(),
            'progress_percentage': video.progress_percentage,
            'processed_frames': video.processed_frames,
            'total_frames': video.total_frames,
            'error_message': video.error_message
        })

    def destroy(self, request, *args, **kwargs):
        """
        Delete a video and all related detections and notifications
        """
        try:
            video = self.get_object()
            
            # Get the video file path before deletion
            video_file_path = video.video_file.path if video.video_file else None
            
            # Delete all related detections first (foreign key constraint)
            Detection.objects.filter(video=video).delete()
            
            # Delete related notifications (if any)
            # Delete notifications that reference this video in message or link
            Notification.objects.filter(
                models.Q(message__icontains=str(video.id)) |
                models.Q(link__icontains=str(video.id))
            ).delete()
            
            # Skip notification creation - handled by frontend only
            # Create notification for video deletion before the video is deleted
            # try:
            #     from .tasks import create_notification
            #     create_notification(
            #         user=video.user,  # Will be None in demo mode
            #         notification_type='video_upload',  # Using video_upload for consistency with upload notification
            #         title='Video Deleted Successfully',
            #         message=f'Your video "{video.title}" has been deleted successfully.',
            #         link='/library'  # Link to library page
            #     )
            # except Exception as e:
            #     logger.error(f"Failed to create deletion notification: {str(e)}")
            
            # Delete the video
            video.delete()
            
            # Delete the actual video file from the file system if it exists
            if video_file_path and os.path.exists(video_file_path):
                try:
                    os.remove(video_file_path)
                    logger.info(f"Deleted video file: {video_file_path}")
                except Exception as file_error:
                    logger.error(f"Error deleting video file {video_file_path}: {str(file_error)}")
            
            return Response({
                'status': 'success',
                'message': 'Video and related detections deleted successfully'
            }, status=status.HTTP_200_OK)
        except Exception as e:
            logger.error(f"Error deleting video: {str(e)}")
            return Response({
                'status': 'error',
                'message': f'Failed to delete video: {str(e)}'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=False, methods=['delete'], url_path='delete_all')
    def delete_all(self, request):
        """
        Delete all videos, related detections, and notifications
        """
        try:
            # Get all video file paths before deletion
            video_file_paths = list(Video.objects.values_list('video_file', flat=True))
            
            # Delete all detections first (foreign key constraint)
            Detection.objects.all().delete()
            
            # Delete all videos
            Video.objects.all().delete()
            
            # Delete all notifications
            Notification.objects.all().delete()
            
            # Delete all video files from the file system
            import os
            from django.conf import settings
            deleted_files_count = 0
            for video_file_path in video_file_paths:
                if video_file_path:
                    full_video_path = os.path.join(settings.MEDIA_ROOT, video_file_path)
                    if os.path.exists(full_video_path):
                        try:
                            os.remove(full_video_path)
                            deleted_files_count += 1
                        except Exception as file_error:
                            logger.error(f"Error deleting video file {full_video_path}: {str(file_error)}")
            
            logger.info(f"Deleted {deleted_files_count} video files")
            
            # Skip notification creation - handled by frontend only
            # Create notification for bulk video deletion
            # try:
            #     from .tasks import create_notification
            #     create_notification(
            #         user=None,  # No specific user for bulk deletion
            #         notification_type='video_upload',  # Using video_upload for consistency
            #         title='All Videos Deleted Successfully',
            #         message='All videos have been deleted successfully.',
            #         link='/library'  # Link to library page
            #     )
            # except Exception as e:
            #     logger.error(f"Failed to create bulk deletion notification: {str(e)}")
            
            return Response({
                'status': 'success',
                'message': 'All videos, detections, and notifications deleted successfully'
            }, status=status.HTTP_200_OK)
        except Exception as e:
            logger.error(f"Error deleting all videos: {str(e)}")
            return Response({
                'status': 'error',
                'message': f'Failed to delete videos: {str(e)}'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

class CustomPageNumberPagination(PageNumberPagination):
    page_size = 100  # Number of detections per page
    page_size_query_param = 'page_size'
    max_page_size = 200  # Maximum allowed page size


class DetectionViewSet(viewsets.ModelViewSet):
    serializer_class = DetectionSerializer
    permission_classes = []  # No authentication required
    pagination_class = CustomPageNumberPagination
    
    def get_queryset(self):
        # Start with all detections (don't apply minimum confidence threshold here)
        # We want to return all detections that were properly analyzed
        queryset = Detection.objects.select_related('video')
        
        # Filter by video_id
        video_id = self.request.query_params.get('video_id') if hasattr(self.request, 'query_params') else self.request.GET.get('video_id')
        if video_id:
            # Validate UUID format
            try:
                uuid.UUID(video_id)
            except ValueError:
                logger.warning(f"Invalid video_id format in request: {video_id}")
                # Return empty queryset for invalid video_id
                return queryset.none()
            
            queryset = queryset.filter(video_id=video_id)
        
        # Filter by anomaly type
        anomaly_type = self.request.query_params.get('anomaly_type') if hasattr(self.request, 'query_params') else self.request.GET.get('anomaly_type')
        if anomaly_type:
            queryset = queryset.filter(anomaly_type=anomaly_type)
        
        # Filter by confidence threshold (if specified)
        min_confidence = self.request.query_params.get('min_confidence') if hasattr(self.request, 'query_params') else self.request.GET.get('min_confidence')
        if min_confidence:
            try:
                queryset = queryset.filter(confidence__gte=float(min_confidence))
            except ValueError:
                pass
        
        # Filter by date range
        start_date = self.request.query_params.get('start_date') if hasattr(self.request, 'query_params') else self.request.GET.get('start_date')
        end_date = self.request.query_params.get('end_date') if hasattr(self.request, 'query_params') else self.request.GET.get('end_date')
        if start_date:
            queryset = queryset.filter(created_at__gte=start_date)
        if end_date:
            queryset = queryset.filter(created_at__lte=end_date)
        
        # Exclude false alarms option
        exclude_false_alarms = self.request.query_params.get('exclude_false_alarms', 'false') if hasattr(self.request, 'query_params') else self.request.GET.get('exclude_false_alarms', 'false')
        if exclude_false_alarms and exclude_false_alarms.lower() == 'true':
            queryset = queryset.filter(is_false_alarm=False)
        
        # Sorting
        sort_by = self.request.query_params.get('sort_by', '-created_at') if hasattr(self.request, 'query_params') else self.request.GET.get('sort_by')
        valid_sorts = ['created_at', '-created_at', 'confidence', '-confidence', 'timestamp', '-timestamp']
        if sort_by in valid_sorts:
            queryset = queryset.order_by(sort_by)
        
        return queryset
    
    def list(self, request, *args, **kwargs):
        # Override list to add pagination and limit the number of results
        queryset = self.filter_queryset(self.get_queryset())
        
        # Add pagination
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=['get'], url_path='key-frames')
    def key_frames(self, request):
        """
        Get frames for a video using frame selection logic.
        By default, this returns all frames in anomaly segments.
        """
        # Get video_id from query parameters
        video_id = request.query_params.get('video_id')
        
        # Get selection type parameter (key-frames vs all-frames-in-segments)
        selection_type = request.query_params.get('selection_type', 'all')  # Default to all frames in segments
        
        if not video_id:
            return Response({
                'error': 'video_id parameter is required'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # Validate UUID format
        try:
            uuid.UUID(video_id)
        except ValueError:
            return Response({
                'error': 'Invalid video_id format. Must be a valid UUID.'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # Verify that the video exists
        try:
            video = Video.objects.get(id=video_id)
        except Video.DoesNotExist:
            return Response({
                'error': 'Video not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        try:
            # Use FrameSelector to get frames
            selector = FrameSelector(video_id=video_id)
            
            # Get all detections for this video (with additional validation)
            all_detections = Detection.objects.filter(video_id=video_id).order_by('timestamp')
            
            # Additional validation: Ensure all detections belong to the correct video
            for detection in all_detections:
                if str(detection.video_id) != video_id:
                    logger.error(f"Inconsistent video_id in detection {detection.id}: expected {video_id}, got {detection.video_id}")
                    # This should not happen, but if it does, we should filter properly
                    all_detections = all_detections.filter(video_id=video_id)
                    break
            
            # Identify anomaly segments
            segments = selector.identify_anomaly_segments(list(all_detections))
            
            if selection_type == 'key':
                # Select only key frames (start and end of segments)
                selected_detections = selector.select_key_frames(segments)
                selection_description = 'key frames'
            else:
                # Select all frames in segments (default)
                selected_detections = selector.select_all_frames_in_segments(segments)
                selection_description = 'all frames in segments'
            
            # Serialize the selected detections
            serializer = self.get_serializer(selected_detections, many=True)
            
            # Add metadata about the selection process
            response_data = {
                'detections': serializer.data,
                'total_original_detections': all_detections.count(),
                'selected_detections_count': len(selected_detections),
                'selection_type': selection_type,
                'message': f'Selected {len(selected_detections)} {selection_description} from {all_detections.count()} total detections'
            }
            
            return Response(response_data)
        except Exception as e:
            logger.error(f'Error getting frames for video {video_id}: {str(e)}')
            return Response({
                'error': f'Failed to get frames: {str(e)}'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=True, methods=['post'])
    def mark_false_alarm(self, request, pk=None):
        detection = self.get_object()
        detection.is_false_alarm = not detection.is_false_alarm  # Toggle
        detection.save()
        return Response({
            'status': 'success',
            'is_false_alarm': detection.is_false_alarm,
            'message': 'Marked as false alarm' if detection.is_false_alarm else 'Unmarked as false alarm'
        })

    @action(detail=False, methods=['post'], url_path='clear-all')
    def clear_all(self, request):
        """
        Clear all detections from the database
        """
        try:
            # Get filtered queryset (respects existing filters like confidence threshold)
            queryset = self.get_queryset()
            count = queryset.count()
            
            # Get all detection frame paths before deletion
            frame_paths = list(queryset.values_list('frame_path', flat=True))
            
            # Delete all related notifications first
            detection_ids = queryset.values_list('id', flat=True)
            for detection_id in detection_ids:
                Notification.objects.filter(
                    models.Q(message__icontains=str(detection_id)) |
                    models.Q(link__icontains=str(detection_id))
                ).delete()
            
            # Delete all detections in the queryset
            queryset.delete()
            
            # Delete all frame image files from the file system
            import os
            from django.conf import settings
            deleted_files_count = 0
            for frame_path in frame_paths:
                if frame_path:
                    full_frame_path = os.path.join(settings.MEDIA_ROOT, frame_path)
                    if os.path.exists(full_frame_path):
                        try:
                            os.remove(full_frame_path)
                            deleted_files_count += 1
                        except Exception as file_error:
                            logger.error(f"Error deleting detection frame file {full_frame_path}: {str(file_error)}")
            
            logger.info(f"Deleted {deleted_files_count} detection frame files")
            
            return Response({
                'status': 'success',
                'message': f'Successfully deleted {count} detections',
                'deleted_count': count
            })
        except Exception as e:
            return Response({
                'status': 'error',
                'message': f'Failed to clear detections: {str(e)}'
            }, status=500)
    
    @action(detail=True, methods=['post'])
    def submit_feedback(self, request, pk=None):
        """
        Submit user feedback for detections to improve model training
        """
        try:
            detection = self.get_object()
            feedback_text = request.data.get('feedback', '')
            is_false_alarm = request.data.get('is_false_alarm', False)
            feedback_timestamp = request.data.get('feedback_timestamp', None)
            detection_id = request.data.get('detection_id', None)
            
            # Get corrected labels from feedback
            corrected_anomaly_type = request.data.get('corrected_anomaly_type', None)
            corrected_object_label = request.data.get('corrected_object_label', None)
            
            # Validate corrected anomaly type if provided
            if corrected_anomaly_type:
                valid_anomaly_types = [choice[0] for choice in Detection.ANOMALY_TYPES]
                if corrected_anomaly_type not in valid_anomaly_types:
                    return Response({
                        'status': 'error',
                        'message': f'Invalid anomaly type. Valid types are: {", ".join(valid_anomaly_types)}'
                    }, status=status.HTTP_400_BAD_REQUEST)
            
            # Store detailed feedback
            detection.feedback = feedback_text
            detection.feedback_timestamp = feedback_timestamp
            detection.is_false_alarm = is_false_alarm
            
            # Update corrected labels if provided
            if corrected_anomaly_type:
                detection.corrected_anomaly_type = corrected_anomaly_type
            if corrected_object_label:
                detection.corrected_object_label = corrected_object_label
            
            detection.save()
            
            # Log the feedback for model improvement
            logger.info(f"Detailed feedback received for detection {detection.id}: {feedback_text}")
            logger.info(f"Corrected anomaly type: {corrected_anomaly_type}, Corrected object label: {corrected_object_label}")
            
            # Add to feedback dataset for model training
            try:
                self.add_to_feedback_dataset(detection, feedback_text, feedback_timestamp)
            except Exception as dataset_error:
                logger.error(f"Error adding detection {detection.id} to feedback dataset: {str(dataset_error)}")
            
            # Process feedback in fusion logic to improve detection accuracy
            try:
                from .ml_models.fusion_logic import FusionLogic
                fusion_logic = FusionLogic()
                fusion_logic.process_feedback(str(detection.id), feedback_text, is_false_alarm)
            except Exception as fusion_error:
                logger.error(f"Error processing feedback in fusion logic for detection {detection.id}: {str(fusion_error)}")
            
            # Trigger model retraining with feedback
            try:
                from .tasks import trigger_model_retraining
                # Only trigger retraining if Celery is available
                trigger_model_retraining.delay(feedback_text, detection.anomaly_type, detection.is_false_alarm, corrected_anomaly_type, corrected_object_label)
            except ImportError:
                logger.warning("Celery not available, skipping model retraining trigger")
            except Exception as retrain_error:
                logger.error(f"Error triggering model retraining: {str(retrain_error)}")
            
            return Response({
                'status': 'success',
                'message': 'Feedback submitted successfully for model training'
            })
        except Exception as e:
            logger.error(f"Error submitting feedback for detection {pk}: {str(e)}")
            return Response({
                'status': 'error',
                'message': 'Failed to submit feedback'
            }, status=500)
    
    def add_to_feedback_dataset(self, detection, feedback_text, feedback_timestamp):
        """
        Add detection feedback to dataset for model training
        """
        import json
        import os
        from django.conf import settings
        
        # Create feedback dataset directory
        feedback_dir = os.path.join(settings.BASE_DIR, 'feedback_dataset')
        os.makedirs(feedback_dir, exist_ok=True)
        
        # Create feedback entry
        feedback_entry = {
            'detection_id': str(detection.id),
            'video_id': str(detection.video.id) if detection.video else None,
            'frame_path': detection.frame_path,
            'anomaly_type': detection.anomaly_type,
            'confidence': detection.confidence,
            'timestamp': detection.timestamp,
            'feedback_text': feedback_text,
            'feedback_timestamp': feedback_timestamp,
            'is_false_alarm': detection.is_false_alarm,
            'bounding_box': detection.bounding_box
        }
        
        # Append to feedback dataset file
        feedback_file = os.path.join(feedback_dir, 'feedback_dataset.json')
        feedback_data = []
        
        # Load existing feedback if file exists
        if os.path.exists(feedback_file):
            try:
                with open(feedback_file, 'r') as f:
                    feedback_data = json.load(f)
            except Exception as e:
                logger.error(f"Error loading existing feedback dataset: {str(e)}")
        
        # Add new feedback entry
        feedback_data.append(feedback_entry)
        
        # Save updated feedback dataset
        try:
            with open(feedback_file, 'w') as f:
                json.dump(feedback_data, f, indent=2)
            logger.info(f"Added feedback for detection {detection.id} to feedback dataset")
        except Exception as e:
            logger.error(f"Error saving feedback dataset: {str(e)}")
    
    def destroy(self, request, *args, **kwargs):
        """
        Delete a detection and any related notifications
        """
        try:
            detection = self.get_object()
            
            # Get the frame file path before deletion
            frame_file_path = detection.frame_path
            
            # Delete any notifications related to this detection
            # Detection IDs might appear in notification messages or links
            Notification.objects.filter(
                models.Q(message__icontains=str(detection.id)) |
                models.Q(link__icontains=str(detection.id))
            ).delete()
            
            # Delete the detection
            detection.delete()
            
            # Delete the actual frame image file from the file system if it exists
            if frame_file_path:
                import os
                from django.conf import settings
                full_frame_path = os.path.join(settings.MEDIA_ROOT, frame_file_path)
                if os.path.exists(full_frame_path):
                    try:
                        os.remove(full_frame_path)
                        logger.info(f"Deleted detection frame file: {full_frame_path}")
                    except Exception as file_error:
                        logger.error(f"Error deleting detection frame file {full_frame_path}: {str(file_error)}")
            
            return Response({
                'status': 'success',
                'message': 'Detection deleted successfully'
            }, status=status.HTTP_200_OK)
        except Exception as e:
            logger.error(f"Error deleting detection: {str(e)}")
            return Response({
                'status': 'error',
                'message': f'Failed to delete detection: {str(e)}'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=False, methods=['post'], url_path='group_feedback')
    def group_feedback(self, request):
        """
        Submit feedback for a group of detections
        """
        try:
            group_type = request.data.get('group_type')
            group_id = request.data.get('group_id')
            feedback = request.data.get('feedback', '')
            feedback_timestamp = request.data.get('feedback_timestamp', None)
            
            # Get corrected labels from feedback
            corrected_anomaly_type = request.data.get('corrected_anomaly_type', None)
            corrected_object_label = request.data.get('corrected_object_label', None)
            
            if not group_type or not group_id:
                return Response({
                    'status': 'error',
                    'message': 'group_type and group_id are required'
                }, status=status.HTTP_400_BAD_REQUEST)
            
            # Validate corrected anomaly type if provided
            if corrected_anomaly_type:
                valid_anomaly_types = [choice[0] for choice in Detection.ANOMALY_TYPES]
                if corrected_anomaly_type not in valid_anomaly_types:
                    return Response({
                        'status': 'error',
                        'message': f'Invalid anomaly type. Valid types are: {", ".join(valid_anomaly_types)}'
                    }, status=status.HTTP_400_BAD_REQUEST)
            
            # Get detections based on group type
            detections = []
            if group_type == 'video':
                # Group by video - get all detections for this video
                # Validate that group_id is a valid UUID format
                try:
                    uuid.UUID(group_id)
                    detections = Detection.objects.filter(video_id=group_id)
                except ValueError:
                    return Response({
                        'status': 'error',
                        'message': 'Invalid video ID format provided'
                    }, status=status.HTTP_400_BAD_REQUEST)
            elif group_type == 'date':
                # Group by date - get all live monitoring detections for this date
                from datetime import datetime
                try:
                    date_obj = datetime.strptime(group_id, '%Y-%m-%d').date()
                    # Get live monitoring detections for the entire day
                    detections = Detection.objects.filter(
                        created_at__date=date_obj,  # Filter by date only
                        source='live_monitoring'  # Only live monitoring detections
                    )
                except ValueError:
                    return Response({
                        'status': 'error',
                        'message': 'Invalid date format. Use YYYY-MM-DD'
                    }, status=status.HTTP_400_BAD_REQUEST)
            else:
                return Response({
                    'status': 'error',
                    'message': 'Invalid group_type. Use video or date'
                }, status=status.HTTP_400_BAD_REQUEST)
            
            # Check if the query executed successfully and if detections exist
            try:
                # Evaluate the queryset to check if it's valid
                detections_list = list(detections)
                
                # Check if any detections were found
                if not detections_list and group_type == 'video':
                    # Check if the video exists
                    try:
                        from .models import Video
                        # Validate that group_id is a valid UUID before checking in database
                        uuid.UUID(group_id)  # This will raise ValueError if invalid
                        video_exists = Video.objects.filter(id=group_id).exists()
                        if not video_exists:
                            return Response({
                                'status': 'error',
                                'message': f'Video with ID {group_id} does not exist'
                            }, status=status.HTTP_400_BAD_REQUEST)
                    except ValueError:
                        # Invalid UUID format
                        return Response({
                            'status': 'error',
                            'message': f'Invalid video ID format: {group_id}'
                        }, status=status.HTTP_400_BAD_REQUEST)
                    except Exception as e:
                        # If there's an error checking video existence, return a specific error
                        logger.error(f"Error checking video existence: {str(e)}")
                        return Response({
                            'status': 'error',
                            'message': f'Error checking video existence: {str(e)}'
                        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
                elif not detections_list and group_type == 'date':
                    # No detections found for this date, which is valid - just return success with 0 updates
                    pass
            except Exception as query_error:
                logger.error(f"Error querying detections: {str(query_error)}")
                return Response({
                    'status': 'error',
                    'message': f'Database query error: {str(query_error)}'
                }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
            
            # Update all detections in the group with the feedback
            # Determine if this feedback indicates a false alarm
            # Only mark as false alarm if the feedback specifically mentions it
            is_false_alarm = 'false alarm' in feedback.lower() or 'not an anomaly' in feedback.lower()
            
            updated_count = 0
            for detection in detections_list:
                detection.feedback = feedback
                detection.feedback_timestamp = feedback_timestamp
                # Update is_false_alarm based on current feedback (not just setting when true)
                detection.is_false_alarm = is_false_alarm
                
                # Update corrected labels if provided
                if corrected_anomaly_type:
                    detection.corrected_anomaly_type = corrected_anomaly_type
                if corrected_object_label:
                    detection.corrected_object_label = corrected_object_label
                
                try:
                    detection.save()
                    updated_count += 1
                except Exception as save_error:
                    logger.error(f"Error saving detection {detection.id}: {str(save_error)}")
                    # Continue with other detections instead of failing the entire operation
                    continue
            
            # Log the feedback for model improvement
            logger.info(f"Group feedback received for {group_type} {group_id}: {feedback}. Updated {updated_count} detections.")
            logger.info(f"Corrected labels - Anomaly: {corrected_anomaly_type}, Object: {corrected_object_label}")
            
            # Trigger model retraining with group feedback
            try:
                from .tasks import trigger_model_retraining
                # Only trigger retraining if Celery is available
                # For group feedback, we need to handle this differently since it affects multiple detections
                # We'll use the corrected anomaly type as the anomaly_type parameter if available, otherwise None
                anomaly_type_for_task = corrected_anomaly_type if corrected_anomaly_type else None
                # Execute the task asynchronously
                trigger_model_retraining.delay(feedback, anomaly_type_for_task, is_false_alarm, corrected_anomaly_type, corrected_object_label)
            except ImportError:
                logger.warning("Celery not available, skipping model retraining trigger")
            except Exception as retrain_error:
                logger.error(f"Error triggering model retraining for group feedback: {str(retrain_error)}")
                # Continue processing even if task fails - don't let task execution failure prevent feedback submission
                pass
            
            return Response({
                'status': 'success',
                'message': f'Feedback submitted successfully for {updated_count} detections',
                'updated_count': updated_count
            })
        
        except ValueError as ve:
            logger.error(f"ValueError in group feedback: {str(ve)}")
            return Response({
                'status': 'error',
                'message': f'Invalid value provided: {str(ve)}'
            }, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            logger.error(f"Unexpected error in group feedback: {str(e)}")
            return Response({
                'status': 'error',
                'message': f'An unexpected error occurred: {str(e)}'
            }, status=500)
    
    @action(detail=False, methods=['get'])
    def statistics(self, request):
        """
        Get detection statistics
        """
        queryset = self.get_queryset()
        
        total_detections = queryset.count()
        false_alarms = queryset.filter(is_false_alarm=True).count()
        feedback_count = queryset.extra(where=["feedback IS NOT NULL AND feedback != ''"]).count()
        
        # Count by anomaly type
        anomaly_counts = {}
        for choice in Detection.ANOMALY_TYPES:
            anomaly_type = choice[0]
            count = queryset.filter(anomaly_type=anomaly_type).count()
            if count > 0:
                anomaly_counts[anomaly_type] = {
                    'count': count,
                    'label': choice[1]
                }
        
        # Average confidence
        avg_confidence = queryset.aggregate(models.Avg('confidence'))['confidence__avg'] or 0
        
        return Response({
            'total_detections': total_detections,
            'false_alarms': false_alarms,
            'feedback_count': feedback_count,
            'true_detections': total_detections - false_alarms,
            'anomaly_counts': anomaly_counts,
            'average_confidence': round(avg_confidence, 4)
        })

@method_decorator(csrf_exempt, name='dispatch')
class LiveSessionViewSet(viewsets.ModelViewSet):
    serializer_class = LiveSessionSerializer
    permission_classes = []  # No authentication required
    
    def get_queryset(self):
        return LiveSession.objects.all()
    
    @action(detail=False, methods=['post'])
    def start(self, request):
        session_id = str(uuid.uuid4())
        session = LiveSession.objects.create(
            session_id=session_id,
            is_active=True
        )
        return Response({'session_id': session_id, 'message': 'Live session started'})
    
    @action(detail=True, methods=['post'])
    def stop(self, request, pk=None):
        session = self.get_object()
        session.is_active = False
        session.save()
        return Response({'message': 'Live session stopped'})
        
    @action(detail=False, methods=['post'], url_path='process-frame')
    def process_frame(self, request):
        """
        Process a video frame for anomaly detection
        """
        try:
            # Get frame data from request
            frame_data = request.data.get('frame')
            session_id = request.data.get('session_id')
                
            if not frame_data or not session_id:
                return Response({
                    'error': 'Missing frame data or session ID'
                }, status=status.HTTP_400_BAD_REQUEST)
                
            # Get session
            try:
                session = LiveSession.objects.get(
                    session_id=session_id, 
                    is_active=True
                )
            except LiveSession.DoesNotExist:
                return Response({
                    'error': 'Invalid or inactive session'
                }, status=status.HTTP_400_BAD_REQUEST)
                
            # Decode base64 frame data
            try:
                header, encoded = frame_data.split(',', 1)
                frame_bytes = base64.b64decode(encoded)
            except Exception as e:
                return Response({
                    'error': 'Invalid frame data format'
                }, status=status.HTTP_400_BAD_REQUEST)
                
            # Convert to numpy array
            import numpy as np
            nparr = np.frombuffer(frame_bytes, np.uint8)
                
            # Decode image
            frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
                
            if frame is None:
                return Response({
                    'error': 'Could not decode frame'
                }, status=status.HTTP_400_BAD_REQUEST)
                
            # Process frame with YOLOv8 for object detection and pose estimation
            yolo_detector = YOLODetector(model_size='n', confidence_threshold=0.5)
            yolo_results = yolo_detector.detect_objects(frame)
            
            # Get pose-aware detections for better anomaly classification
            pose_results = yolo_detector.detect_poses_and_activities(frame)
            # Use pose results if available, otherwise fall back to regular object detection
            fusion_input_detections = pose_results if pose_results else yolo_results
            
            # Draw detections on frame for saving to database
            annotated_frame = yolo_detector.draw_detections(frame, yolo_results)
            
            # Process frame with Spatial Autoencoder for activity classification
            autoencoder = SpatialAutoencoder()
            is_anomaly, confidence, reconstructed_frame, activity_classification = autoencoder.predict_anomaly(frame)
            
            # NEW APPROACH: Use Fusion Logic to properly distinguish between normal and suspicious activities
            # Initialize fusion logic to combine spatial autoencoder and YOLO results
            from .ml_models.fusion_logic import FusionLogic
            fusion_logic = FusionLogic()
            
            # Prepare autoencoder result for fusion logic
            autoencoder_result = {
                'is_anomaly': is_anomaly,
                'confidence_score': confidence,
                'reconstruction_error': confidence  # Using confidence as proxy for reconstruction error
            }
            
            # Run fusion logic to determine if this is a real anomaly
            fusion_result = fusion_logic.is_real_anomaly(autoencoder_result, fusion_input_detections)
            
            # Use fusion result for anomaly type and description
            anomaly_type = fusion_result['anomaly_type']
            description = fusion_result['description']
            confidence = fusion_result['confidence']
            
            # Only save frame if fusion logic confirms it's a real anomaly
            detection_data = None
            if fusion_result['alert']:
                # Save annotated frame with YOLO bounding boxes
                import os
                from django.conf import settings
                import uuid
                
                # Create directory for live monitoring frames if it doesn't exist
                live_frames_dir = os.path.join(settings.MEDIA_ROOT, 'live_monitoring_frames')
                os.makedirs(live_frames_dir, exist_ok=True)
                
                # Generate unique filename
                frame_filename = f"live_frame_{uuid.uuid4().hex[:8]}_{int(timezone.now().timestamp())}.jpg"
                frame_path = os.path.join(live_frames_dir, frame_filename)
                
                # Save annotated frame
                cv2.imwrite(frame_path, annotated_frame)
                
                # Store relative path in database
                relative_frame_path = f"live_monitoring_frames/{frame_filename}"
                
                detection = Detection.objects.create(
                    video=None,  # Live monitoring, no video
                    source='live_monitoring',  # Mark as live monitoring detection
                    frame_path=relative_frame_path,
                    anomaly_type=anomaly_type,
                    confidence=confidence,
                    timestamp=timezone.now().timestamp(),
                    description=description,
                    is_false_alarm=False
                )
                    
                detection_data = {
                    'id': str(detection.id),
                    'anomaly_type': anomaly_type,
                    'anomaly_type_display': dict(Detection.ANOMALY_TYPES)[anomaly_type],
                    'confidence': confidence,
                    'description': description,
                    'created_at': detection.created_at.isoformat()
                }
                    
                # Update session counter
                session.detected_anomalies += 1
                session.save()
                
                # Create notification for high-confidence detection
                try:
                    from .tasks import create_notification
                    create_notification(
                        user=None,  # For live sessions, user might not be authenticated
                        notification_type='detection',
                        title='Live Anomaly Detected',
                        message=f'High-confidence anomaly detected in live stream (Confidence: {confidence:.1%})',
                        link='/detection'
                    )
                except Exception as notify_error:
                    logger.error(f"Failed to create live detection notification: {str(notify_error)}")
                
            # Return response with YOLO detection info as well
            yolo_detection_info = {
                'objects_detected': len(yolo_results),
                'anomaly_type': anomaly_type,
                'confidence': confidence,
                'is_anomaly': anomaly_type != 'normal'
            }
            
            return Response({
                'anomaly_detected': anomaly_type != 'normal',
                'confidence': confidence,
                'detection': detection_data,
                'yolo_info': yolo_detection_info
            })
                
        except Exception as e:
            logger.error(f"Error processing frame: {str(e)}")
            return Response({
                'error': 'Internal server error'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['GET'])
@csrf_exempt
def dashboard_metrics(request):
    """
    Get dashboard metrics for current user
    """
    # For demo purposes without authentication, show all data
    
    # Video statistics
    total_videos = Video.objects.all().count()
    processing_videos = Video.objects.filter(status__in=['uploaded', 'extracting', 'analyzing']).count()
    completed_videos = Video.objects.filter(status='completed').count()
    failed_videos = Video.objects.filter(status='failed').count()
    
    # Detection statistics
    total_detections = Detection.objects.all().count()
    false_alarms = Detection.objects.filter(is_false_alarm=True).count()
    feedback_count = Detection.objects.extra(where=["feedback IS NOT NULL AND feedback != ''"]).count()
    true_detections = total_detections - false_alarms
    
    # Recent activity (last 7 days)
    seven_days_ago = timezone.now() - timedelta(days=7)
    recent_videos = Video.objects.filter(upload_time__gte=seven_days_ago).count()
    recent_detections = Detection.objects.filter(created_at__gte=seven_days_ago).count()
    
    # Detection breakdown by type
    detection_by_type = {}
    for anomaly_type, display_name in Detection.ANOMALY_TYPES:
        count = Detection.objects.filter(
            anomaly_type=anomaly_type,
            is_false_alarm=False
        ).count()
        if count > 0:
            detection_by_type[anomaly_type] = {
                'count': count,
                'label': display_name
            }
    
    # Recent videos
    recent_video_list = Video.objects.all().order_by('-upload_time')[:5]
    recent_videos_data = VideoSerializer(recent_video_list, many=True).data
    
    # Recent detections
    recent_detection_list = Detection.objects.all().order_by('-created_at')[:5]
    recent_detections_data = DetectionSerializer(recent_detection_list, many=True).data
    
    # Average confidence
    avg_confidence = Detection.objects.filter(
        is_false_alarm=False
    ).aggregate(models.Avg('confidence'))['confidence__avg'] or 0
    
    return Response({
        'videos': {
            'total': total_videos,
            'processing': processing_videos,
            'completed': completed_videos,
            'failed': failed_videos,
            'recent': recent_videos
        },
        'detections': {
            'total': total_detections,
            'true_detections': true_detections,
            'false_alarms': false_alarms,
            'feedback_count': feedback_count,
            'recent': recent_detections,
            'average_confidence': round(avg_confidence, 4),
            'by_type': detection_by_type
        },
        'recent_videos': recent_videos_data,
        'recent_detections': recent_detections_data
    })


@api_view(['POST'])
@csrf_exempt
def train_detection_model(request):
    """
    Train anomaly detection model using existing data
    """
    try:
        # Import here to avoid circular imports
        from .ml_models.model_trainer import train_anomaly_detection_model
        
        model_type = request.data.get('model_type', 'simple_classifier')
        
        # Train model
        result = train_anomaly_detection_model(model_type=model_type)
        
        return Response({
            'status': 'success',
            'message': result['message'],
            'model_info': result['model_info'],
            'evaluation': result['evaluation']
        }, status=status.HTTP_200_OK)
        
    except Exception as e:
        return Response({
            'status': 'error',
            'message': f'Failed to train model: {str(e)}'
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@method_decorator(csrf_exempt, name='dispatch')
class NotificationViewSet(viewsets.ModelViewSet):
    serializer_class = NotificationSerializer
    permission_classes = []
    
    def get_queryset(self):
        return Notification.objects.all()
    
    @action(detail=False, methods=['get'])
    def unread(self, request):
        unread = self.get_queryset().filter(is_read=False)
        serializer = self.get_serializer(unread, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['post'])
    def mark_read(self, request, pk=None):
        notification = self.get_object()
        notification.is_read = True
        notification.save()
        return Response({'status': 'marked as read'})
    
    @action(detail=False, methods=['post'])
    def mark_all_read(self, request):
        self.get_queryset().filter(is_read=False).update(is_read=True)
        return Response({'status': 'all marked as read'})
    
    @action(detail=False, methods=['delete'])
    def destroy_all(self, request):
        """
        Delete all notifications from the database
        """
        try:
            count = self.get_queryset().count()
            self.get_queryset().delete()
            return Response({
                'status': 'success',
                'message': f'Deleted {count} notifications',
                'deleted_count': count
            })
        except Exception as e:
            return Response({
                'status': 'error',
                'message': f'Failed to delete notifications: {str(e)}'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['GET'])
@csrf_exempt
def get_model_status(request):
    """
    Get status of trained models
    """
    try:
        from .ml_models.model_trainer import AnomalyDetectionTrainer
        
        trainer = AnomalyDetectionTrainer()
        models = trainer.get_trained_models()
        datasets = trainer.get_available_datasets()
        
        return Response({
            'models': models,
            'datasets': datasets
        }, status=status.HTTP_200_OK)
        
    except Exception as e:
        return Response({
            'status': 'error',
            'message': f'Failed to get model status: {str(e)}'
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


from django.http import HttpResponse
import csv
import json
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from openpyxl import Workbook


@api_view(['GET'])
@csrf_exempt
def export_detections(request):
    """Export detections in CSV, PDF, or JSON format"""
    export_format = request.GET.get('format', 'csv')
    
    detections = Detection.objects.all()
    
    # Apply filters if provided
    anomaly_type = request.GET.get('anomaly_type')
    if anomaly_type:
        detections = detections.filter(anomaly_type=anomaly_type)
    
    # Filter by specific detection ID if provided
    detection_id = request.GET.get('detection_id')
    if detection_id:
        detections = detections.filter(id=detection_id)
    
    if export_format == 'csv':
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="detections.csv"'
        
        writer = csv.writer(response)
        writer.writerow(['ID', 'Video', 'Anomaly Type', 'Confidence', 'Timestamp', 'Created At'])
        
        for det in detections:
            writer.writerow([
                str(det.id),
                det.video.title,
                det.get_anomaly_type_display(),
                f'{det.confidence:.2%}',
                f'{det.timestamp:.2f}s',
                det.created_at.strftime('%Y-%m-%d %H:%M:%S')
            ])
        
        return response


@api_view(['GET'])
def index(request):
    return Response({
        'message': 'IVSS Backend API',
        'version': '1.0',
        'endpoints': [
            '/api/videos/',
            '/api/detections/',
            '/api/live-sessions/'
        ],
        'models': {
            'primary': 'Spatial Autoencoder',
            'secondary': 'YOLOv8 for object detection/tracking'
        }
    })
    
    if export_format == 'json':
        serializer = DetectionSerializer(detections, many=True)
        response = HttpResponse(
            json.dumps(serializer.data, indent=2),
            content_type='application/json'
        )
        response['Content-Disposition'] = 'attachment; filename="detections.json"'
        return response
    
    elif export_format == 'pdf':
        response = HttpResponse(content_type='application/pdf')
        
        # If exporting a single detection, use a different filename
        if detection_id and detections.exists():
            det = detections.first()
            filename = f"detection_report_{det.id}.pdf"
        else:
            filename = "detections.pdf"
            
        response['Content-Disposition'] = f'attachment; filename="{filename}"'
        
        p = canvas.Canvas(response, pagesize=letter)
        width, height = letter
        
        # If we're exporting a single detection, show detailed info
        if detection_id and detections.exists():
            det = detections.first()
            
            # Title
            p.setFont("Helvetica-Bold", 18)
            p.drawString(100, 750, "IVSS Detection Report")
            
            # Detection details
            p.setFont("Helvetica-Bold", 14)
            p.drawString(100, 720, f"Anomaly Type: {det.get_anomaly_type_display()}")
            
            p.setFont("Helvetica", 12)
            p.drawString(100, 700, f"Confidence: {det.confidence:.1%}")
            p.drawString(100, 680, f"Timestamp: {det.timestamp:.1f}s")
            p.drawString(100, 660, f"Video: {det.video.title}")
            p.drawString(100, 640, f"Detected at: {det.created_at.strftime('%Y-%m-%d %H:%M:%S')}")
            
            # Description
            p.setFont("Helvetica-Bold", 12)
            p.drawString(100, 610, "Description:")
            p.setFont("Helvetica", 10)
            text_obj = p.beginText(100, 590)
            text_obj.setTextOrigin(100, 590)
            wrapped_text = det.description
            lines = []
            for i in range(0, len(wrapped_text), 80):
                lines.append(wrapped_text[i:i+80])
            for line in lines:
                text_obj.textLine(line)
            p.drawText(text_obj)
            
            # Try to add image if it exists
            try:
                if os.path.exists(det.frame_path):
                    # Scale image to fit on page
                    p.drawInlineImage(det.frame_path, 100, 300, width=400, height=225)
            except Exception as e:
                pass  # Skip image if there's an error
        else:
            # Multiple detections export (existing functionality)
            p.setFont("Helvetica-Bold", 16)
            p.drawString(100, 750, "IVSS Detection Report")
            
            y = 700
            p.setFont("Helvetica", 10)
            for det in detections[:50]:  # Limit to 50 for PDF
                text = f"{det.get_anomaly_type_display()} - {det.confidence:.1%} @ {det.timestamp:.1f}s"
                p.drawString(100, y, text)
                y -= 20
                if y < 100:
                    p.showPage()
                    y = 750
        
        p.save()
        return response

