import json
import base64
import cv2
import numpy as np
import os
import asyncio
from channels.generic.websocket import AsyncWebsocketConsumer
# Spatial Autoencoder is used for anomaly detection
from .ml_models.spatial_autoencoder import SpatialAutoencoder
from .ml_models.dataset_specific_autoencoder import DatasetSpecificAutoencoder
from django.conf import settings
# from .models import Detection
import logging
from datetime import datetime
from .ml_models.yolo_detector import YOLODetector
from .ml_models.fusion_logic import FusionLogic
from asgiref.sync import sync_to_async
from threading import Thread, Lock
from queue import Queue, Empty
import time

logger = logging.getLogger(__name__)

class LiveStreamConsumer(AsyncWebsocketConsumer):
    """
    WebSocket consumer for handling live video streams with deep learning-based anomaly detection
    """    
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.session_id = None
        self.stream_active = False
        self.frame_count = 0
        self.processing_queue = None
        self.processing_thread = None
        self.yolo_processing_thread = None  # New thread specifically for YOLO processing
        self.should_stop_processing = False
        self.frame_processing_lock = Lock()
        self.yolo_result_cache = None  # Cache for the latest YOLO results
        self.yolo_result_lock = Lock()  # Lock for accessing the YOLO results
        self.last_frame_sent_time = 0  # Track when the last frame was sent
        
        # Initialize ML components with lightweight settings
        self.autoencoder = DatasetSpecificAutoencoder()
        # Use smaller YOLO model for faster processing
        self.yolo_detector = YOLODetector(model_size='n', confidence_threshold=0.7)  # Increased confidence to reduce false positives
        self.fusion_logic = FusionLogic()
    
    async def connect(self):
        """
        Handle new WebSocket connection
        """
        # Accept all connections (no authentication required)
        await self.accept()
        self.session_id = None
        self.stream_active = False
        self.processing_queue = Queue(maxsize=10)  # Larger queue to handle high FPS
        
        # Add this channel to the live monitoring group for live monitoring notifications
        await self.channel_layer.group_add("live_monitoring", self.channel_name)
        
        logger.info(f"Live stream connection established")
    
    async def disconnect(self, close_code):
        """
        Handle WebSocket disconnection
        """
        self.stream_active = False
        self.should_stop_processing = True
        
        # Remove this channel from the live monitoring group
        await self.channel_layer.group_discard("live_monitoring", self.channel_name)
        
        # Wait for processing threads to finish
        if self.processing_thread:
            self.processing_thread.join(timeout=1.0)  # Shorter timeout
        if self.yolo_processing_thread:
            self.yolo_processing_thread.join(timeout=1.0)
    
    async def receive(self, text_data=None, bytes_data=None):
        """
        Handle incoming WebSocket messages
        """
        try:
            # Handle text data (JSON commands or base64 frame data)
            if text_data:
                # Try to parse as JSON first
                try:
                    data = json.loads(text_data)
                    
                    if data['type'] == 'start_stream':
                        await self.start_stream(data)
                    elif data['type'] == 'stop_stream':
                        await self.stop_stream(data)
                except json.JSONDecodeError:
                    # If it's not JSON, treat as base64 frame data
                    await self.process_frame(text_data)
            # Handle bytes data (binary frame data)
            elif bytes_data:
                await self.process_frame(bytes_data)
        except Exception as e:
            logger.error(f"Error in receive: {e}")
            await self.send(text_data=json.dumps({
                'type': 'error',
                'message': str(e)
            }))
    
    async def notification_message(self, event):
        """
        Handle notification messages and forward them to the client
        """
        # Forward notification to the client
        await self.send(text_data=json.dumps({
            'type': 'notification',
            'notification': event['notification']
        }))
    
    async def start_stream(self, data):
        """
        Start live streaming session with maximum optimization for 30 FPS
        """
        self.session_id = data.get('session_id', 'default')
        self.stream_active = True
        
        # Start background processing threads
        self.should_stop_processing = False
        self.processing_thread = Thread(target=self._processing_worker, daemon=True)
        self.yolo_processing_thread = Thread(target=self._yolo_processing_worker, daemon=True)
        self.processing_thread.start()
        self.yolo_processing_thread.start()
        
        # Send notification for live monitoring start
        try:
            from .tasks import create_live_monitoring_notification
            create_live_monitoring_notification(
                title='Live Monitoring Started',
                message='Live monitoring session started successfully',
                notification_type='info'
            )
        except Exception as notify_error:
            logger.error(f"Failed to create start monitoring notification: {str(notify_error)}")
        
        # Send acknowledgment
        await self.send(text_data=json.dumps({
            'type': 'stream_started',
            'session_id': self.session_id,
            'message': 'Live stream started successfully'
        }))
        
        logger.info(f"Stream started for session {self.session_id}")
    
    async def stop_stream(self, data):
        """
        Stop live streaming session
        """
        self.stream_active = False
        self.should_stop_processing = True
        
        # Send notification for live monitoring stop
        try:
            from .tasks import create_live_monitoring_notification
            create_live_monitoring_notification(
                title='Live Monitoring Stopped',
                message='Live monitoring session stopped successfully',
                notification_type='info'
            )
        except Exception as notify_error:
            logger.error(f"Failed to create stop monitoring notification: {str(notify_error)}")
        
        # Send acknowledgment
        await self.send(text_data=json.dumps({
            'type': 'stream_stopped',
            'message': 'Live stream stopped successfully'
        }))
        
        logger.info("Stream stopped")
    
    async def process_frame(self, frame_data):
        """
        Process incoming video frame with enhanced deep learning detection
        """
        if not self.stream_active:
            return
        
        try:
            # If frame_data is already a string, it's base64 encoded
            if isinstance(frame_data, str):
                # Check if it's a valid base64 string
                try:
                    # Try to decode base64 image data
                    image_data = base64.b64decode(frame_data)
                except Exception as e:
                    logger.error(f"Base64 decode error: {e}")
                    return
            else:
                # If it's bytes, use directly
                image_data = frame_data
            
            # Convert to numpy array
            nparr = np.frombuffer(image_data, np.uint8)
            
            # Decode image
            frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)            
            if frame is not None:
                self.frame_count += 1
                
                # Add frame to processing queue if there's space - handle high FPS
                if self.processing_queue and not self.processing_queue.full():
                    try:
                        # Always add frames to the queue for display, but only process YOLO on selected frames
                        self.processing_queue.put_nowait({
                            'frame': frame,  # Use original frame for display
                            'frame_count': self.frame_count,
                            'timestamp': time.time()
                        })
                    except:
                        # Queue is full, skip this frame
                        pass
                
                # Send frame acknowledgment every 10 frames to reduce network traffic
                if self.frame_count % 10 == 0:
                    await self.send(text_data=json.dumps({
                        'type': 'frame_processed',
                        'frame_number': self.frame_count
                    }))
                
        except Exception as e:
            logger.error(f"Error processing frame: {e}")
            await self.send(text_data=json.dumps({
                'type': 'error',
                'message': f"Error processing frame: {str(e)}"
            }))
    
    def _processing_worker(self):
        """
        Background worker thread for processing frames with maximum efficiency
        This thread handles sending frames to the client with YOLO annotations
        """
        while not self.should_stop_processing and self.stream_active:
            try:
                # Get frame from queue with timeout
                try:
                    frame_data = self.processing_queue.get(timeout=0.1)  # Very short timeout
                    self._process_frame_for_display(frame_data)
                    self.processing_queue.task_done()
                except Empty:
                    # Queue is empty, continue loop
                    continue
            except Exception as e:
                logger.error(f"Error in processing worker: {e}")
                time.sleep(0.001)  # Very brief pause to prevent busy waiting
    
    def _yolo_processing_worker(self):
        """
        Background worker thread specifically for YOLO processing
        This thread runs YOLO inference separately to avoid blocking the video stream
        """
        while not self.should_stop_processing and self.stream_active:
            try:
                # Check if there are frames in the queue to process for YOLO
                if not self.processing_queue.empty():
                    try:
                        # Get the latest frame for YOLO processing (non-blocking)
                        frame_data = self.processing_queue.queue[0]  # Peek at the first item
                        if frame_data:
                            original_frame = frame_data['frame']
                            
                            # Resize frame for faster YOLO processing
                            height, width = original_frame.shape[:2]
                            max_dimension = 224  # Smaller for faster processing
                            if width > height:
                                new_width = max_dimension
                                new_height = int(height * max_dimension / width)
                            else:
                                new_height = max_dimension
                                new_width = int(width * max_dimension / height)
                            
                            if new_width < width or new_height < height:
                                small_frame = cv2.resize(original_frame, (new_width, new_height), interpolation=cv2.INTER_LINEAR)
                            else:
                                small_frame = original_frame
                            
                            # Run YOLO detection on the smaller frame
                            yolo_detections = self.yolo_detector.detect_objects(small_frame)
                            
                            # Update the YOLO result cache with thread safety
                            with self.yolo_result_lock:
                                self.yolo_result_cache = yolo_detections
                                
                    except Exception as e:
                        logger.error(f"Error in YOLO processing: {e}")
                
                # Sleep briefly to prevent busy waiting and allow other threads to run
                time.sleep(0.03)  # ~30 FPS for YOLO processing
                
            except Exception as e:
                logger.error(f"Error in YOLO processing worker: {e}")
                time.sleep(0.01)
    
    def _process_frame_for_display(self, frame_data):
        """
        Process frame specifically for display with YOLO annotations
        """
        try:
            original_frame = frame_data['frame']
            frame_count = frame_data['frame_count']
            
            # Get the latest YOLO results with thread safety
            current_yolo_results = None
            with self.yolo_result_lock:
                if self.yolo_result_cache is not None:
                    current_yolo_results = self.yolo_result_cache.copy()  # Make a copy to avoid race conditions
            
            # Draw YOLO detections on the original frame if we have results
            if current_yolo_results:
                annotated_frame = self.yolo_detector.draw_detections(original_frame, current_yolo_results)
            else:
                # If no YOLO results yet, just send the original frame
                annotated_frame = original_frame
            
            # Send annotated frame to client for real-time display
            # Throttle the frame sending to prevent overwhelming the network
            current_time = time.time()
            if current_time - self.last_frame_sent_time >= 0.03:  # ~30 FPS
                self.last_frame_sent_time = current_time
                self._send_frame_to_client(annotated_frame, frame_count)
            
            # Process frame for anomaly detection every 15 frames for maximum performance
            if frame_count % 15 == 0:
                # Resize frame for anomaly detection
                height, width = original_frame.shape[:2]
                max_dimension = 224  # Smaller for faster processing
                if width > height:
                    new_width = max_dimension
                    new_height = int(height * max_dimension / width)
                else:
                    new_height = max_dimension
                    new_width = int(width * max_dimension / height)
                
                if new_width < width or new_height < height:
                    small_frame = cv2.resize(original_frame, (new_width, new_height), interpolation=cv2.INTER_LINEAR)
                else:
                    small_frame = original_frame
                
                # Use Dataset-Specific Autoencoder for anomaly detection
                is_anomaly, confidence, reconstructed_frame, activity_classification = self.autoencoder.predict_anomaly(small_frame)
                
                # NEW APPROACH: YOLOv8 is the PRIMARY filter
                # Use pose-aware detections for fusion logic
                pose_detections = self.yolo_detector.detect_poses_and_activities(small_frame)
                fusion_input_detections = pose_detections if pose_detections else current_yolo_results if current_yolo_results else []
                
                # Prepare autoencoder result
                autoencoder_result = {
                    'is_anomaly': is_anomaly,
                    'confidence_score': confidence,
                    'reconstruction_error': confidence  # Using confidence as proxy for reconstruction error
                }
                
                # Run fusion logic to determine if this is a real anomaly
                fusion_result = self.fusion_logic.is_real_anomaly(autoencoder_result, fusion_input_detections)
                
                # Only save detection to database if it's an alert
                if fusion_result['alert']:
                    # Create detection record in database
                    from .models import Detection
                    
                    timestamp = datetime.now().timestamp()
                    frame_filename = f"live_detected_{int(timestamp)}_{frame_count}.jpg"
                    frame_path = os.path.join('detection_frames', 'live', frame_filename)
                    full_frame_path = os.path.join(settings.MEDIA_ROOT, frame_path)
                    
                    # Create directory if it doesn't exist
                    os.makedirs(os.path.dirname(full_frame_path), exist_ok=True)
                    
                    # Save frame with bounding boxes
                    success = cv2.imwrite(full_frame_path, annotated_frame)
                    
                    # Calculate bounding box
                    bounding_box = {
                        'x': 0,
                        'y': 0,
                        'width': original_frame.shape[1],
                        'height': original_frame.shape[0]
                    }
                    
                    # Create detection record in database
                    detection = Detection.objects.create(
                        video=None,  # Live monitoring, no video
                        source='live_monitoring',  # Mark as live monitoring detection
                        frame_path=frame_path,
                        anomaly_type=fusion_result['anomaly_type'],
                        confidence=confidence,
                        timestamp=timestamp,
                        description=fusion_result['description'],
                        is_false_alarm=False,
                        bounding_box=bounding_box
                    )
                    
                    # Send instant notification for live detection
                    try:
                        from .tasks import create_notification
                        # Create notification for live detection
                        detection_time = datetime.fromtimestamp(timestamp).strftime('%H:%M')
                        notification_message = f'Live Monitoring Alert: {fusion_result["anomaly_type"].capitalize()} detected at {detection_time}'
                        
                        # Use database_sync_to_async for notification creation
                        sync_to_async(create_notification)(
                            user=None,  # Demo mode
                            notification_type='detection',
                            title='Live Detection Alert',
                            message=notification_message,
                            link=f'/detection?highlight={detection.id}'
                        )
                    except Exception as notify_error:
                        logger.error(f"Failed to create live detection notification: {str(notify_error)}")
                    
                    # Send detection alert with annotated frame to client
                    # Use the annotated frame with YOLO detections for the alert
                    _, buffer = cv2.imencode('.jpg', annotated_frame, [cv2.IMWRITE_JPEG_QUALITY, 70])
                    frame_with_detections = base64.b64encode(buffer).decode('utf-8')
                    
                    # Create async function to send detection alert
                    async def send_detection_alert():
                        await self.send(text_data=json.dumps({
                            'type': 'detection_alert',
                            'confidence': float(fusion_result['confidence']),
                            'frame_with_detections': frame_with_detections,
                            'timestamp': timestamp,
                            'detection_id': str(detection.id),
                            'anomaly_type': fusion_result['anomaly_type'],
                            'description': fusion_result['description']
                        }))
                        logger.info(f"🚨 {fusion_result['anomaly_type']} detected with confidence: {fusion_result['confidence']:.2f} - {fusion_result['description']}")
                    
                    # Run the async function
                    asyncio.create_task(send_detection_alert())
                    
        except Exception as e:
            logger.error(f"Error in frame display processing: {e}")
    
    def _send_frame_to_client(self, annotated_frame, frame_count):
        """
        Send annotated frame to client via async call with maximum optimization
        """
        try:
            # Resize original frame just for transmission to reduce bandwidth
            height, width = annotated_frame.shape[:2]
            display_max_dimension = 480  # Reasonable size for display
            if width > height:
                new_width = display_max_dimension
                new_height = int(height * display_max_dimension / width)
            else:
                new_height = display_max_dimension
                new_width = int(width * display_max_dimension / height)
            
            # Resize for transmission
            display_frame = cv2.resize(annotated_frame, (new_width, new_height), interpolation=cv2.INTER_LINEAR)
            
            # Convert to base64 for transmission with very low quality for speed
            _, buffer = cv2.imencode('.jpg', display_frame, [cv2.IMWRITE_JPEG_QUALITY, 25])  # Low quality for speed
            frame_with_detections = base64.b64encode(buffer).decode('utf-8')
            
            # Create async function to send via WebSocket
            async def send_frame():
                try:
                    await self.send(text_data=json.dumps({
                        'type': 'frame_with_detections',
                        'frame_with_detections': frame_with_detections,
                        'frame_number': frame_count
                    }))
                    logger.debug(f"Sent frame with detections to client, frame {frame_count}, size: {len(frame_with_detections)}")
                except Exception as e:
                    logger.error(f"Error sending frame via WebSocket: {e}")
            
            # Run the async function
            asyncio.create_task(send_frame())
        except Exception as e:
            logger.error(f"Error preparing frame for client: {e}")

# For simplicity, we'll also create a simple HTTP-based streaming solution
class SimpleLiveStreamConsumer:
    """
    Simplified live stream handler for HTTP-based streaming with deep learning detection
    """    
    def __init__(self):
# Use Dataset-Specific Autoencoder for anomaly detection
        self.autoencoder = DatasetSpecificAutoencoder()
        self.cap = None
    
    def classify_anomaly_type_simple(self, frame, confidence):
        """
        Simple classification based on frame characteristics
        """
        import cv2
        import numpy as np
        
        # Convert to HSV for color analysis
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        
        # Analyze color distribution
        hue_mean = np.mean(hsv[:,:,0])
        saturation_mean = np.mean(hsv[:,:,1])
        value_mean = np.mean(hsv[:,:,2])
        
        # Analyze edge density
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        edges = cv2.Canny(gray, 50, 150)
        edge_density = np.sum(edges > 0) / (edges.shape[0] * edges.shape[1])
        
        # Classify based on characteristics using only the 4 specified anomaly types
        if edge_density > 0.3:  # High activity
            return 'suspicious_activity'
        elif saturation_mean > 100:  # High color saturation
            return 'suspicious_activity'
        elif value_mean < 50:  # Dark scene
            return 'suspicious_activity'
        else:
            return 'normal'
    
    def get_anomaly_description(self, anomaly_type):
        """
        Get description for anomaly type
        """
        descriptions = {
            'normal': 'Normal activity',
            'violence': 'Violence or fighting detected',
            'abandoned_object': 'Abandoned object detected',
            'suspicious_activity': 'Suspicious activity detected'
        }
        return descriptions.get(anomaly_type, 'Unknown anomaly')
    
    def start_camera(self):
        """
        Start camera capture
        """
        try:
            self.cap = cv2.VideoCapture(0)
            return self.cap.isOpened()
        except Exception as e:
            logger.error(f"Error starting camera: {e}")
            return False
    
    def stop_camera(self):
        """
        Stop camera capture
        """
        if self.cap:
            self.cap.release()
            self.cap = None
    
    def get_frame(self):
        """
        Capture and process a frame with deep learning detection
        """
        if not self.cap:
            return None, False, 0, None, None
        
        ret, frame = self.cap.read()
        if not ret:
            return None, False, 0, None, None
        
        # Process frame for anomaly detection using Dataset-Specific Autoencoder
        is_anomaly, confidence, reconstructed_frame, activity_classification = self.autoencoder.predict_anomaly(frame)
        # For visualization, create dummy contours
        contours = []
        anomaly_type = 'suspicious_activity' if is_anomaly else 'normal'
        
        # Encode frame as JPEG
        _, buffer = cv2.imencode('.jpg', frame)
        frame_bytes = buffer.tobytes()
        
        if is_anomaly and confidence >= 0.80:
            # Classify the specific type of anomaly
            anomaly_type = self.classify_anomaly_type_simple(frame, confidence)
            description = self.get_anomaly_description(anomaly_type)
        else:
            anomaly_type = 'normal'
            description = 'Normal activity'
        
        return frame_bytes, is_anomaly, confidence, anomaly_type, description