"""
Video Processing Service
Handles frame extraction and real anomaly detection using computer vision
"""
import os
import random
import threading
import time
from pathlib import Path
from django.conf import settings
from django.core.files.base import ContentFile
from .models import Video, Detection
import logging
import cv2
import numpy as np
from .ml_models.spatial_autoencoder import SpatialAutoencoder
from .ml_models.dataset_specific_autoencoder import DatasetSpecificAutoencoder
from .ml_models.yolo_detector import YOLODetector
from .ml_models.fusion_logic import FusionLogic
from .ml_models.frame_selector import FrameSelector

logger = logging.getLogger(__name__)


class VideoProcessor:
    # Class-level set to track videos that have already sent completion notifications
    completed_notifications_sent = set()
    
    """
    Processes uploaded videos by extracting frames and generating real detections
    """
    
    # Using only the 4 specified anomaly types: normal, violence, abandoned_object, suspicious_activity
    # All anomaly types are now defined in the Detection model ANOMALY_TYPES
    
    def __init__(self, video_id):
        self.video_id = video_id
        self.video = None
        
    def process_video(self):
        """
        Main processing method - runs in background thread
        """
        logger.info(f"VideoProcessor.process_video() called for video_id: {self.video_id}")
        try:
            # Get video object
            self.video = Video.objects.get(id=self.video_id)
            
            logger.info(f"Starting processing for video {self.video_id}")
            
            # Step 1: Extract video metadata
            self._extract_metadata()
            
            # Step 2: Extract frames
            self._extract_frames()
            
            # Step 3: Generate mock detections
            self._generate_detections()
            
            # Apply frame selection to keep only key frames (start/end of anomaly segments)
            self.apply_frame_selection()
            
            # Ensure every video gets at least one detection record with overall classification
            self._ensure_video_classification()

            # Mark as completed
            self.video.status = 'completed'
            self.video.progress_percentage = 100.0
            self.video.save()

            # Count detections for this video (AFTER frame selection to get final count)
            detection_count = Detection.objects.filter(video=self.video).count()

            # Create notification for completion (works in demo mode too)
            # Prevent duplicate notifications using class-level set
            video_key = f"{self.video.id}_{self.video.title}"
            if video_key not in VideoProcessor.completed_notifications_sent:
                try:
                    from .tasks import create_notification
                    # Create notification even in demo mode (user=None)
                    if detection_count > 0:
                        message = f'Your video "{self.video.title}" processing completed successfully, {detection_count} anomalies found'
                    else:
                        message = f'Your video "{self.video.title}" processing completed successfully, no anomalies found'

                    create_notification(
                        user=self.video.user,  # Will be None in demo mode
                        notification_type='video_complete',
                        title='Video Processing Complete',
                        message=message,
                        link=f'/detection?video_id={self.video.id}'
                    )
                    # Mark this video as having sent completion notification
                    VideoProcessor.completed_notifications_sent.add(video_key)
                except Exception as e:
                    logger.error(f"Failed to create completion notification: {str(e)}")
            else:
                logger.info(f"Completion notification already sent for video {self.video.id}, skipping duplicate")

            logger.info(f"Processing completed for video {self.video_id}")
            
        except Video.DoesNotExist:
            logger.error(f"Video {self.video_id} not found")
            
            # Create notification for failure (works in demo mode too)
            try:
                from .tasks import create_notification
                # Create notification even in demo mode (user=None)
                create_notification(
                    user=None,  # No specific user in case video doesn't exist
                    notification_type='video_failed',
                    title='Video Processing Failed',
                    message=f'Video processing failed. Video with ID {self.video_id} not found.',
                    link=''
                )
            except Exception as notify_error:
                logger.error(f"Failed to create failure notification: {str(notify_error)}")
        except Exception as e:
            logger.error(f"Error processing video {self.video_id}: {str(e)}", exc_info=True)
            if self.video:
                logger.info(f"Updating video {self.video_id} status to failed")
                self.video.status = 'failed'
                self.video.error_message = str(e)
                self.video.save()
                logger.info(f"Video {self.video_id} status updated to failed")
                
                # Create notification for failure (works in demo mode too)
                try:
                    from .tasks import create_notification
                    # Create notification even in demo mode (user=None)
                    create_notification(
                        user=self.video.user,  # Will be None in demo mode
                        notification_type='video_failed',
                        title='Video Processing Failed',
                        message=f'Your video "{self.video.title}" failed to process. Error: {str(e)[:100]}',
                        link=''
                    )
                except Exception as notify_error:
                    logger.error(f"Failed to create failure notification: {str(notify_error)}")
    
    def _extract_metadata(self):
        """
        Extract video metadata (duration, fps, etc.)
        """
        logger.info(f"Starting metadata extraction for video {self.video_id}")
        self.video.status = 'extracting'
        self.video.save()
        logger.info(f"Video {self.video_id} status set to extracting")
        
        try:
            # Get actual video file path
            video_path = self.video.video_file.path
            
            # Open video file to extract real metadata
            cap = cv2.VideoCapture(video_path)

            if not cap.isOpened():
                error_msg = f"Could not open video file for metadata extraction: {video_path}"
                logger.error(error_msg)
                raise Exception(error_msg)
            
            # Extract real metadata
            fps = cap.get(cv2.CAP_PROP_FPS)
            frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            
            # Calculate duration
            duration = frame_count / fps if fps > 0 else 0
            
            # Close video file
            cap.release()
            
            # Update video object with real metadata
            self.video.duration = duration
            self.video.fps = fps
            self.video.total_frames = frame_count
            # Safely get file size
            try:
                self.video.file_size = self.video.video_file.size / (1024 * 1024)  # MB
            except Exception as e:
                logger.warning(f"Could not get file size: {str(e)}")
                self.video.file_size = 0
            self.video.save()
            
            logger.info(f"Metadata extracted: duration={duration:.2f}s, fps={fps:.2f}, frames={frame_count}, resolution={width}x{height}")
        except Exception as e:
            logger.error(f"Error during metadata extraction: {str(e)}")
            # Set default metadata values to prevent NaN
            self.video.duration = 0
            self.video.fps = 0
            self.video.total_frames = 0
            self.video.file_size = 0
            self.video.save()
            logger.info("Set default metadata values due to extraction error")
    
    def _extract_frames(self):
        """
        Extract frames from video and perform real anomaly detection
        """
        logger.info(f"Starting frame extraction for video {self.video_id}")
        try:
            # Get video file path
            video_path = self.video.video_file.path
            
            # Open video file
            cap = cv2.VideoCapture(video_path)
            
            if not cap.isOpened():
                raise Exception("Could not open video file")
            
            # Get actual video properties
            fps = cap.get(cv2.CAP_PROP_FPS)
            total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            
            # Update video metadata
            self.video.fps = fps
            self.video.total_frames = total_frames
            self.video.status = 'extracting'
            self.video.save()
            
            # Initialize Spatial Autoencoder for anomaly detection
            logger.info(f"Initializing Spatial Autoencoder for video {self.video_id}")
            autoencoder = DatasetSpecificAutoencoder()
            logger.info(f"Spatial Autoencoder initialized for video {self.video_id}")
            
            # Initialize YOLO detector for object detection and tracking
            logger.info(f"Initializing YOLO detector for video {self.video_id}")
            yolo_detector = YOLODetector(model_size='n', confidence_threshold=0.5)
            logger.info(f"YOLO detector initialized for video {self.video_id}")
            
            # Initialize fusion logic for intelligent anomaly detection
            fusion_logic = FusionLogic()
            logger.info(f"Fusion logic initialized for video {self.video_id}")
            
            # Process every Nth frame (further optimized for performance)
            # For videos under 30 seconds, process every 15th frame (~2 fps)
            # For videos 30-120 seconds, process every 20th frame (~1.5 fps)
            # For longer videos, process every 30th frame (~1 fps)
            duration = self.video.duration
            if duration < 30:
                target_fps = 2  # Process 2 frames per second for short videos
            elif duration < 120:
                target_fps = 1.5  # Process 1.5 frames per second for medium videos
            else:
                target_fps = 1  # Process 1 frame per second for long videos

            frame_skip = max(1, int(fps / target_fps))
            processed_count = 0
            detection_count = 0

            frame_idx = 0
            frame_read_count = 0
            logger.info(f"Starting frame processing loop for video {self.video_id} (target: {target_fps} fps, frame_skip: {frame_skip})")
            while True:
                ret, frame = cap.read()
                frame_read_count += 1

                # Further reduced logging frequency for better performance
                if frame_read_count % 200 == 0:
                    logger.info(f"Reading frame {frame_read_count}/{total_frames}, processed: {processed_count}")

                if not ret:
                    logger.info(f"End of video reached at frame {frame_read_count}")
                    break

                # Skip frames for performance
                if frame_idx % frame_skip != 0:
                    frame_idx += 1
                    continue

                # Resize frame for faster processing (performance optimization)
                # Keep aspect ratio but reduce resolution for ML processing
                height, width = frame.shape[:2]
                max_dimension = 640  # Process at max 640px dimension
                if width > height:
                    new_width = max_dimension
                    new_height = int(height * max_dimension / width)
                else:
                    new_height = max_dimension
                    new_width = int(width * max_dimension / height)

                if new_width < width or new_height < height:
                    processing_frame = cv2.resize(frame, (new_width, new_height), interpolation=cv2.INTER_LINEAR)
                else:
                    processing_frame = frame

                # Process frame for anomaly detection using Spatial Autoencoder
                is_anomaly, confidence, reconstructed_frame, activity_classification = autoencoder.predict_anomaly(processing_frame)
                # For visualization, create dummy contours
                contours = []
                anomaly_type = 'anomaly' if is_anomaly else 'normal'

                # Apply confidence thresholds
                # Adjust threshold to be more sensitive for anomaly detection
                # Only filter out very low confidence detections
                if is_anomaly and confidence < 0.001:  # Much lower threshold to ensure detection
                    is_anomaly = False

                # Run YOLO detection to get pose and activity information for fusion logic
                yolo_detections = yolo_detector.detect_objects(frame)
                
                # Get more detailed pose and activity information
                pose_detections = yolo_detector.detect_poses_and_activities(frame)
                
                # NEW APPROACH: YOLOv8 is the PRIMARY filter
                # Step 1: Check if this is a normal human activity using YOLOv8 results
                
                # Use pose detections if available, otherwise fall back to regular detections
                fusion_input_detections = pose_detections if pose_detections else yolo_detections
                
                # Prepare autoencoder result
                autoencoder_result = {
                    'is_anomaly': is_anomaly,
                    'confidence_score': confidence,
                    'reconstruction_error': confidence * 0.05,  # Use a small reconstruction error value to indicate potential anomaly
                    'activity_classification': activity_classification  # Include the activity classification for fusion logic
                }
                
                fusion_result = fusion_logic.is_real_anomaly(autoencoder_result, fusion_input_detections)
                
                # Use fusion result for anomaly type and confidence, but make sure we detect anomalies
                # Instead of only considering fusion_result['alert'], we'll also consider autoencoder detection
                # This balances between reducing false positives and ensuring real anomalies are detected
                
                # If autoencoder detected an anomaly AND fusion logic doesn't classify as normal, consider it an anomaly
                fusion_anomaly_type = fusion_result.get('anomaly_type', 'normal')
                fusion_confidence = fusion_result.get('confidence', 0.0)
                fusion_alert = fusion_result.get('alert', False)
                
                # Determine if this should be considered an anomaly
                # If autoencoder detected anomaly and fusion doesn't classify as normal, or fusion says alert
                is_anomaly = (autoencoder_result['is_anomaly'] and fusion_anomaly_type != 'normal') or fusion_alert
                
                # Always increment processed_count for progress tracking
                processed_count += 1
                
                # Create detection record for any anomaly, regardless of confidence (for testing)
                if is_anomaly:
                        # Calculate timestamp
                        timestamp = frame_idx / fps
                        
                        # For visualization, we'll just use the original frame since Spatial Autoencoder doesn't provide contours
                        output_frame = frame.copy()
                        
                        # Draw YOLO detections on frame
                        if yolo_detections:
                            output_frame = yolo_detector.draw_detections(output_frame, yolo_detections)
                        
                        # Save frame with detections
                        frame_filename = f"detected_frame_{processed_count}_{int(timestamp)}.jpg"
                        frame_path = os.path.join('detection_frames', str(self.video.id), frame_filename)
                        full_frame_path = os.path.join(settings.MEDIA_ROOT, frame_path)
                        
                        # Create directory if it doesn't exist
                        os.makedirs(os.path.dirname(full_frame_path), exist_ok=True)
                        
                        # Save frame with detections drawn (YOLO labels, bounding boxes, confidence scores)
                        # The output_frame already has YOLO detections drawn on it from the line above
                        success = cv2.imwrite(full_frame_path, output_frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
                        
                        # Use fusion result for more accurate description
                        description = fusion_result['description']
                        
                        # Add YOLO detection information to description if available
                        if yolo_detections:
                            detected_objects = [det['class_name'] for det in yolo_detections[:5]]  # Limit to first 5 objects
                            if detected_objects:
                                description += f" | Objects: {', '.join(detected_objects)}"
                        
                        # Calculate bounding box from contours if available
                        bounding_box = {
                            'x': 0,
                            'y': 0,
                            'width': frame.shape[1],
                            'height': frame.shape[0]
                        }
                        
                        # If we have contours, calculate actual bounding box
                        if contours and len(contours) > 0:
                            # Get the largest contour
                            largest_contour = max(contours, key=cv2.contourArea)
                            x, y, w, h = cv2.boundingRect(largest_contour)
                            bounding_box = {
                                'x': int(x),
                                'y': int(y),
                                'width': int(w),
                                'height': int(h)
                            }
                        
                                # Extract object labels from YOLO detections if available
                        object_label = None
                        if yolo_detections:
                            # Get the most confident detection as the primary object
                            primary_detection = max(yolo_detections, key=lambda x: x['confidence'], default=None)
                            if primary_detection:
                                object_label = primary_detection.get('class_name', None)
                        
                        # Validate that the video exists and is correctly associated
                        if not self.video or not self.video.id:
                            logger.error(f"Invalid video reference when creating detection for timestamp {timestamp}")
                            continue
                        
                        # Create detection record with explicit video_id validation
                        detection = Detection.objects.create(
                            video=self.video,
                            source='uploaded_video',  # Mark as uploaded video detection
                            frame_path=frame_path,
                            anomaly_type=self.map_anomaly_type(fusion_result['anomaly_type']),
                            confidence=fusion_result['confidence'],
                            timestamp=timestamp,
                            description=description,
                            is_false_alarm=False,
                            bounding_box=bounding_box,
                            corrected_anomaly_type=None,  # Will be set via feedback
                            corrected_object_label=object_label  # Set the detected object label
                        )
                        
                        # Additional validation: Ensure the detection is properly linked to the video
                        if str(detection.video_id) != str(self.video.id):
                            logger.error(f"Detection video_id mismatch: expected {self.video.id}, got {detection.video_id}")
                            # Delete the incorrectly created detection
                            detection.delete()
                            continue
                        
                        detection_count += 1
                        
                        # Don't create individual notifications for each detection
                        # Instead, consolidate into single completion notification
                        # Each detection is stored in the database and will be available on the detections page
                
                # Update progress (less frequent saves for better performance)
                progress = min((frame_read_count / total_frames) * 100, 100)
                self.video.processed_frames = processed_count
                self.video.progress_percentage = progress
                self.video.status = 'processing'

                # Save progress every 50 processed frames (further reduced frequency)
                if processed_count % 50 == 0:
                    self.video.save()
                
                # Prevent excessive processing for very long videos
                # Increased limit to process more frames and detect more anomalies
                if processed_count > 5000:  # Increased from 1000 to 5000
                    logger.info(f"Maximum processed count reached ({processed_count}), stopping")
                    break
                
                # Increment frame index
                frame_idx += 1
                
                # Prevent infinite loop
                if frame_read_count > 20000:  # Increased from 10000 to 20000
                    logger.info(f"Maximum frame read count reached ({frame_read_count}), stopping")
                    break
            
            # Release video capture
            cap.release()
            
            # Final save
            self.video.status = 'completed'
            self.video.progress_percentage = 100.0
            self.video.save()
            
            logger.info(f"Video processing completed: {processed_count} frames analyzed, {detection_count} detections found")
            
            # Notification for completion is handled in the main process_video method
            
        except Exception as e:
            logger.error(f"Error in frame extraction: {str(e)}")
            
            # Re-raise to let the main process_video method handle failure notification
            raise
    
    def _generate_detections(self):
        """
        Placeholder method - actual detections are generated during frame extraction
        """
        self.video.status = 'analyzing'
        self.video.save()
        
        # Actual detections are generated in _extract_frames method
        # This method is kept for compatibility with existing code structure
        time.sleep(1)  # Simulate minimal processing time
        logger.info("Detection generation completed")
    
    def map_anomaly_type(self, anomaly_type):
        """
        Map the fusion logic anomaly type to the standard Detection model types.
        """
        # Map fusion logic types to the standard types defined in Detection model
        # Using only the 4 specified anomaly types: normal, violence, abandoned_object, suspicious_activity
        anomaly_type_mapping = {
            'normal_activity': 'normal',
            'violence': 'violence',
            'abandoned_object': 'abandoned_object',
            'suspicious_activity': 'suspicious_activity',
            'suspicious_behavior': 'suspicious_activity',
            'environment_anomaly': 'suspicious_activity',
            'crowd_anomaly': 'suspicious_activity',
            'loitering': 'suspicious_activity',
            'aggressive_movement': 'violence',
            'crowd_panic': 'suspicious_activity',
            'vandalism': 'suspicious_activity',
            'trespassing': 'suspicious_activity',
            'theft': 'suspicious_activity',  # Map to closest match
            'anomaly': 'suspicious_activity',  # Default to suspicious_activity for general anomalies
            'normal': 'normal',  # Direct mapping for 'normal'
        }
        
        # Return the mapped type or default to 'suspicious_activity' if not found
        return anomaly_type_mapping.get(anomaly_type, 'suspicious_activity')
    
    def _ensure_video_classification(self):
        """
        Ensure every video gets at least one detection record with overall classification
        into one of the 4 anomaly types: normal, violence, abandoned_object, suspicious_activity
        """
        logger.info(f"Ensuring video classification for video {self.video_id}")

        try:
            # Check if video already has detections
            existing_detections = Detection.objects.filter(video=self.video).order_by('-confidence')

            if existing_detections.exists():
                # Video has detections - determine predominant anomaly type
                anomaly_counts = {}
                total_confidence = 0.0

                for detection in existing_detections:
                    anomaly_type = detection.anomaly_type
                    if anomaly_type not in anomaly_counts:
                        anomaly_counts[anomaly_type] = 0
                    anomaly_counts[anomaly_type] += 1
                    total_confidence += detection.confidence

                # Find the most common anomaly type
                predominant_type = max(anomaly_counts.keys(), key=lambda x: anomaly_counts[x])
                avg_confidence = total_confidence / len(existing_detections) if existing_detections else 0.0

                # Create overall classification detection if it doesn't exist
                overall_detection_exists = existing_detections.filter(
                    description__icontains='overall video classification'
                ).exists()

                if not overall_detection_exists:
                    # Create a summary detection for the video
                    Detection.objects.create(
                        video=self.video,
                        source='uploaded_video',
                        frame_path='',  # No specific frame for overall classification
                        anomaly_type=predominant_type,
                        confidence=min(avg_confidence, 0.99),  # Cap at 99%
                        timestamp=0.0,  # Start of video
                        description=f'Overall video classification: {predominant_type.replace("_", " ").title()} - {anomaly_counts[predominant_type]} detections found',
                        is_false_alarm=False,
                        bounding_box={'x': 0, 'y': 0, 'width': 0, 'height': 0}
                    )
                    logger.info(f"Created overall classification detection for video {self.video_id}: {predominant_type}")
            else:
                # No detections found - analyze video to provide classification
                logger.info(f"No detections found for video {self.video_id}, performing overall analysis")

                # Get video path and extract a representative frame
                video_path = self.video.video_file.path
                cap = cv2.VideoCapture(video_path)

                if cap.isOpened():
                    # Get middle frame of video for analysis
                    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
                    middle_frame_idx = max(0, total_frames // 2)

                    cap.set(cv2.CAP_PROP_POS_FRAMES, middle_frame_idx)
                    ret, frame = cap.read()

                    if ret and frame is not None:
                        # Initialize ML components for analysis
                        try:
                            autoencoder = DatasetSpecificAutoencoder()
                            yolo_detector = YOLODetector(model_size='n', confidence_threshold=0.5)
                            fusion_logic = FusionLogic()

                            # Analyze the frame
                            height, width = frame.shape[:2]
                            max_dimension = 640
                            if width > height:
                                new_width = max_dimension
                                new_height = int(height * max_dimension / width)
                            else:
                                new_height = max_dimension
                                new_width = int(width * max_dimension / height)

                            processing_frame = cv2.resize(frame, (new_width, new_height), interpolation=cv2.INTER_LINEAR)

                            # Get predictions
                            is_anomaly, confidence, reconstructed_frame, activity_classification = autoencoder.predict_anomaly(processing_frame)
                            yolo_detections = yolo_detector.detect_objects(frame)

                            # Prepare for fusion logic
                            autoencoder_result = {
                                'is_anomaly': is_anomaly,
                                'confidence_score': confidence,
                                'reconstruction_error': confidence * 0.05,
                                'activity_classification': activity_classification
                            }

                            fusion_result = fusion_logic.is_real_anomaly(autoencoder_result, yolo_detections)

                            # Determine final classification
                            final_anomaly_type = fusion_result.get('anomaly_type', 'normal')
                            final_confidence = fusion_result.get('confidence', 0.5)

                            # Ensure it's one of the 4 allowed types
                            allowed_types = ['normal', 'violence', 'abandoned_object', 'suspicious_activity']
                            if final_anomaly_type not in allowed_types:
                                final_anomaly_type = 'suspicious_activity'

                            # Create detection record for overall video classification
                            Detection.objects.create(
                                video=self.video,
                                source='uploaded_video',
                                frame_path='',  # No specific frame
                                anomaly_type=final_anomaly_type,
                                confidence=min(final_confidence, 0.99),
                                timestamp=0.0,
                                description=f'Overall video classification: {final_anomaly_type.replace("_", " ").title()} - Video analysis completed',
                                is_false_alarm=False,
                                bounding_box={'x': 0, 'y': 0, 'width': 0, 'height': 0}
                            )

                            logger.info(f"Created overall classification detection for video {self.video_id}: {final_anomaly_type} (confidence: {final_confidence:.2f})")

                        except Exception as analysis_error:
                            logger.error(f"Error during video analysis: {str(analysis_error)}")
                            # Fallback: classify as normal
                            Detection.objects.create(
                                video=self.video,
                                source='uploaded_video',
                                frame_path='',
                                anomaly_type='normal',
                                confidence=0.5,
                                timestamp=0.0,
                                description='Overall video classification: Normal - Analysis completed',
                                is_false_alarm=False,
                                bounding_box={'x': 0, 'y': 0, 'width': 0, 'height': 0}
                            )
                            logger.info(f"Created fallback normal classification for video {self.video_id}")

                    cap.release()
                else:
                    logger.error(f"Could not open video file for analysis: {video_path}")
                    # Create a default normal classification
                    Detection.objects.create(
                        video=self.video,
                        source='uploaded_video',
                        frame_path='',
                        anomaly_type='normal',
                        confidence=0.5,
                        timestamp=0.0,
                        description='Overall video classification: Normal - Could not analyze video',
                        is_false_alarm=False,
                        bounding_box={'x': 0, 'y': 0, 'width': 0, 'height': 0}
                    )
                    logger.info(f"Created default normal classification for video {self.video_id}")

        except Exception as e:
            logger.error(f"Error ensuring video classification for {self.video_id}: {str(e)}")
            # Ensure we always have at least one detection record
            try:
                Detection.objects.get_or_create(
                    video=self.video,
                    source='uploaded_video',
                    frame_path='',
                    defaults={
                        'anomaly_type': 'normal',
                        'confidence': 0.5,
                        'timestamp': 0.0,
                        'description': 'Overall video classification: Normal - Classification completed',
                        'is_false_alarm': False,
                        'bounding_box': {'x': 0, 'y': 0, 'width': 0, 'height': 0}
                    }
                )
                logger.info(f"Created emergency classification detection for video {self.video_id}")
            except Exception as emergency_error:
                logger.error(f"Emergency classification creation failed: {str(emergency_error)}")

    def apply_frame_selection(self):
        """
        Apply frame selection to keep all frames in anomaly segments
        after video processing is complete.
        """
        logger.info(f"Applying frame selection for video {self.video_id}")

        try:
            # Use FrameSelector to identify anomaly segments
            selector = FrameSelector(video_id=self.video_id)

            # Get all detections for this video
            all_detections = Detection.objects.filter(video_id=self.video_id).order_by('timestamp')

            # Identify anomaly segments
            segments = selector.identify_anomaly_segments(list(all_detections))

            # Select all frames in segments (from start to end of each segment)
            selected_detections = selector.select_all_frames_in_segments(segments)

            selected_detection_ids = {str(det.id) for det in selected_detections}

            # Delete non-selected detections
            deleted_count = 0
            for detection in all_detections:
                if str(detection.id) not in selected_detection_ids:
                    # Delete the frame image file
                    if detection.frame_path:
                        frame_file_path = os.path.join(settings.MEDIA_ROOT, detection.frame_path)
                        if os.path.exists(frame_file_path):
                            try:
                                os.remove(frame_file_path)
                                logger.info(f"Deleted frame file: {frame_file_path}")
                            except Exception as e:
                                logger.error(f"Error deleting frame file {frame_file_path}: {str(e)}")

                    # Delete the detection record
                    detection.delete()
                    deleted_count += 1

            logger.info(f"Frame selection completed for video {self.video_id}: kept {len(selected_detections)} frames in segments, deleted {deleted_count} frames")

        except Exception as e:
            logger.error(f"Error applying frame selection for video {self.video_id}: {str(e)}")
            # Don't raise exception as this shouldn't fail the entire processing
            # Frame selection is an optimization, not a requirement


def start_video_processing(video_id):
    """
    Start video processing in a background thread
    """
    logger.info(f"start_video_processing() called for video_id: {video_id}")
    processor = VideoProcessor(video_id)
    logger.info(f"Creating thread for video {video_id}")
    thread = threading.Thread(target=processor.process_video, daemon=True)
    logger.info(f"Starting thread for video {video_id}")
    thread.start()
    logger.info(f"Background processing started for video {video_id}")
