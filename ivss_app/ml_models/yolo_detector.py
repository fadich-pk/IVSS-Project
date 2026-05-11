"""
YOLOv8 Object Detection and Tracking Module (Secondary Model)

This module provides the YOLODetector class for object detection and tracking using YOLOv8.

This is the SECONDARY model in the two-model approach:
- Spatial Autoencoder (Primary model) - decides if frame is abnormal
- YOLOv8 (Secondary model) - checks what objects are in suspicious frames

How Models Work Together:
Step 2 - Second Filter (YOLOv8):
- YOLOv8 analyzes ONLY the high-score frames from Step 1
- Identifies objects: person, bag, car, weapon, etc.
- Checks if objects match known suspicious patterns

Step 3 - Final Decision:
- BOTH models must agree for alert:
  - Spatial Autoencoder: "This frame is suspicious" (score ≥ 85%)
  - YOLOv8: "This contains suspicious objects/pattern"
  - If only one model says suspicious → NO alert (false positive)
  - If both agree → Trigger alert and save frame
"""

import cv2
import numpy as np
import logging
from ultralytics import YOLO
from django.conf import settings
import os

logger = logging.getLogger(__name__)

class YOLODetector:
    """
    YOLOv8-based object detector for the IVSS system
    """
    
    def __init__(self, model_size='n', confidence_threshold=0.5):
        """
        Initialize the YOLO detector
        
        Args:
            model_size (str): Model size ('n', 's', 'm', 'l', 'x') for yolov8n.pt, yolov8s.pt, etc.
            confidence_threshold (float): Minimum confidence threshold for detections
        """
        self.confidence_threshold = confidence_threshold
        self.model_size = model_size
        self.model_path = f'yolov8{model_size}.pt'
        
        # Load the YOLO object detection model
        try:
            self.model = YOLO(self.model_path)
            logger.info(f"Successfully loaded YOLOv8 {model_size} model")
            
            # Load pose estimation model for activity recognition
            try:
                self.pose_model = YOLO(f'yolov8{model_size}-pose.pt')
                logger.info(f"Successfully loaded YOLOv8 {model_size}-pose model for pose estimation")
                self.has_pose_model = True
            except Exception as pe:
                logger.warning(f"Pose estimation model not available: {pe}")
                logger.info("Pose estimation will be simulated using bounding box analysis")
                self.has_pose_model = False
                
        except Exception as e:
            logger.error(f"Failed to load YOLOv8 model: {e}")
            self.model = None
            self.has_pose_model = False
            self.pose_model = None
    
    def detect_objects(self, frame):
        """
        Detect objects in a frame using YOLOv8
        
        Args:
            frame (np.ndarray): Input frame
            
        Returns:
            list: List of detections with bounding boxes, class IDs, and confidence scores
        """
        if self.model is None:
            logger.warning("YOLO model not available")
            return []
        
        try:
            # Run inference
            results = self.model(frame, conf=self.confidence_threshold)
            
            # Extract detections
            detections = []
            for result in results:
                boxes = result.boxes
                if boxes is not None:
                    for box in boxes:
                        # Extract box coordinates
                        xyxy = box.xyxy[0].cpu().numpy()
                        confidence = float(box.conf[0].cpu())
                        class_id = int(box.cls[0].cpu())
                        
                        detection = {
                            'bbox': xyxy.tolist(),  # [x1, y1, x2, y2]
                            'confidence': confidence,
                            'class_id': class_id,
                            'class_name': self.model.names[class_id]
                        }
                        detections.append(detection)
            
            return detections
            
        except Exception as e:
            logger.error(f"Error during YOLO detection: {e}")
            return []
    
    def track_objects(self, frame):
        """
        Track objects in a frame using YOLOv8 tracking
        
        Args:
            frame (np.ndarray): Input frame
            
        Returns:
            list: List of tracked objects with bounding boxes, class IDs, confidence scores, and track IDs
        """
        if self.model is None:
            logger.warning("YOLO model not available")
            return []
        
        try:
            # Run tracking inference
            results = self.model.track(frame, persist=True, conf=self.confidence_threshold)
            
            # Extract tracked objects
            tracks = []
            for result in results:
                boxes = result.boxes
                if boxes is not None:
                    for box in boxes:
                        # Extract box coordinates
                        xyxy = box.xyxy[0].cpu().numpy()
                        confidence = float(box.conf[0].cpu())
                        class_id = int(box.cls[0].cpu())
                        
                        # Extract track ID if available
                        track_id = None
                        if box.id is not None:
                            track_id = int(box.id[0].cpu())
                        
                        track = {
                            'bbox': xyxy.tolist(),  # [x1, y1, x2, y2]
                            'confidence': confidence,
                            'class_id': class_id,
                            'class_name': self.model.names[class_id],
                            'track_id': track_id
                        }
                        tracks.append(track)
            
            return tracks
            
        except Exception as e:
            logger.error(f"Error during YOLO tracking: {e}")
            return []
    
    def draw_detections(self, frame, detections, show_track_ids=False):
        """
        Draw detection boxes on frame
            
        Args:
            frame (np.ndarray): Input frame
            detections (list): List of detections from detect_objects or track_objects
            show_track_ids (bool): Whether to display track IDs
            
        Returns:
            np.ndarray: Frame with drawn detections
        """
        output_frame = frame.copy()
            
        # Color palette for different classes
        colors = [
            (255, 0, 0),    # Blue
            (0, 255, 0),    # Green
            (0, 0, 255),    # Red
            (255, 255, 0),  # Cyan
            (255, 0, 255),  # Magenta
            (0, 255, 255),  # Yellow
        ]
            
        for detection in detections:
            # Get bounding box coordinates
            x1, y1, x2, y2 = map(int, detection['bbox'])
                
            # Select color based on class ID
            color_idx = detection['class_id'] % len(colors)
            color = colors[color_idx]
                
            # Draw bounding box
            cv2.rectangle(output_frame, (x1, y1), (x2, y2), color, 2)
                
            # Prepare label with class name and confidence
            confidence = detection.get('confidence', 0.0)
            label = f"{detection['class_name']} {confidence:.2f}"
            if show_track_ids and 'track_id' in detection and detection['track_id'] is not None:
                label += f" [ID: {detection['track_id']}]"
                
            # Draw label background
            label_size = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 2)[0]
            cv2.rectangle(output_frame, (x1, y1 - label_size[1] - 10), 
                         (x1 + label_size[0], y1), color, -1)
                
            # Draw label text
            cv2.putText(output_frame, label, (x1, y1 - 5), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 2)
            
        return output_frame
    
    def detect_poses_and_activities(self, frame):
        """
        Detect poses and classify activities in the frame
        """
        if self.has_pose_model:
            try:
                # Use actual pose estimation model
                results = self.pose_model(frame, conf=self.confidence_threshold)
                poses = []
                
                for result in results:
                    if result.keypoints is not None:
                        for i, (box, keypoints) in enumerate(zip(result.boxes, result.keypoints)):
                            if box is not None:
                                # Extract bounding box
                                xyxy = box.xyxy[0].cpu().numpy()
                                confidence = float(box.conf[0].cpu())
                                class_id = int(box.cls[0].cpu()) if box.cls is not None else 0
                                
                                # Extract pose keypoints
                                kpts = keypoints.xy[0].cpu().numpy()  # Keypoints x, y coordinates
                                
                                # Classify pose based on keypoints
                                pose_type = self.classify_pose_from_keypoints(kpts)
                                
                                pose_info = {
                                    'bbox': xyxy.tolist(),
                                    'confidence': confidence,
                                    'class_id': class_id,
                                    'class_name': self.pose_model.names[class_id],
                                    'keypoints': kpts.tolist(),
                                    'pose_type': pose_type,
                                    'activity': self.classify_activity_from_pose(kpts, xyxy)
                                }
                                poses.append(pose_info)
                
                return poses
            except Exception as e:
                logger.error(f"Error during pose estimation: {e}")
                return []
        else:
            # Fallback to bounding box analysis for pose/activity estimation
            return self.estimate_poses_from_bboxes(frame)
    
    def classify_pose_from_keypoints(self, keypoints):
        """
        Classify pose from keypoints
        """
        if len(keypoints) < 17:  # COCO format has 17 keypoints
            return 'unknown'
        
        # Extract key points
        nose = keypoints[0]  # Nose
        left_shoulder = keypoints[5] if len(keypoints) > 5 else None
        right_shoulder = keypoints[6] if len(keypoints) > 6 else None
        left_hip = keypoints[11] if len(keypoints) > 11 else None
        right_hip = keypoints[12] if len(keypoints) > 12 else None
        left_knee = keypoints[13] if len(keypoints) > 13 else None
        right_knee = keypoints[14] if len(keypoints) > 14 else None
        left_ankle = keypoints[15] if len(keypoints) > 15 else None
        right_ankle = keypoints[16] if len(keypoints) > 16 else None
        
        # Check if any required keypoints are missing
        if any(pt is None for pt in [left_shoulder, right_shoulder, left_hip, right_hip]):
            return 'unknown'
        
        # Calculate distances to determine pose
        try:
            # Check if person is sitting
            shoulder_hip_distance = abs(left_shoulder[1] - left_hip[1])
            hip_knee_distance = abs(left_hip[1] - left_knee[1]) if left_knee is not None else 0
            
            # Sitting: hip and knee at similar height (person is bent)
            if left_knee is not None and hip_knee_distance < 50 and shoulder_hip_distance < 100:
                return 'sitting'
            
            # Standing: hip and knee at different heights
            elif left_knee is not None and hip_knee_distance > 80:
                return 'standing'
            
            # Walking/running: analyze movement patterns (would need tracking)
            else:
                return 'standing'
        except:
            return 'unknown'
    
    def classify_activity_from_pose(self, keypoints, bbox):
        """
        Classify activity based on pose and bounding box
        """
        pose_type = self.classify_pose_from_keypoints(keypoints)
        
        # Additional activity classification based on bounding box changes over time
        # (would need tracking to determine movement)
        return f"{pose_type}_activity"
    
    def estimate_poses_from_bboxes(self, frame):
        """
        Estimate poses and activities from bounding boxes when pose model is not available
        """
        # Use regular object detection as fallback
        detections = self.detect_objects(frame)
        
        estimated_poses = []
        for detection in detections:
            # Estimate pose based on bounding box aspect ratio and position
            x1, y1, x2, y2 = detection['bbox']
            width = x2 - x1
            height = y2 - y1
            aspect_ratio = width / height if height > 0 else 1
            
            # Estimate pose based on bounding box characteristics
            if aspect_ratio < 0.6 and height > width:
                pose_type = 'standing'
            elif aspect_ratio > 1.0 and width > height:
                pose_type = 'sitting'
            elif 0.6 <= aspect_ratio <= 1.0:
                pose_type = 'normal'
            else:
                pose_type = 'unknown'
            
            estimated_pose = {
                'bbox': detection['bbox'],
                'confidence': detection['confidence'],
                'class_id': detection['class_id'],
                'class_name': detection['class_name'],
                'keypoints': [],  # No keypoints available
                'pose_type': pose_type,
                'activity': f"{pose_type}_activity"
            }
            estimated_poses.append(estimated_pose)
        
        return estimated_poses

# For backward compatibility
__all__ = ['YOLODetector']