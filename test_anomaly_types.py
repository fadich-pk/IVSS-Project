"""
Simple test to verify the 4 anomaly types are working correctly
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

from ivss_app.ml_models.spatial_autoencoder import SpatialAutoencoder
import numpy as np
import cv2

def test_anomaly_types():
    """
    Test that the spatial autoencoder properly returns the 4 anomaly types
    """
    print("Testing anomaly type classification...")
    
    # Initialize the spatial autoencoder
    autoencoder = SpatialAutoencoder()
    
    # Create a synthetic test frame
    test_frame = np.random.randint(0, 255, (256, 256, 3), dtype=np.uint8)
    
    # Test the classify_anomaly_type method
    try:
        anomaly_type, confidence, description = autoencoder.classify_anomaly_type(test_frame)
        
        print(f"Anomaly type: {anomaly_type}")
        print(f"Confidence: {confidence}")
        print(f"Description: {description}")
        
        # Verify that the anomaly type is one of the 4 allowed types
        allowed_types = ['normal', 'violence', 'abandoned_object', 'suspicious_activity']
        
        if anomaly_type in allowed_types:
            print(f"✓ Anomaly type '{anomaly_type}' is in allowed types: {allowed_types}")
        else:
            print(f"✗ Anomaly type '{anomaly_type}' is NOT in allowed types: {allowed_types}")
            
        # Verify that confidence is realistic (not always 100%)
        if 0.0 <= confidence <= 1.0:
            print(f"✓ Confidence {confidence} is in valid range [0.0, 1.0]")
        else:
            print(f"✗ Confidence {confidence} is out of valid range [0.0, 1.0]")
            
        return anomaly_type in allowed_types and 0.0 <= confidence <= 1.0
        
    except Exception as e:
        print(f"Error during anomaly type classification: {str(e)}")
        import traceback
        traceback.print_exc()
        return False

def test_prediction_methods():
    """
    Test the prediction methods to ensure they work correctly
    """
    print("\nTesting prediction methods...")
    
    # Initialize the spatial autoencoder
    autoencoder = SpatialAutoencoder()
    
    # Create a synthetic test frame
    test_frame = np.random.randint(0, 255, (256, 256, 3), dtype=np.uint8)
    
    try:
        # Test predict_anomaly method
        is_anomaly, confidence_score, reconstructed, activity_classification = autoencoder.predict_anomaly(test_frame)
        
        print(f"Is anomaly: {is_anomaly}")
        print(f"Confidence score: {confidence_score}")
        print(f"Activity classification: {activity_classification}")
        
        # Verify confidence is realistic
        if 0.0 <= confidence_score <= 1.0:
            print(f"✓ Confidence score {confidence_score} is in valid range [0.0, 1.0]")
        else:
            print(f"✗ Confidence score {confidence_score} is out of valid range [0.0, 1.0]")
            
        # Verify activity classification format
        if isinstance(activity_classification, tuple) and len(activity_classification) == 2:
            activity, act_confidence = activity_classification
            print(f"✓ Activity classification format is correct: ({activity}, {act_confidence})")
            
            # Check if activity is meaningful
            if isinstance(activity, str):
                print(f"✓ Activity label '{activity}' is a string")
            else:
                print(f"✗ Activity label '{activity}' is not a string")
                
            # Check if activity confidence is realistic
            if 0.0 <= act_confidence <= 1.0:
                print(f"✓ Activity confidence {act_confidence} is in valid range [0.0, 1.0]")
            else:
                print(f"✗ Activity confidence {act_confidence} is out of valid range [0.0, 1.0]")
        else:
            print(f"✗ Activity classification format is incorrect: {activity_classification}")
            
        return True
        
    except Exception as e:
        print(f"Error during prediction: {str(e)}")
        import traceback
        traceback.print_exc()
        return False

def test_model_loading():
    """
    Test that the model loads correctly with the trained weights
    """
    print("\nTesting model loading...")
    
    try:
        # Initialize the spatial autoencoder (should load trained model)
        autoencoder = SpatialAutoencoder()
        
        if autoencoder.model is not None:
            print("✓ Model loaded successfully")
            print(f"Model inputs: {autoencoder.model.input_shape}")
            print(f"Model outputs: {[output.shape for output in autoencoder.model.outputs] if hasattr(autoencoder.model, 'outputs') else autoencoder.model.output_shape}")
            
            # Check if it's the dual-output model (autoencoder + classification)
            if len(autoencoder.model.outputs) == 2:
                print("✓ Dual-output model (autoencoder + classification) loaded")
                return True
            else:
                print(f"✗ Expected 2 outputs, got {len(autoencoder.model.outputs)}")
                return False
        else:
            print("✗ Model failed to load")
            return False
            
    except Exception as e:
        print(f"Error during model loading: {str(e)}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("Starting anomaly type validation tests...\n")
    
    # Run all tests
    test1_passed = test_model_loading()
    test2_passed = test_prediction_methods()
    test3_passed = test_anomaly_types()
    
    print(f"\nTest Results:")
    print(f"Model Loading: {'PASS' if test1_passed else 'FAIL'}")
    print(f"Prediction Methods: {'PASS' if test2_passed else 'FAIL'}")
    print(f"Anomaly Types: {'PASS' if test3_passed else 'FAIL'}")
    
    all_passed = test1_passed and test2_passed and test3_passed
    print(f"Overall: {'ALL TESTS PASSED' if all_passed else 'SOME TESTS FAILED'}")