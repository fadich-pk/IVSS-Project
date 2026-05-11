"""
Fusion Logic for Two-Model Anomaly Detection System

This module implements intelligent fusion logic to reduce false positives
by distinguishing between normal human activities and actual suspicious events.
"""
import logging
from typing import Dict, List, Tuple, Any
import numpy as np

logger = logging.getLogger(__name__)

class FusionLogic:
    """
    Implements intelligent fusion logic between Spatial Autoencoder and YOLOv8
    to reduce false positives and improve anomaly detection accuracy.
    
    NEW APPROACH: YOLOv8 is the PRIMARY filter, not Spatial Autoencoder.
    - Step 1: YOLOv8 detects objects and poses
    - Step 2: If normal pose detected, DO NOT run autoencoder
    - Step 3: If suspicious pose detected, THEN check autoencoder
    """
    
    def __init__(self):
        self.normal_poses = ['sitting', 'standing', 'walking', 'talking', 'waiting', 'reading']
        self.suspicious_poses = ['running', 'fighting', 'crawling', 'climbing', 'throwing']
        
        self.suspicious_activities = [
            'fighting', 'running_in_restricted', 
            'stealing', 'abandoning_object',
            'climbing', 'trespassing', 'suspicious_object'
        ]
        
        self.BLACKLISTED_NORMAL_ACTIVITIES = [
            'person_sitting_chair',
            'person_standing_still',
            'person_walking_slowly',
            'person_talking_phone',
            'person_reading',
            'person_waiting'
        ]
        
        self.activity_rules = {
            'sitting': {
                'max_movement': 10, 
                'allowed_duration': float('inf'),  # unlimited for sitting
                'suspicious_threshold': 0.95  # very high threshold for sitting to be suspicious
            },
            'standing': {
                'max_movement': 20, 
                'allowed_duration': 300,  # 5 minutes max
                'suspicious_threshold': 0.90
            },
            'walking': {
                'speed_range': [1, 5],  # normal walking speed in pixels/frame
                'allowed_areas': 'all',
                'suspicious_threshold': 0.85
            },
            'running': {
                'speed_range': [6, 15],  # running speed in pixels/frame
                'suspicious_areas': ['indoors', 'restricted'],
                'suspicious_threshold': 0.70  # lower threshold for running
            }
        }
    
    def is_real_anomaly(self, autoencoder_result: Dict, yolo_results: List[Dict]) -> Dict:
        """
        Determine if the detection is a real anomaly or false positive with maximum efficiency.
        
        NEW APPROACH: YOLOv8 is the PRIMARY filter, not Spatial Autoencoder.
        - Step 1: YOLOv8 detects objects and poses
        - Step 2: If normal pose detected, DO NOT run autoencoder
        - Step 3: If suspicious pose detected, THEN check autoencoder
        
        Args:
            autoencoder_result: Result from spatial autoencoder
                - 'is_anomaly': bool, whether autoencoder detected anomaly
                - 'confidence_score': float, confidence of anomaly (0-1)
                - 'reconstruction_error': float, reconstruction error
            yolo_results: List of results from YOLO detector
                - Each dict contains: 'class_name', 'pose_type', 'activity', 'bbox', etc.
        
        Returns:
            Dict with anomaly assessment and details
        """
        # Analyze YOLO results to determine context
        yolo_analysis = self.analyze_yolo_results(yolo_results)
        
        # For maximum efficiency, use a simplified classification method
        anomaly_type, confidence, description = self.simple_classify_anomaly(yolo_analysis, autoencoder_result)
        
        # Determine if alert should be triggered
        # Only trigger alert if it's a real anomaly type (not normal) and confidence is above threshold
        alert = anomaly_type in ['violence', 'abandoned_object', 'suspicious_activity'] and confidence > 0.05  # Much lower threshold to ensure detection
        
        result = {
            'alert': alert,
            'anomaly_type': anomaly_type,
            'confidence': confidence,
            'description': description,
            'normal_behavior': anomaly_type == 'normal',
            'notes': f'Classified as {anomaly_type} with {confidence:.2f} confidence'
        }
                
        if alert:
            result['objects'] = [obj['class_name'] for obj in yolo_results if 'class_name' in obj]
            result['pose'] = yolo_analysis.get('predominant_pose', 'unknown')
            result['location'] = 'unknown'
            result['recommended_action'] = 'Security check required'
            result['normal_behavior'] = False
                
        return result
    
    def simple_classify_anomaly(self, yolo_analysis, autoencoder_result):
        """
        Strict priority-based anomaly classification.
        
        Args:
            yolo_analysis (dict): Analysis results from YOLO detector
            autoencoder_result (dict): Results from autoencoder anomaly detection
        
        Returns:
            tuple: (anomaly_type, confidence, description)
        """
        person_count = yolo_analysis.get('person_count', 0)
        predominant_pose = yolo_analysis.get('predominant_pose', 'unknown')
        objects = yolo_analysis.get('class_names', [])  # Updated to use class_names from yolo_analysis
        
        # Get autoencoder confidence and anomaly status
        ae_confidence = autoencoder_result.get('confidence_score', 0.0) if autoencoder_result else 0.0
        ae_is_anomaly = autoencoder_result.get('is_anomaly', False) if autoencoder_result else False
        
        # Get autoencoder's activity classification if available
        ae_activity = autoencoder_result.get('activity_classification', None)
        ae_predicted_activity = None
        ae_activity_confidence = 0.0
        if ae_activity and isinstance(ae_activity, tuple) and len(ae_activity) >= 2:
            ae_predicted_activity, ae_activity_confidence = ae_activity
            # Convert to lowercase for comparison
            if ae_predicted_activity:
                ae_predicted_activity = ae_predicted_activity.lower().replace('/', '_').replace(' ', '_').replace('-', '_')
        
        # STRICT PRIORITY-BASED CLASSIFICATION SYSTEM:
        # 1. Violence (highest priority) - Must never be classified as anything else
        # 2. Suspicious Activity (second priority) - Unusual behavior without violence
        # 3. Abandoned Object (third priority) - Unattended objects with no violence/suspicious activity
        # 4. Normal (no alert) - Everything else
        
        # PRIORITY 1: VIOLENCE DETECTION (highest priority - never downgrade)
        # Check if autoencoder specifically detected violence
        if ae_predicted_activity and ('violence' in ae_predicted_activity or 'fight' in ae_predicted_activity or 'fighting' in ae_predicted_activity):
            violence_confidence = max(ae_confidence, ae_activity_confidence)
            return 'violence', violence_confidence, f'Violence detected by autoencoder classification'
        
        # Check if YOLO detected violence-related poses
        violence_poses = ['fighting', 'aggressive', 'throwing']
        if any(pose in violence_poses for pose in [predominant_pose]):
            # Violence detected by YOLO poses
            violence_confidence = max(ae_confidence, 0.6)  # Ensure minimum confidence for violence
            return 'violence', violence_confidence, f'Violence detected by YOLO pose analysis: {predominant_pose}'
        
        # Check for multiple people in close proximity (potential violence)
        if person_count >= 2:
            close_proximity_count = yolo_analysis.get('close_proximity_count', 0)
            if close_proximity_count > 0:
                # Multiple people in close proximity - potential violence
                violence_confidence = max(ae_confidence, 0.5)
                return 'violence', violence_confidence, f'{person_count} people in close proximity - potential violence'
        
        # PRIORITY 2: SUSPICIOUS ACTIVITY (second priority)
        # Check for suspicious behavior when no violence is detected
        if ae_is_anomaly:
            suspicious_poses = ['loitering', 'crawling', 'jumping', 'suspicious', 'aggressive', 'crouching']
            if predominant_pose in suspicious_poses:
                return 'suspicious_activity', ae_confidence, f'Suspicious behavior detected: {predominant_pose}'
            
            # Single person suspicious behavior
            if person_count == 1 and predominant_pose in ['running', 'suspicious', 'loitering']:
                return 'suspicious_activity', min(ae_confidence + 0.1, 1.0), f'Single person suspicious behavior: {predominant_pose}'
            
            # Multiple people suspicious behavior
            if person_count >= 2 and ae_is_anomaly and predominant_pose not in violence_poses:
                return 'suspicious_activity', ae_confidence, f'Multiple people suspicious activity: {predominant_pose}'
        
        # PRIORITY 3: ABANDONED OBJECT (third priority - only when no violence/suspicious activity)
        # Check for abandoned objects when no violence or suspicious activity detected
        if ae_is_anomaly:
            potential_abandoned = [obj for obj in objects if obj in ['backpack', 'bag', 'suitcase', 'umbrella', 'box', 'handbag', 'purse', 'basket', 'luggage', 'bottle', 'object']]
            if potential_abandoned and person_count == 0:
                # Object present but no people nearby - likely abandoned object
                return 'abandoned_object', min(ae_confidence + 0.1, 1.0), f'Unattended {", ".join(set(potential_abandoned[:2]))} detected with no person nearby'
            elif potential_abandoned and len(potential_abandoned) > 1:
                # Multiple unattended objects
                return 'abandoned_object', min(ae_confidence + 0.2, 1.0), f'Multiple unattended objects detected: {", ".join(set(potential_abandoned[:3]))}'
        
        # Check for abandoned objects in environment
        if person_count == 0:
            abandoned_objects = [obj for obj in objects if obj in ['backpack', 'bag', 'suitcase', 'umbrella', 'box', 'handbag', 'purse', 'basket', 'luggage', 'bottle', 'object']]
            if abandoned_objects and ae_is_anomaly:
                return 'abandoned_object', min(ae_confidence + 0.15, 1.0), f'Unattended {", ".join(set(abandoned_objects[:2]))} detected'
        
        # PRIORITY 4: NORMAL BEHAVIOR (no alert)
        # If no violence, suspicious activity, or abandoned objects detected
        if person_count > 0 and predominant_pose in ['sitting', 'standing', 'walking', 'talking', 'reading']:
            return 'normal', 0.0, f'{person_count} people with normal {predominant_pose} behavior'
        elif person_count == 0 and len(objects) == 0:
            return 'normal', 0.0, 'No activity detected, normal scene'
        else:
            # Default to normal if no specific anomaly type matches priority rules
            return 'normal', 0.0, 'Normal activity - no anomalies detected'
    
    def analyze_yolo_results(self, yolo_results: List[Dict]) -> Dict:
        """
        Simplified YOLO analysis for faster processing.
        """
        if not yolo_results:
            return {
                'normal_behavior': True,
                'predominant_pose': 'none',
                'activity_summary': 'no_objects_detected',
                'object_count': 0,
                'person_count': 0,
                'close_proximity_count': 0
            }
        
        poses = []
        class_names = []
        person_count = 0
        person_bboxes = []  # Store person bounding boxes for proximity analysis
        
        for detection in yolo_results:
            if 'pose_type' in detection:
                poses.append(detection['pose_type'])
            if 'class_name' in detection:
                class_names.append(detection['class_name'])
                if detection['class_name'] == 'person':
                    person_count += 1
                    # Store person bounding box for proximity analysis
                    if 'bbox' in detection:
                        person_bboxes.append(detection['bbox'])
        
        # Determine predominant pose
        if poses:
            predominant_pose = max(set(poses), key=poses.count)
        else:
            predominant_pose = 'unknown'
        
        # Calculate close proximity count for violence detection
        close_proximity_count = 0
        if len(person_bboxes) >= 2:
            for i in range(len(person_bboxes)):
                for j in range(i + 1, len(person_bboxes)):
                    bbox1 = person_bboxes[i]
                    bbox2 = person_bboxes[j]
                    # Calculate distance between bounding box centers
                    center1_x = (bbox1[0] + bbox1[2]) / 2
                    center1_y = (bbox1[1] + bbox1[3]) / 2
                    center2_x = (bbox2[0] + bbox2[2]) / 2
                    center2_y = (bbox2[1] + bbox2[3]) / 2
                    distance = np.sqrt((center1_x - center2_x)**2 + (center1_y - center2_y)**2)
                    
                    # If distance is less than a threshold (e.g., 100 pixels), consider them close
                    if distance < 100:
                        close_proximity_count += 1
        
        return {
            'normal_behavior': True,  # Default to normal for efficiency
            'predominant_pose': predominant_pose,
            'activity_summary': f'{len(yolo_results)} objects detected',
            'object_count': len(yolo_results),
            'person_count': person_count,
            'class_names': class_names,
            'poses': poses,
            'close_proximity_count': close_proximity_count
        }
    
    # Other methods remain the same for compatibility but are less frequently called
    def check_for_suspicious_activities(self, yolo_results: List[Dict], autoencoder_confidence: float) -> List[Dict]:
        """
        Check for specific suspicious activities based on YOLO results and context.
        """
        suspicious_detections = []
        
        for detection in yolo_results:
            class_name = detection.get('class_name', 'unknown')
            pose_type = detection.get('pose_type', 'unknown')
            activity = detection.get('activity', 'unknown')
            bbox = detection.get('bbox', [0, 0, 0, 0])
            
            # Check for suspicious object interactions
            if class_name == 'person':
                # Check if person is interacting with objects in suspicious ways
                if pose_type in ['suspicious', 'aggressive']:
                    suspicious_detections.append({
                        'type': 'suspicious_activity',
                        'confidence': autoencoder_confidence,
                        'description': f'Person showing {pose_type} pose',
                        'objects': [class_name],
                        'pose': pose_type,
                        'location': f'x:{bbox[0]:.0f},y:{bbox[1]:.0f}'
                    })
            
            # Check for abandoned objects
            if class_name in ['backpack', 'bag', 'suitcase'] and autoencoder_confidence > 0.7:
                # This would need temporal analysis to confirm abandonment
                # For now, flag if object appears without person nearby
                suspicious_detections.append({
                    'type': 'abandoned_object',
                    'confidence': autoencoder_confidence * 0.8,  # Slightly reduce confidence
                    'description': f'Unattended {class_name} detected',
                    'objects': [class_name],
                    'pose': 'stationary',
                    'location': f'x:{bbox[0]:.0f},y:{bbox[1]:.0f}'
                })
        
        # Additional context-based suspicious detection
        person_count = len([d for d in yolo_results if d.get('class_name') == 'person'])
        
        if person_count > 5 and autoencoder_confidence > 0.6:
            # Potential crowd panic or unruly behavior
            suspicious_detections.append({
                'type': 'suspicious_activity',
                'confidence': autoencoder_confidence,
                'description': f'Large group of {person_count} people detected',
                'objects': ['multiple_people'],
                'pose': 'multiple',
                'location': 'multiple_locations'
            })
        
        # Check for fighting patterns (multiple people in close proximity with aggressive poses)
        if person_count >= 2 and autoencoder_confidence > 0.7:
            # Check if people are close together (potential fighting)
            close_pairs = 0
            for i, person1 in enumerate(yolo_results):
                if person1.get('class_name') != 'person':
                    continue
                for j, person2 in enumerate(yolo_results):
                    if i >= j or person2.get('class_name') != 'person':
                        continue
                    # Calculate distance between bounding boxes
                    bbox1 = person1.get('bbox', [0, 0, 0, 0])
                    bbox2 = person2.get('bbox', [0, 0, 0, 0])
                    center1 = ((bbox1[0] + bbox1[2]) / 2, (bbox1[1] + bbox1[3]) / 2)
                    center2 = ((bbox2[0] + bbox2[2]) / 2, (bbox1[1] + bbox2[3]) / 2)
                    distance = np.sqrt((center1[0] - center2[0])**2 + (center1[1] - center2[1])**2)
                    
                    if distance < 100:  # Threshold for close proximity
                        close_pairs += 1
            
            if close_pairs > 0:
                suspicious_detections.append({
                    'type': 'violence',
                    'confidence': autoencoder_confidence,
                    'description': f'{close_pairs} pair(s) of people in close proximity',
                    'objects': ['multiple_people'],
                    'pose': 'close_proximity',
                    'location': 'multiple_locations'
                })
        
        return suspicious_detections
    
    def update_activity_rules(self, new_rules: Dict[str, Any]):
        """
        Update activity rules dynamically.
        """
        self.activity_rules.update(new_rules)
        logger.info(f"Updated activity rules: {list(new_rules.keys())}")
    
    def get_anomaly_report(self, autoencoder_result: Dict, yolo_results: List[Dict]) -> Dict:
        """
        Generate a comprehensive anomaly report.
        """
        fusion_result = self.is_real_anomaly(autoencoder_result, yolo_results)
        
        report = {
            'timestamp': autoencoder_result.get('timestamp', 'unknown'),
            'autoencoder_score': autoencoder_result.get('confidence_score', 0.0),
            'yolo_detections': len(yolo_results),
            'fusion_decision': fusion_result,
            'raw_yolo_data': yolo_results
        }
        
        return report
    
    def process_feedback(self, detection_id: str, feedback: str, is_false_alarm: bool):
        """
        Process user feedback to improve fusion logic.
        
        Args:
            detection_id (str): ID of the detection
            feedback (str): User feedback text
            is_false_alarm (bool): Whether user marked this as false alarm
        """
        logger.info(f"Processing feedback for detection {detection_id}: {feedback}, is_false_alarm: {is_false_alarm}")
        
        if is_false_alarm:
            # If this was marked as a false alarm, we need to adjust our rules to reduce similar false positives
            # For example, if normal sitting was marked as suspicious, we need to adjust thresholds
            self._adjust_rules_for_false_positive(feedback)
        else:
            # If this was confirmed as correct detection, we can reinforce these patterns
            self._reinforce_correct_detection(feedback)
        
        logger.info(f"Feedback processing completed for detection {detection_id}")
    
    def _adjust_rules_for_false_positive(self, feedback: str):
        """
        Adjust internal rules to reduce similar false positives.
        """
        # Example: If user marked normal sitting as false alarm, adjust sitting rules
        if 'sitting' in feedback.lower():
            # Adjust sitting rules to be less sensitive
            if 'sitting' in self.activity_rules:
                self.activity_rules['sitting']['suspicious_threshold'] = min(
                    0.99, self.activity_rules['sitting']['suspicious_threshold'] + 0.05
                )
                logger.info("Increased threshold for sitting to reduce false positives")
        
        if 'standing' in feedback.lower():
            # Adjust standing rules
            if 'standing' in self.activity_rules:
                self.activity_rules['standing']['suspicious_threshold'] = min(
                    0.99, self.activity_rules['standing']['suspicious_threshold'] + 0.05
                )
                logger.info("Increased threshold for standing to reduce false positives")
        
        if 'walking' in feedback.lower():
            # Adjust walking rules
            if 'walking' in self.activity_rules:
                self.activity_rules['walking']['suspicious_threshold'] = min(
                    0.99, self.activity_rules['walking']['suspicious_threshold'] + 0.05
                )
                logger.info("Increased threshold for walking to reduce false positives")
        
        logger.info(f"Adjusted rules based on false positive feedback: {feedback}")
    
    def _reinforce_correct_detection(self, feedback: str):
        """
        Reinforce correct detection patterns.
        """
        # In a real implementation, this would adjust model weights or rules
        # to better recognize similar patterns in the future
        logger.info(f"Reinforcing correct detection pattern based on feedback: {feedback}")
        
        # Example: If user confirmed violence detection, reinforce violence patterns
        if 'violence' in feedback.lower() or 'fight' in feedback.lower():
            logger.info("Reinforcing violence detection patterns")
        
        # Example: If user confirmed abandoned object, reinforce those patterns
        if 'abandoned' in feedback.lower() or 'object' in feedback.lower():
            logger.info("Reinforcing abandoned object detection patterns")

def check_suspicious_pattern(yolo_detections: List[Dict]) -> bool:
    """
    Helper function to check for suspicious patterns in YOLO detections.
    """
    fusion_logic = FusionLogic()
    # This is a simplified version - in practice, you'd have the full autoencoder result
    mock_autoencoder_result = {
        'is_anomaly': True,
        'confidence_score': 0.8,
        'reconstruction_error': 0.01
    }
    
    result = fusion_logic.is_real_anomaly(mock_autoencoder_result, yolo_detections)
    return result['alert']

# For backward compatibility
__all__ = ['FusionLogic', 'check_suspicious_pattern']