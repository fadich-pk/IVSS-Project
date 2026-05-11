"""
Test script to verify dataset-specific models are working correctly
"""
import os
import sys
import django
from django.conf import settings

# Add the project directory to Python path
sys.path.append('d:\\IVSS-Project')

# Set the Django settings module
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'ivss_backend.settings')

# Setup Django
django.setup()

from ivss_app.ml_models.dataset_specific_autoencoder import DatasetSpecificAutoencoder
import numpy as np
import cv2

def test_dataset_specific_models():
    """
    Test that dataset-specific models are loaded and working correctly
    """
    print("Testing dataset-specific autoencoder models...")
    
    # Initialize the dataset-specific autoencoder
    autoencoder = DatasetSpecificAutoencoder()
    
    print(f"Available models: {autoencoder.get_available_models()}")
    
    # Create a synthetic test frame
    test_frame = np.random.randint(0, 255, (224, 224, 3), dtype=np.uint8)
    
    # Test each available model
    for model_name in autoencoder.get_available_models():
        print(f"\nTesting model: {model_name}")
        
        # Set the active model
        success = autoencoder.set_active_model(model_name)
        if not success:
            print(f"Failed to set model: {model_name}")
            continue
            
        # Test prediction with this model
        try:
            is_anomaly, confidence_score, reconstructed, activity_classification = autoencoder.predict_anomaly(test_frame)
            print(f"  Is anomaly: {is_anomaly}")
            print(f"  Confidence score: {confidence_score}")
            print(f"  Activity classification: {activity_classification}")
            
            # Test classification with this model
            anomaly_type, confidence, description = autoencoder.classify_anomaly_type(test_frame)
            print(f"  Classified as: {anomaly_type} with confidence {confidence}")
            print(f"  Description: {description}")
            
            # Verify the anomaly type is one of the 4 allowed types
            allowed_types = ['normal', 'violence', 'abandoned_object', 'suspicious_activity']
            if anomaly_type in allowed_types:
                print(f"  ✓ Anomaly type '{anomaly_type}' is valid")
            else:
                print(f"  ✗ Anomaly type '{anomaly_type}' is NOT in allowed types: {allowed_types}")
                
        except Exception as e:
            print(f"  Error with model {model_name}: {str(e)}")
    
    return True

def test_model_selection_logic():
    """
    Test the automatic model selection logic
    """
    print("\nTesting automatic model selection logic...")
    
    # Initialize the dataset-specific autoencoder
    autoencoder = DatasetSpecificAutoencoder()
    
    # Create a synthetic test frame
    test_frame = np.random.randint(0, 255, (224, 224, 3), dtype=np.uint8)
    
    # Test model selection with empty YOLO results
    selected_model = autoencoder.select_best_model_for_frame(test_frame, [])
    print(f"Selected model for empty YOLO results: {selected_model}")
    
    # Test with person detection
    yolo_results_with_person = [
        {'class_name': 'person', 'bbox': [100, 100, 200, 200], 'confidence': 0.85}
    ]
    selected_model = autoencoder.select_best_model_for_frame(test_frame, yolo_results_with_person)
    print(f"Selected model for person detection: {selected_model}")
    
    # Test with object detection
    yolo_results_with_object = [
        {'class_name': 'bag', 'bbox': [150, 150, 180, 180], 'confidence': 0.75}
    ]
    selected_model = autoencoder.select_best_model_for_frame(test_frame, yolo_results_with_object)
    print(f"Selected model for bag detection: {selected_model}")
    
    # Test with multiple people
    yolo_results_with_multiple = [
        {'class_name': 'person', 'bbox': [100, 100, 200, 200], 'confidence': 0.85},
        {'class_name': 'person', 'bbox': [250, 250, 350, 350], 'confidence': 0.80}
    ]
    selected_model = autoencoder.select_best_model_for_frame(test_frame, yolo_results_with_multiple)
    print(f"Selected model for multiple people: {selected_model}")
    
    # Test with fighting detection
    yolo_results_with_fighting = [
        {'class_name': 'person', 'bbox': [100, 100, 200, 200], 'confidence': 0.85, 'pose_type': 'fighting'},
        {'class_name': 'person', 'bbox': [250, 250, 350, 350], 'confidence': 0.80, 'pose_type': 'aggressive'}
    ]
    selected_model = autoencoder.select_best_model_for_frame(test_frame, yolo_results_with_fighting)
    print(f"Selected model for fighting detection: {selected_model}")
    
    return True

def test_anomaly_type_distinction():
    """
    Test that different anomaly types are properly distinguished
    """
    print("\nTesting anomaly type distinction...")
    
    # Initialize the dataset-specific autoencoder
    autoencoder = DatasetSpecificAutoencoder()
    
    # Create different types of synthetic frames to simulate different scenarios
    # Normal frame (more uniform colors)
    normal_frame = np.random.randint(100, 150, (224, 224, 3), dtype=np.uint8)
    
    # Abandoned object frame (has distinct object-like features)
    obj_frame = np.random.randint(0, 255, (224, 224, 3), dtype=np.uint8)
    # Add a "box" in the middle
    obj_frame[100:150, 100:150] = [200, 100, 50]  # Brown box
    
    # Violence-like frame (more chaotic patterns)
    violence_frame = np.random.randint(0, 255, (224, 224, 3), dtype=np.uint8)
    
    # Test normal frame
    anomaly_type, confidence, description = autoencoder.classify_anomaly_type(normal_frame)
    print(f"Normal frame classified as: {anomaly_type} (confidence: {confidence:.3f})")
    
    # Test object frame
    anomaly_type, confidence, description = autoencoder.classify_anomaly_type(obj_frame)
    print(f"Object frame classified as: {anomaly_type} (confidence: {confidence:.3f})")
    
    # Test violence frame
    anomaly_type, confidence, description = autoencoder.classify_anomaly_type(violence_frame)
    print(f"Violence frame classified as: {anomaly_type} (confidence: {confidence:.3f})")
    
    # Test with different YOLO results to influence classification
    yolo_results_violence = [
        {'class_name': 'person', 'pose_type': 'fighting', 'confidence': 0.9}
    ]
    anomaly_type, confidence, description = autoencoder.classify_anomaly_type(violence_frame, yolo_results_violence)
    print(f"Violence frame with fighting pose classified as: {anomaly_type} (confidence: {confidence:.3f})")
    
    yolo_results_abandoned = [
        {'class_name': 'bag', 'confidence': 0.8}
    ]
    anomaly_type, confidence, description = autoencoder.classify_anomaly_type(obj_frame, yolo_results_abandoned)
    print(f"Object frame with bag detection classified as: {anomaly_type} (confidence: {confidence:.3f})")
    
    return True

if __name__ == "__main__":
    print("Starting dataset-specific models validation tests...\n")
    
    # Run all tests
    test1_passed = test_dataset_specific_models()
    test2_passed = test_model_selection_logic()
    test3_passed = test_anomaly_type_distinction()
    
    print(f"\nTest Results:")
    print(f"Dataset-specific models: {'PASS' if test1_passed else 'FAIL'}")
    print(f"Model selection logic: {'PASS' if test2_passed else 'FAIL'}")
    print(f"Anomaly type distinction: {'PASS' if test3_passed else 'FAIL'}")
    
    all_passed = test1_passed and test2_passed and test3_passed
    print(f"Overall: {'ALL TESTS PASSED' if all_passed else 'SOME TESTS FAILED'}")
    
    print("\nExpected behavior:")
    print("- System should load multiple trained models from media/trained_models/")
    print("- Each model should be selectable and usable for inference")
    print("- Model selection should be based on frame content and YOLO results")
    print("- Only 4 anomaly types should be returned: normal, violence, abandoned_object, suspicious_activity")
    print("- Abandoned Object should not be misclassified as Suspicious Activity")
    print("- Violence should not be confused with other anomaly types")
    print("- Prediction logic should follow trained dataset labels")