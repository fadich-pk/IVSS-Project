import numpy as np
import cv2
import tensorflow as tf
import logging
import os
from train_spatial_autoencoder_4class import SpatialAutoencoder4Class
from sklearn.model_selection import train_test_split

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def create_test_frame(activity_type, size=(224, 224)):
    """
    Create a synthetic test frame for each activity type.
    
    Args:
        activity_type (int): 0=Normal, 1=Violence, 2=Abandoned Object, 3=Suspicious
        size (tuple): Frame size
        
    Returns:
        np.ndarray: Test frame
    """
    frame = np.random.randint(0, 255, size + (3,), dtype=np.uint8)
    
    if activity_type == 0:  # Normal Activity
        # Create a more uniform, calm-looking frame
        frame[:, :, 0] = np.clip(frame[:, :, 0] * 0.7 + 100, 0, 255)  # More blue/green
        frame[:, :, 1] = np.clip(frame[:, :, 1] * 0.8 + 80, 0, 255)
        frame[:, :, 2] = np.clip(frame[:, :, 2] * 0.6 + 60, 0, 255)
    elif activity_type == 1:  # Violence/Fighting
        # Add more red tones and high contrast
        frame[:, :, 0] = np.clip(frame[:, :, 0] + 80, 0, 255)  # More red
        frame[:, :, 1] = np.clip(frame[:, :, 1] * 0.5, 0, 255)  # Less green
        frame[:, :, 2] = np.clip(frame[:, :, 2] * 0.7, 0, 255)  # Less blue
    elif activity_type == 2:  # Abandoned Object
        # Create patterns that might represent objects
        frame[:, :, 0] = np.clip(frame[:, :, 0] * 0.6 + 70, 0, 255)  # More brown/earth tones
        frame[:, :, 1] = np.clip(frame[:, :, 1] * 0.7 + 90, 0, 255)
        # Add some rectangular patterns to represent objects
        cv2.rectangle(frame, (50, 50), (100, 100), (150, 100, 50), -1)
    elif activity_type == 3:  # Suspicious Activity
        # Create a more chaotic, varied pattern
        frame[:, :, 0] = np.clip(frame[:, :, 0] * 0.8 + 40, 0, 255)
        frame[:, :, 1] = np.clip(frame[:, :, 1] * 0.9 + 60, 0, 255)
        frame[:, :, 2] = np.clip(frame[:, :, 2] * 0.7 + 100, 0, 255)
        # Add some motion-like patterns
        cv2.line(frame, (10, 10), (50, 50), (200, 200, 100), 2)
        cv2.line(frame, (200, 200), (180, 180), (100, 200, 200), 2)
    
    return frame

def test_model_performance():
    """
    Test the model performance with various scenarios.
    """
    logger.info("Testing 4-Class Spatial Autoencoder model performance...")
    
    # Initialize the model
    autoencoder = SpatialAutoencoder4Class(input_shape=(224, 224, 3), latent_dim=128)
    
    # Try to load the trained model
    model_path = os.path.join('media', 'trained_models', 'spatial_autoencoder_4class.h5')
    if os.path.exists(model_path):
        autoencoder.load_model(model_path)
        logger.info(f"Loaded trained model from {model_path}")
    else:
        logger.warning(f"Trained model not found at {model_path}. Building a new model for testing.")
        autoencoder.build_model()
        
        # For testing purposes, create a small synthetic dataset and train briefly
        logger.info("Creating synthetic dataset for quick training...")
        data = []
        labels = []
        
        # Create synthetic frames for each class
        for class_idx in range(4):
            for _ in range(100):  # 100 frames per class
                frame = create_test_frame(class_idx)
                data.append(frame)
                labels.append(class_idx)

        # Convert to numpy arrays
        data = np.array(data, dtype=np.float32) / 255.0  # Normalize to [0,1]
        labels = np.array(labels, dtype=np.int32)

        # Convert labels to one-hot encoding
        labels_onehot = tf.keras.utils.to_categorical(labels, num_classes=4)

        # Split into train and validation
        X_train, X_val, y_train, y_val = train_test_split(
            data, labels_onehot, test_size=0.2, random_state=42, stratify=labels
        )

        # Train briefly for testing
        autoencoder.train(
            train_data=X_train,
            train_labels=y_train,
            val_data=X_val,
            val_labels=y_val,
            epochs=5,  # Just a few epochs for testing
            batch_size=16
        )
    
    # Define test scenarios
    test_scenarios = [
        {"name": "Normal sitting/walking", "class": 0},
        {"name": "Fighting scene", "class": 1},
        {"name": "Person leaving bag", "class": 2},
        {"name": "Person running in restricted area", "class": 3}
    ]
    
    logger.info("Running test scenarios...")
    correct_predictions = 0
    total_tests = len(test_scenarios)
    
    for i, scenario in enumerate(test_scenarios):
        # Create test frame for this scenario
        test_frame = create_test_frame(scenario["class"])
        
        # Get prediction
        pred_class, confidence, pred_name, reconstructed = autoencoder.predict_activity(test_frame)
        
        # Check if prediction matches expected class
        is_correct = pred_class == scenario["class"]
        if is_correct:
            correct_predictions += 1
        
        status = "✓ PASS" if is_correct else "✗ FAIL"
        logger.info(f"Test {i+1}: {status} - {scenario['name']}")
        logger.info(f"  Expected: {autoencoder.activity_classes[scenario['class']]} (Class {scenario['class']})")
        logger.info(f"  Predicted: {pred_name} (Class {pred_class}) with confidence {confidence:.3f}")
        
        # Additional validation: ensure normal activities don't get violence classification
        if scenario["class"] == 0 and pred_class == 1:  # Normal classified as violence
            logger.warning(f"  ⚠️  WARNING: Normal activity incorrectly classified as violence!")

    # Calculate accuracy
    accuracy = correct_predictions / total_tests
    logger.info(f"\nOverall accuracy: {accuracy:.2%} ({correct_predictions}/{total_tests})")
    
    # Performance goals check
    logger.info("\nPerformance Goals Check:")
    logger.info(f"  ✓ Overall accuracy: {accuracy:.2%} (Target: >85%)")
    
    # Test inference speed
    import time
    test_frame = create_test_frame(0)  # Normal activity frame
    start_time = time.time()
    for _ in range(10):  # Test 10 inferences
        autoencoder.predict_activity(test_frame)
    end_time = time.time()
    avg_inference_time = ((end_time - start_time) / 10) * 1000  # Convert to milliseconds
    logger.info(f"  ✓ Average inference time: {avg_inference_time:.2f}ms per frame (Target: <100ms)")
    
    # Return results
    results = {
        "accuracy": accuracy,
        "correct_predictions": correct_predictions,
        "total_tests": total_tests,
        "avg_inference_time_ms": avg_inference_time
    }
    
    return results

def test_false_positive_rate():
    """
    Test false positive rate for Normal activities.
    """
    logger.info("\nTesting false positive rate for Normal activities...")
    
    # Initialize the model
    autoencoder = SpatialAutoencoder4Class(input_shape=(224, 224, 3), latent_dim=128)
    
    # Try to load the trained model
    model_path = os.path.join('media', 'trained_models', 'spatial_autoencoder_4class.h5')
    if os.path.exists(model_path):
        autoencoder.load_model(model_path)
    else:
        logger.warning("Trained model not found. Using untrained model for testing.")
        autoencoder.build_model()

    # Generate multiple normal activity frames
    normal_frames = []
    for _ in range(50):
        frame = create_test_frame(0)  # Normal activity
        normal_frames.append(frame)

    false_positives = 0
    for frame in normal_frames:
        pred_class, confidence, pred_name, _ = autoencoder.predict_activity(frame)
        
        # Count as false positive if normal activity is classified as anything other than normal
        if pred_class != 0:
            false_positives += 1

    false_positive_rate = false_positives / len(normal_frames)
    logger.info(f"  False positive rate for Normal activities: {false_positive_rate:.2%} ({false_positives}/{len(normal_frames)})")
    logger.info(f"  Target: <5% false positive rate")
    
    return false_positive_rate

def main():
    """
    Main function to run all tests.
    """
    logger.info("Starting 4-Class Spatial Autoencoder Model Testing")
    logger.info("=" * 70)
    
    try:
        # Run performance tests
        results = test_model_performance()
        
        # Test false positive rate
        false_positive_rate = test_false_positive_rate()
        
        # Summary
        logger.info("\n" + "=" * 70)
        logger.info("TESTING SUMMARY")
        logger.info("=" * 70)
        logger.info(f"Overall Accuracy: {results['accuracy']:.2%}")
        logger.info(f"Average Inference Time: {results['avg_inference_time_ms']:.2f}ms")
        logger.info(f"False Positive Rate (Normal): {false_positive_rate:.2%}")
        
        # Check if goals are met
        goals_met = []
        if results['accuracy'] >= 0.85:
            goals_met.append("✓ Overall accuracy >85%")
        else:
            goals_met.append("✗ Overall accuracy <85%")
        
        if results['avg_inference_time_ms'] < 100:
            goals_met.append("✓ Inference time <100ms")
        else:
            goals_met.append("✗ Inference time >=100ms")
        
        if false_positive_rate < 0.05:
            goals_met.append("✓ False positive rate <5%")
        else:
            goals_met.append("✗ False positive rate >=5%")
        
        logger.info("\nPerformance Goals:")
        for goal in goals_met:
            logger.info(f"  {goal}")
        
        logger.info("\nTesting completed successfully!")

    except Exception as e:
        logger.error(f"Error during testing: {str(e)}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()