"""
Integration script for combining 4-Class Spatial Autoencoder with YOLOv8.

This script integrates the trained Spatial Autoencoder model with YOLOv8
for real-time surveillance detection. The system follows this workflow:
1. YOLOv8 runs first: Detects objects (person, bag, etc.) and poses
2. Spatial Autoencoder runs second: Classifies activity type
3. Fusion logic combines both outputs for final decision
"""

import numpy as np
import cv2
import tensorflow as tf
import logging
import os
from ivss_app.ml_models.dataset_specific_autoencoder import DatasetSpecificAutoencoder

# Import YOLO detector from the project
from ivss_app.ml_models.yolo_detector import YOLODetector

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class SurveillanceFusionLogic:
    """
    Fusion logic to combine YOLOv8 and Spatial Autoencoder outputs.
    """
    
    def __init__(self):
        self.yolo_detector = YOLODetector(model_size='n', confidence_threshold=0.5)
        self.spatial_autoencoder = None
        self.activity_classes = [
            'Normal',
            'Violence', 
            'Abandoned Object',
            'Suspicious Activity'
        ]
        
    def load_models(self):
        """
        Load both YOLOv8 and Spatial Autoencoder models.
        """
        logger.info("Loading YOLOv8 model...")
        # YOLO model is loaded in the constructor
        
        logger.info("Loading Dataset-Specific Spatial Autoencoder model...")
        self.spatial_autoencoder = DatasetSpecificAutoencoder(input_shape=(224, 224, 3), latent_dim=128)
        
        # The DatasetSpecificAutoencoder automatically loads all available models
        available_models = self.spatial_autoencoder.get_available_models()
        logger.info(f"Loaded {len(available_models)} dataset-specific models: {available_models}")
    
    def analyze_frame(self, frame):
        """
        Analyze a frame using both YOLOv8 and Spatial Autoencoder.
        
        Args:
            frame (np.ndarray): Input frame
            
        Returns:
            dict: Analysis results with activity classification and objects detected
        """
        # Step 1: Run YOLOv8 detection
        yolo_detections = self.yolo_detector.detect_objects(frame)
        
        # Step 2: Run Dataset-Specific Spatial Autoencoder for activity classification
        is_anomaly, confidence, reconstructed, activity_classification = self.spatial_autoencoder.predict_anomaly(frame)
        activity_name, activity_confidence = activity_classification
        
        # Map activity name to class ID
        if 'normal' in activity_name.lower():
            activity_class = 0
        elif 'violence' in activity_name.lower():
            activity_class = 1
        elif 'abandoned' in activity_name.lower():
            activity_class = 2
        elif 'suspicious' in activity_name.lower():
            activity_class = 3
        else:
            activity_class = 3  # Default to suspicious activity
        
        # Step 3: Apply fusion logic to combine results
        fusion_result = self.apply_fusion_logic(yolo_detections, activity_class, activity_confidence)
        
        # Prepare result
        result = {
            'activity_classification': activity_name,
            'confidence': confidence,
            'activity_class_id': activity_class,
            'yolo_detections': yolo_detections,
            'fusion_result': fusion_result,
            'reconstructed_frame': reconstructed,
            'timestamp': cv2.getTickCount() / cv2.getTickFrequency()
        }
        
        return result
    
    def apply_fusion_logic(self, yolo_detections, activity_class, confidence):
        """
        Apply fusion logic to combine YOLOv8 and Spatial Autoencoder results.
        
        Args:
            yolo_detections (list): List of YOLO detections
            activity_class (int): Predicted activity class from autoencoder
            confidence (float): Confidence score from autoencoder
            
        Returns:
            dict: Fusion result with alert level and description
        """
        # Count objects detected by YOLO
        person_count = 0
        object_count = 0
        poses = []
        
        for detection in yolo_detections:
            if detection.get('class_name') == 'person':
                person_count += 1
                if 'pose_type' in detection:
                    poses.append(detection['pose_type'])
            else:
                object_count += 1
        
        # Determine alert level based on activity class and YOLO results
        alert_level = 'None'
        description = f'{self.activity_classes[activity_class]} detected'
        
        # Define alert thresholds
        violence_threshold = 0.7
        abandoned_threshold = 0.6
        suspicious_threshold = 0.5
        
        if activity_class == 1:  # Violence/Fighting
            if confidence > violence_threshold:
                alert_level = 'High'
                description = f'VIOLENCE DETECTED: {person_count} people involved, confidence {confidence:.2f}'
            elif confidence > 0.5:
                alert_level = 'Medium'
                description = f'Potential violence detected, confidence {confidence:.2f}'
            else:
                alert_level = 'Low'
                description = f'Possible violence, low confidence {confidence:.2f}'
        
        elif activity_class == 2:  # Abandoned Object
            if confidence > abandoned_threshold and object_count > 0:
                alert_level = 'Medium'
                description = f'ABANDONED OBJECT DETECTED: {object_count} objects, confidence {confidence:.2f}'
            elif confidence > 0.4:
                alert_level = 'Low'
                description = f'Possible abandoned object, confidence {confidence:.2f}'
        
        elif activity_class == 3:  # Suspicious Activity
            if confidence > suspicious_threshold:
                alert_level = 'Medium'
                description = f'SUSPICIOUS ACTIVITY: {person_count} people, confidence {confidence:.2f}'
            else:
                alert_level = 'Low'
                description = f'Possible suspicious activity, confidence {confidence:.2f}'
        
        elif activity_class == 0:  # Normal Activity
            alert_level = 'None'
            description = f'Normal activity: {person_count} people detected'
        
        # Add YOLO information to description
        if person_count > 0:
            description += f', {person_count} person(s)'
        if object_count > 0:
            description += f', {object_count} object(s)'
        if poses:
            description += f', poses: {", ".join(set(poses))}'
        
        return {
            'alert_level': alert_level,
            'description': description,
            'person_count': person_count,
            'object_count': object_count,
            'poses': poses,
            'activity_class': self.activity_classes[activity_class]
        }
    
    def process_video_stream(self, video_source=0):
        """
        Process a video stream (real-time or file) with integrated detection.
        
        Args:
            video_source: Video source (0 for webcam, or path to video file)
        """
        cap = cv2.VideoCapture(video_source)
        
        if not cap.isOpened():
            logger.error(f"Cannot open video source: {video_source}")
            return
        
        logger.info("Starting real-time surveillance with integrated detection...")
        logger.info("Press 'q' to quit")
        
        frame_count = 0
        while True:
            ret, frame = cap.read()
            if not ret:
                logger.info("End of video stream reached")
                break
            
            # Analyze the frame
            result = self.analyze_frame(frame)
            
            # Extract information for display
            activity_name = result['activity_classification']
            confidence = result['confidence']
            alert_level = result['fusion_result']['alert_level']
            description = result['fusion_result']['description']
            
            # Draw results on frame
            self.draw_results_on_frame(frame, result)
            
            # Display alert level with color coding
            color = (0, 255, 0)  # Green for None
            if alert_level == 'Low':
                color = (255, 165, 0)  # Orange
            elif alert_level == 'Medium':
                color = (0, 255, 255)  # Yellow
            elif alert_level == 'High':
                color = (0, 0, 255)  # Red
            
            # Add alert level to frame
            cv2.putText(frame, f'Alert: {alert_level}', (10, 30), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
            
            # Add activity classification
            cv2.putText(frame, f'Activity: {activity_name} ({confidence:.2f})', (10, 60), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)
            
            # Add description
            cv2.putText(frame, description, (10, 90), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)
            
            # Show the frame
            cv2.imshow('Integrated Surveillance System', frame)
            
            # Print results to console periodically
            if frame_count % 30 == 0:  # Every 30 frames (about 1 second at 30 FPS)
                logger.info(f"Frame {frame_count}: {description}")
            
            frame_count += 1
            
            # Exit on 'q' key press
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break
        
        cap.release()
        cv2.destroyAllWindows()
        logger.info("Video processing completed")
    
    def draw_results_on_frame(self, frame, result):
        """
        Draw detection results on the frame.
        
        Args:
            frame (np.ndarray): Input frame
            result (dict): Analysis results
        """
        # Draw YOLO detections
        yolo_detections = result['yolo_detections']
        for detection in yolo_detections:
            bbox = detection.get('bbox', [0, 0, 0, 0])
            class_name = detection.get('class_name', 'unknown')
            confidence = detection.get('confidence', 0)
            
            # Draw bounding box
            x1, y1, x2, y2 = map(int, bbox)
            cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
            
            # Draw label
            label = f'{class_name}: {confidence:.2f}'
            cv2.putText(frame, label, (x1, y1 - 10), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)


def main():
    """
    Main function to run the integrated surveillance system.
    """
    logger.info("Starting Integrated YOLOv8 + 4-Class Spatial Autoencoder System")
    logger.info("=" * 80)
    
    try:
        # Initialize fusion logic
        fusion_system = SurveillanceFusionLogic()
        
        # Load models
        fusion_system.load_models()
        
        logger.info("\nSystem ready for real-time surveillance!")
        logger.info("Activity classes: Normal, Violence, Abandoned Object, Suspicious")
        logger.info("Starting video processing...")
        
        # Process video stream (using webcam by default, or specify a video file)
        # For testing purposes, you can specify a video file path instead of 0
        fusion_system.process_video_stream(0)  # Use 0 for webcam, or specify video file path
        
        logger.info("\n" + "=" * 80)
        logger.info("INTEGRATION COMPLETED SUCCESSFULLY")
        logger.info("=" * 80)
        
    except Exception as e:
        logger.error(f"Error during integration: {str(e)}")
        import traceback
        traceback.print_exc()


def test_integration():
    """
    Test the integration with sample frames.
    """
    logger.info("Testing integrated system with sample frames...")
    
    # Initialize fusion logic
    fusion_system = SurveillanceFusionLogic()
    
    # Load models
    fusion_system.load_models()
    
    # Create sample test frames for each activity type
    test_results = []
    for activity_type in range(4):
        # Create test frame
        test_frame = np.random.randint(0, 255, (416, 416, 3), dtype=np.uint8)  # Standard YOLO input size
        
        # Add some class-specific patterns
        if activity_type == 0:  # Normal Activity
            cv2.rectangle(test_frame, (100, 100), (200, 200), (0, 255, 0), -1)  # Green for normal
        elif activity_type == 1:  # Violence
            cv2.rectangle(test_frame, (100, 100), (200, 200), (0, 0, 255), -1)  # Red for violence
        elif activity_type == 2:  # Abandoned Object
            cv2.rectangle(test_frame, (150, 150), (250, 250), (128, 0, 128), -1)  # Purple for object
        elif activity_type == 3:  # Suspicious
            cv2.rectangle(test_frame, (120, 120), (220, 220), (0, 255, 255), -1)  # Yellow for suspicious
        
        # Analyze the frame
        result = fusion_system.analyze_frame(test_frame)
        
        expected_activity = fusion_system.activity_classes[activity_type]
        test_results.append({
            'expected_activity': expected_activity,
            'predicted_activity': result['activity_classification'],
            'confidence': result['confidence'],
            'alert_level': result['fusion_result']['alert_level']
        })
    
    # Print test results
    logger.info("\nIntegration Test Results:")
    for i, result in enumerate(test_results):
        status = "✓" if result['expected_activity'] == result['predicted_activity'] else "✗"
        logger.info(f"{status} Test {i+1}: Expected={result['expected_activity']}, "
                   f"Predicted={result['predicted_activity']}, "
                   f"Confidence={result['confidence']:.3f}, "
                   f"Alert={result['alert_level']}")
    
    logger.info("\nIntegration testing completed!")


if __name__ == "__main__":
    # You can choose to run either the full system or just the test
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == "test":
        test_integration()
    else:
        main()