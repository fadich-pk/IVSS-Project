"""
Spatial Autoencoder for Anomaly Detection in Video Surveillance (Primary Model)

This module implements a convolutional autoencoder for detecting anomalies
in video frames. The model learns to reconstruct normal scenes and identifies
anomalies based on reconstruction error.

This is the PRIMARY model in the two-model approach:
- Spatial Autoencoder (Primary model) - decides if frame is abnormal
- YOLOv8 (Secondary model) - checks what objects are in suspicious frames

How Models Work Together:
Step 1 - First Filter (Spatial Autoencoder):
- Spatial Autoencoder checks EVERY frame from video
- Gives each frame an "anomaly score" (0% to 100%)
- If score is LOW (below 85%) → ignore frame (normal activity)
- If score is HIGH (85% or above) → pass to Step 2
"""

import tensorflow as tf
from tensorflow.keras import layers, Model
import numpy as np
import cv2
import logging
import os
import json

logger = logging.getLogger(__name__)

class SpatialAutoencoder:
    """
    Spatial Autoencoder for anomaly detection in video surveillance.
    
    The autoencoder learns to reconstruct normal video frames. During inference,
    high reconstruction error indicates potential anomalies.
    """
    
    def __init__(self, input_shape=(256, 256, 3), latent_dim=128):
        """
        Initialize the Spatial Autoencoder.

        Args:
            input_shape (tuple): Shape of input frames (height, width, channels)
            latent_dim (int): Dimension of the latent space
        """
        self.input_shape = input_shape
        self.latent_dim = latent_dim
        self.model = None
        self.encoder = None
        self.decoder = None
        self._load_or_build_model()
    
    def _build_encoder(self):
        """
        Build the encoder part of the autoencoder.
        
        Returns:
            tf.keras.Model: Encoder model
        """
        inputs = layers.Input(shape=self.input_shape)
        
        # Encoder
        x = layers.Conv2D(32, (3, 3), activation='relu', padding='same')(inputs)
        x = layers.BatchNormalization()(x)
        x = layers.MaxPooling2D((2, 2), padding='same')(x)
        
        x = layers.Conv2D(64, (3, 3), activation='relu', padding='same')(x)
        x = layers.BatchNormalization()(x)
        x = layers.MaxPooling2D((2, 2), padding='same')(x)
        
        x = layers.Conv2D(128, (3, 3), activation='relu', padding='same')(x)
        x = layers.BatchNormalization()(x)
        x = layers.MaxPooling2D((2, 2), padding='same')(x)
        
        x = layers.Conv2D(256, (3, 3), activation='relu', padding='same')(x)
        x = layers.BatchNormalization()(x)
        x = layers.MaxPooling2D((2, 2), padding='same')(x)
        
        # Flatten and dense layers for latent representation
        x = layers.Flatten()(x)
        encoded = layers.Dense(self.latent_dim, activation='relu')(x)
        
        encoder = Model(inputs, encoded, name='encoder')
        return encoder
    
    def _build_decoder(self):
        """
        Build the decoder part of the autoencoder.
        
        Returns:
            tf.keras.Model: Decoder model
        """
        # Decoder input
        encoded_input = layers.Input(shape=(self.latent_dim,))
        
        # Dense layer to reshape
        x = layers.Dense(16 * 16 * 256, activation='relu')(encoded_input)
        x = layers.Reshape((16, 16, 256))(x)
        
        # Decoder
        x = layers.Conv2D(256, (3, 3), activation='relu', padding='same')(x)
        x = layers.UpSampling2D((2, 2))(x)
        
        x = layers.Conv2D(128, (3, 3), activation='relu', padding='same')(x)
        x = layers.UpSampling2D((2, 2))(x)
        
        x = layers.Conv2D(64, (3, 3), activation='relu', padding='same')(x)
        x = layers.UpSampling2D((2, 2))(x)
        
        x = layers.Conv2D(32, (3, 3), activation='relu', padding='same')(x)
        x = layers.UpSampling2D((2, 2))(x)
        
        # Output layer
        decoded = layers.Conv2D(3, (3, 3), activation='sigmoid', padding='same')(x)
        
        decoder = Model(encoded_input, decoded, name='decoder')
        return decoder
    
    def _load_or_build_model(self):
        """
        Load trained model if available, otherwise build a new one.
        """
        # Try to load trained model
        model_filenames = [
            'spatial_autoencoder_400frames.h5',
            'spatial_autoencoder.h5',
            'anomaly_detector.h5'
        ]
        
        # Also check for newer models in the trained_models directory
        # Use relative path for compatibility without Django settings
        trained_models_dir = os.path.join('media', 'trained_models')
        
        # Check if the directory exists and add any .h5 files
        if os.path.exists(trained_models_dir):
            for file in os.listdir(trained_models_dir):
                if file.endswith('.h5') and file not in model_filenames:
                    model_filenames.append(file)
        
        # Try to load each model file in order
        # For now, always build a new model to ensure the new architecture
        # In production, you'd need to handle model versioning properly
        logger.info("Building new Spatial Autoencoder model with classification architecture")
        self._build_model()

    def _build_model(self):
        """
        Build the complete dual-output model (autoencoder + classification).
        """
        # Build encoder (shared between autoencoder and classification)
        self.encoder = self._build_encoder()
        
        # Build decoder for autoencoder
        self.decoder = self._build_decoder()
        
        # Build classification head
        self.classification_head = self._build_classification_head()
        
        # Combine encoder and decoder for autoencoder output
        inputs = layers.Input(shape=self.input_shape)
        encoded = self.encoder(inputs)
        decoded = self.decoder(encoded)
        
        # Get classification from encoded features
        classification_output = self.classification_head(encoded)
        
        # Create model with dual outputs
        self.model = Model(inputs, [decoded, classification_output], name='spatial_autoencoder_with_classification')
        
        # Compile model with multiple outputs
        self.model.compile(
            optimizer='adam',
            loss=['mse', 'categorical_crossentropy'],  # Reconstruction loss + classification loss
            loss_weights=[1.0, 0.5],  # Weight reconstruction loss more heavily
            metrics={'spatial_autoencoder_output': 'mae', 'classification_output': 'accuracy'},
            run_eagerly=False
        )
        
        logger.info("Spatial Autoencoder with Classification model built successfully")
    
    def _build_classification_head(self):
        """
        Build the classification head for activity recognition.
        
        Returns:
            tf.keras.Model: Classification model
        """
        # Classification head takes the encoded representation
        encoded_input = layers.Input(shape=(self.latent_dim,))
        
        # Add dense layers for classification
        x = layers.Dense(256, activation='relu')(encoded_input)
        x = layers.Dropout(0.3)(x)
        x = layers.Dense(128, activation='relu')(x)
        x = layers.Dropout(0.3)(x)
        
        # 4 activity classes (normal, violence, abandoned_object, suspicious_activity)
        classification_output = layers.Dense(4, activation='softmax', name='classification_output')(x)
        
        classification_model = Model(encoded_input, classification_output, name='classification_head')
        return classification_model
    
    def train_with_classification(self, normal_data, activity_labels, validation_data=None, epochs=50):
        """
        Train the model with both reconstruction and classification objectives.
        
        Args:
            normal_data: Training data (video frames)
            activity_labels: One-hot encoded activity labels
            validation_data: Validation data
            epochs: Number of training epochs
        """
        # Prepare reconstruction targets (same as inputs)
        reconstruction_targets = normal_data
        
        # Prepare classification targets
        classification_targets = activity_labels
        
        # Create targets dictionary
        targets = {
            'spatial_autoencoder_output': reconstruction_targets,
            'classification_output': classification_targets
        }
        
        # Train the model
        history = self.model.fit(
            normal_data, targets,
            validation_data=validation_data,
            epochs=epochs,
            batch_size=32,
            verbose=1
        )
        
        return history
    
    def preprocess_frame(self, frame):
        """
        Preprocess a video frame for model input.
        
        Args:
            frame (np.ndarray): Input frame
            
        Returns:
            np.ndarray: Preprocessed frame
        """
        # Dynamically determine the correct input shape from the model if available
        if self.model is not None and hasattr(self.model, 'input_shape'):
            # Get the model's expected input shape
            model_input_shape = self.model.input_shape
            if len(model_input_shape) == 4:  # (None, height, width, channels)
                target_height, target_width = model_input_shape[1], model_input_shape[2]
            else:
                target_height, target_width = self.input_shape[0], self.input_shape[1]  # fallback to default
        else:
            target_height, target_width = self.input_shape[0], self.input_shape[1]
        
        # Resize frame to model input size
        resized = cv2.resize(frame, (target_width, target_height))
        
        # Convert BGR to RGB
        if len(resized.shape) == 3 and resized.shape[2] == 3:
            rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
        else:
            rgb = resized
        
        # Normalize pixel values to [0, 1]
        normalized = rgb.astype(np.float32) / 255.0
        
        return normalized
    
    def train(self, train_frames, validation_frames=None, epochs=50, batch_size=32):
        """
        Train the autoencoder model.
        
        Args:
            train_frames (np.ndarray): Training frames
            validation_frames (np.ndarray): Validation frames (optional)
            epochs (int): Number of training epochs
            batch_size (int): Batch size for training
            
        Returns:
            History: Training history
        """
        # Preprocess frames
        train_data = np.array([self.preprocess_frame(frame) for frame in train_frames])
        
        if validation_frames is not None:
            val_data = np.array([self.preprocess_frame(frame) for frame in validation_frames])
        else:
            val_data = None
        
        # Train the model
        history = self.model.fit(
            train_data, train_data,  # Autoencoder: input == target
            validation_data=(val_data, val_data) if val_data is not None else None,
            epochs=epochs,
            batch_size=batch_size,
            shuffle=True,
            verbose=1
        )
        
        logger.info(f"Model trained for {epochs} epochs")
        return history
    
    def predict_anomaly(self, frame, threshold=0.0005):  # Lowered threshold for more sensitivity
        """
        Predict if a frame contains an anomaly using both reconstruction error and activity classification.

        Args:
            frame (np.ndarray): Input frame
            threshold (float): Reconstruction error threshold for anomaly detection

        Returns:
            tuple: (is_anomaly, confidence_score, reconstructed_frame, activity_classification)
        """
        import logging
        logger = logging.getLogger(__name__)
        logger.info(f"SpatialAutoencoder.predict_anomaly called with threshold={threshold}")
        # Preprocess frame
        processed_frame = self.preprocess_frame(frame)
        processed_frame = np.expand_dims(processed_frame, axis=0)  # Add batch dimension

        # Get both reconstruction and classification outputs
        reconstruction_output, classification_output = self.model.predict(processed_frame)
        
        # Extract reconstructed frame and classification probabilities
        reconstructed = reconstruction_output[0]
        class_probs = classification_output[0]
        
        # Calculate reconstruction error
        reconstruction_error = np.mean(np.square(processed_frame[0] - reconstructed))
        logger.info(f"Reconstruction error: {reconstruction_error}, threshold: {threshold}")

        # For cases where model may have been incorrectly trained (on abnormal data),
        # we'll also use classification confidence as a secondary indicator
        predicted_class_idx = np.argmax(class_probs)
        predicted_class_confidence = class_probs[predicted_class_idx]
        
        # Determine if it's an anomaly based on reconstruction error
        is_anomaly_from_reconstruction = reconstruction_error > threshold
        
        # Also consider classification results as a secondary indicator
        # If classification is confident about non-normal classes, consider it an anomaly
        non_normal_classes = [1, 2, 3]  # Violence, Abandoned Object, Suspicious Activity
        is_anomaly_from_classification = (predicted_class_idx in non_normal_classes and 
                                        predicted_class_confidence > 0.3)  # Lower threshold for classification
        
        # Final anomaly decision: if either reconstruction or classification indicates anomaly
        is_anomaly = is_anomaly_from_reconstruction or is_anomaly_from_classification
        
        # Convert reconstruction error to confidence score (higher error = higher confidence for anomaly)
        # Normalize confidence to 0-1 range, where 1.0 means very confident anomaly
        # Using a more adaptive approach based on typical reconstruction errors
        max_expected_error = 0.05  # Increased to allow for higher confidence scores
        reconstruction_confidence = min(reconstruction_error / max_expected_error, 1.0)
        
        # Use classification confidence as additional factor
        classification_confidence = predicted_class_confidence if is_anomaly_from_classification else 0.0
        
        # Combine both confidences
        confidence_score = max(reconstruction_confidence, classification_confidence)
        
        # Ensure confidence is 0 for normal frames and properly scaled for anomalies
        if not is_anomaly:
            confidence_score = 0.0
        else:
            # Ensure realistic confidence score (not always 100%)
            confidence_score = max(confidence_score, 0.05)  # Increased minimum confidence
            confidence_score = min(confidence_score, 0.95)  # Maximum confidence

        # Get the predicted activity class and its confidence
        predicted_class_idx = np.argmax(class_probs)
        predicted_class_confidence = class_probs[predicted_class_idx]
        
        # Define activity class names (4-class system)
        activity_classes = [
            'Normal Activity',
            'Violence/Fighting', 
            'Abandoned Object',
            'Suspicious Activity'
        ]
        
        predicted_activity = activity_classes[predicted_class_idx]
        
        logger.info(f"Is anomaly: {is_anomaly}, confidence: {confidence_score}")
        logger.info(f"Predicted activity: {predicted_activity} with confidence: {predicted_class_confidence:.3f}")

        return is_anomaly, confidence_score, reconstructed, (predicted_activity, predicted_class_confidence)
    
    def calculate_anomaly_score(self, frame):
        """
        Calculate anomaly score for a frame (reconstruction error).
        
        Args:
            frame (np.ndarray): Input frame
            
        Returns:
            float: Anomaly score (reconstruction error)
        """
        # Preprocess frame
        processed_frame = self.preprocess_frame(frame)
        processed_frame = np.expand_dims(processed_frame, axis=0)  # Add batch dimension
        
        # Reconstruct frame
        reconstructed = self.model.predict(processed_frame)
        
        # Calculate reconstruction error
        reconstruction_error = np.mean(np.square(processed_frame - reconstructed))
        
        return reconstruction_error
    
    def classify_anomaly_type(self, frame, yolo_results=None):
        """
        Classify the type of anomaly based on frame and YOLO results.
        This method ensures only 4 specific anomaly types are returned.
        
        Args:
            frame (np.ndarray): Input frame
            yolo_results (list): Results from YOLO detector with objects and poses
        
        Returns:
            tuple: (anomaly_type, confidence, description)
        """
        if yolo_results is None:
            yolo_results = []
        
        # Get basic anomaly information
        is_anomaly, confidence_score, reconstructed_frame, activity_classification = self.predict_anomaly(frame)
        predicted_activity, activity_confidence = activity_classification
        
        # Ensure we only return one of the 4 allowed anomaly types
        allowed_types = ['normal', 'violence', 'abandoned_object', 'suspicious_activity']
        
        # Map the predicted activity to one of the allowed types
        predicted_activity_lower = predicted_activity.lower().replace('/', '_').replace(' ', '_').replace('-', '_')
        
        if 'normal' in predicted_activity_lower:
            anomaly_type = 'normal'
            final_confidence = max(0.0, min(activity_confidence, 0.99))  # Ensure realistic confidence
            description = f'Normal activity detected with {final_confidence:.2f} confidence'
        elif 'violence' in predicted_activity_lower or 'fight' in predicted_activity_lower:
            anomaly_type = 'violence'
            final_confidence = max(0.01, min(activity_confidence, 0.99))
            description = f'Violence detected with {final_confidence:.2f} confidence'
        elif 'abandoned' in predicted_activity_lower or 'object' in predicted_activity_lower:
            anomaly_type = 'abandoned_object'
            final_confidence = max(0.01, min(activity_confidence, 0.99))
            description = f'Abandoned object detected with {final_confidence:.2f} confidence'
        elif 'suspicious' in predicted_activity_lower or 'activity' in predicted_activity_lower:
            anomaly_type = 'suspicious_activity'
            final_confidence = max(0.01, min(activity_confidence, 0.99))
            description = f'Suspicious activity detected with {final_confidence:.2f} confidence'
        else:
            # Default to suspicious_activity if not clearly one of the others
            anomaly_type = 'suspicious_activity'
            final_confidence = max(0.01, min(confidence_score, 0.99))
            description = f'Anomaly detected (classified as suspicious activity) with {final_confidence:.2f} confidence'
        
        # Ensure the anomaly type is in the allowed list
        if anomaly_type not in allowed_types:
            logger.warning(f"Anomaly type '{anomaly_type}' not in allowed types. Defaulting to 'suspicious_activity'.")
            anomaly_type = 'suspicious_activity'
            final_confidence = max(0.01, min(confidence_score, 0.99))
        
        return anomaly_type, final_confidence, description
    
    def save_model(self, filepath):
        """
        Save the trained model.
        
        Args:
            filepath (str): Path to save the model
        """
        self.model.save(filepath)
        logger.info(f"Model saved to {filepath}")
    
    def load_model(self, filepath):
        """
        Load a trained model.
        
        Args:
            filepath (str): Path to the saved model
        """
        self.model = tf.keras.models.load_model(filepath)
        logger.info(f"Model loaded from {filepath}")

# For backward compatibility
__all__ = ['SpatialAutoencoder']