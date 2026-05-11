"""
Dataset-Specific Spatial Autoencoder for Anomaly Detection
This class can load and use different trained models based on the dataset or anomaly type
"""

import tensorflow as tf
from tensorflow.keras import layers, Model
import numpy as np
import cv2
import logging
import os
import json

logger = logging.getLogger(__name__)


class DatasetSpecificAutoencoder:
    """
    Spatial Autoencoder that can use different trained models based on the dataset or context.
    This allows for specialized models trained on different datasets to be used for specific anomaly types.
    """
    
    def __init__(self, input_shape=(224, 224, 3), latent_dim=128):
        """
        Initialize the Dataset-Specific Autoencoder.
        
        Args:
            input_shape (tuple): Shape of input frames (height, width, channels)
            latent_dim (int): Dimension of the latent space
        """
        self.input_shape = input_shape
        self.latent_dim = latent_dim
        self.models = {}  # Dictionary to store different trained models
        self.active_model = None
        self.active_model_name = None
        self.class_names = ['normal', 'violence', 'abandoned_object', 'suspicious_activity']
        
        # Initialize and load all available models
        self._load_all_models()
    
    def _load_all_models(self):
        """
        Load all available trained models from the trained_models directory
        """
        trained_models_dir = os.path.join('media', 'trained_models')
        
        if not os.path.exists(trained_models_dir):
            logger.warning(f"Trained models directory does not exist: {trained_models_dir}")
            # Build a default model as fallback
            self._build_default_model()
            self.active_model_type = 'dual_output'
            self.active_model_name = 'default'
            logger.info("Default model built successfully")
            return
        
        # Look for specific old working model first, then other models
        # Prioritize known working model files over newly trained ones
        all_model_files = [f for f in os.listdir(trained_models_dir) if 
                      f.endswith('.h5') and 'spatial_autoencoder' in f]
        
        # Define priority order for known working models
        priority_models = []
        other_models = []
        
        for model_file in all_model_files:
            # Prioritize older working models that were trained correctly on normal data only
            if ('spatial_autoencoder_avenue.h5' == model_file or 
                'spatial_autoencoder_ucsd.h5' == model_file or
                'spatial_autoencoder_aboda.h5' == model_file or
                'spatial_autoencoder_scvd.h5' == model_file or
                'spatial_autoencoder.h5' == model_file or 
                'spatial_autoencoder_400frames.h5' == model_file):
                priority_models.append(model_file)
            else:
                other_models.append(model_file)
        
        # Process priority models first
        model_files = priority_models + other_models
        
        logger.info(f"Found {len(all_model_files)} spatial autoencoder models, processing in priority order: {model_files}")
        
        for model_file in model_files:
            model_path = os.path.join(trained_models_dir, model_file)
            
            try:
                # Load the model
                model = tf.keras.models.load_model(model_path)
                logger.info(f"Successfully loaded model from {model_file}")
                
                # Determine model type from filename
                if 'avenue' in model_file:
                    model_key = 'avenue'
                elif 'ucsd' in model_file:
                    model_key = 'ucsd'
                elif 'aboda' in model_file:
                    model_key = 'aboda'
                elif 'scvd' in model_file:
                    model_key = 'scvd'
                elif '4class' in model_file:
                    model_key = '4class'
                else:
                    model_key = 'general'
                            
                # Check model architecture to determine if it's dual-output or single-output
                if hasattr(model, 'outputs') and len(model.outputs) == 2:
                    model_type = 'dual_output'
                else:
                    model_type = 'single_output'
                            
                # Store both the model and its type
                self.models[model_key] = {
                    'model': model,
                    'type': model_type
                }
                logger.info(f"Loaded {model_key} model ({model_type}) with {len(model.outputs)} output(s)")
                
                # Only load the first priority model to ensure we use the old working one
                if model_file in priority_models:
                    logger.info(f"Loaded priority model {model_file}, stopping further model loading")
                    break
                
            except Exception as e:
                logger.error(f"Failed to load model {model_file}: {str(e)}")
        
        # Set default model if any were loaded
        if self.models:
            first_model_key = next(iter(self.models))
            self.active_model = self.models[first_model_key]['model']
            self.active_model_type = self.models[first_model_key]['type']
            self.active_model_name = first_model_key
            logger.info(f"Set default model to {first_model_key}")
        else:
            logger.warning("No models were loaded, building a default model")
            # Build a default model as fallback
            self._build_default_model()
            self.active_model_type = 'dual_output'
            self.active_model_name = 'default'
            logger.info("Default model built successfully")
        
        # Add method to build default model if needed
    def _build_default_model(self):
        """
        Build a default model when no trained models are available.
        """
        from tensorflow.keras import layers, Model
        import tensorflow as tf
        
        try:
            # Build encoder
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
            
            # Classification head
            classification_input = layers.Input(shape=(self.latent_dim,))
            x = layers.Dense(256, activation='relu')(classification_input)
            x = layers.Dropout(0.3)(x)
            x = layers.Dense(128, activation='relu')(x)
            x = layers.Dropout(0.3)(x)
            classification_output = layers.Dense(4, activation='softmax', name='classification_output')(x)
            classification_model = Model(classification_input, classification_output, name='classification_head')
            
            # Combine encoder and decoder
            encoded_features = encoder(inputs)
            decoded_output = decoder(encoded_features)
            classification_output_final = classification_model(encoded_features)
            
            # Create the full model
            self.active_model = Model(inputs, [decoded_output, classification_output_final], name='default_spatial_autoencoder')
            
            # Compile the model
            self.active_model.compile(
                optimizer='adam',
                loss=['mse', 'categorical_crossentropy'],
                loss_weights=[1.0, 0.5],
                run_eagerly=False
            )
            
            logger.info("Default model built successfully")
            
        except Exception as e:
            logger.error(f"Error building default model: {str(e)}")
            # Fallback: create a minimal working model
            self._build_minimal_model()
            
    def _build_minimal_model(self):
        """
        Build a minimal working model as a last resort.
        """
        from tensorflow.keras import layers, Model
        import tensorflow as tf
        
        try:
            inputs = layers.Input(shape=self.input_shape)
            x = layers.Conv2D(16, (3, 3), activation='relu', padding='same')(inputs)
            x = layers.MaxPooling2D((2, 2), padding='same')(x)
            x = layers.Conv2D(8, (3, 3), activation='relu', padding='same')(x)
            x = layers.MaxPooling2D((2, 2), padding='same')(x)
            x = layers.Flatten()(x)
            x = layers.Dense(64, activation='relu')(x)
            
            # Reconstruction output
            reconstruction = layers.Dense(self.input_shape[0] * self.input_shape[1] * self.input_shape[2], activation='sigmoid')(x)
            reconstruction = layers.Reshape(self.input_shape)(reconstruction)
            
            # Classification output
            classification = layers.Dense(4, activation='softmax')(x)
            
            self.active_model = Model(inputs, [reconstruction, classification])
            
            self.active_model.compile(
                optimizer='adam',
                loss=['mse', 'categorical_crossentropy'],
                loss_weights=[1.0, 0.5],
                run_eagerly=False
            )
            
            logger.info("Minimal model built successfully")
        
        except Exception as e:
            logger.error(f"Error building minimal model: {str(e)}")
            # If all else fails, we'll handle it in predict_anomaly
            self.active_model = None
            raise ValueError("Could not build any model, even minimal one")
        
        # Look for all spatial autoencoder models
        model_files = [f for f in os.listdir(trained_models_dir) if 
                      f.endswith('.h5') and 'spatial_autoencoder' in f]
        
        logger.info(f"Found {len(model_files)} spatial autoencoder models to load: {model_files}")
        
        for model_file in model_files:
            model_path = os.path.join(trained_models_dir, model_file)
            
            try:
                # Load the model
                model = tf.keras.models.load_model(model_path)
                logger.info(f"Successfully loaded model from {model_file}")
                
                # Determine model type from filename
                if 'avenue' in model_file:
                    model_key = 'avenue'
                elif 'ucsd' in model_file:
                    model_key = 'ucsd'
                elif 'aboda' in model_file:
                    model_key = 'aboda'
                elif 'scvd' in model_file:
                    model_key = 'scvd'
                elif '4class' in model_file:
                    model_key = '4class'
                else:
                    model_key = 'general'
                            
                # Check model architecture to determine if it's dual-output or single-output
                if hasattr(model, 'outputs') and len(model.outputs) == 2:
                    model_type = 'dual_output'
                else:
                    model_type = 'single_output'
                            
                # Store both the model and its type
                self.models[model_key] = {
                    'model': model,
                    'type': model_type
                }
                logger.info(f"Loaded {model_key} model ({model_type}) with {len(model.outputs)} output(s)")
                
            except Exception as e:
                logger.error(f"Failed to load model {model_file}: {str(e)}")
        
        # Set default model if any were loaded
        if self.models:
            first_model_key = next(iter(self.models))
            self.active_model = self.models[first_model_key]['model']
            self.active_model_type = self.models[first_model_key]['type']
            self.active_model_name = first_model_key
            logger.info(f"Set default model to {first_model_key}")
        else:
            logger.warning("No models were loaded, building a default model")
            # Build a default model as fallback
            self._build_default_model()
            self.active_model_type = 'dual_output'
            self.active_model_name = 'default'
            logger.info("Default model built successfully")
    
    def set_active_model(self, model_name):
        """
        Set the active model to use for inference
        
        Args:
            model_name (str): Name of the model to use ('avenue', 'ucsd', 'aboda', 'scvd', '4class', 'general')
        """
        if model_name in self.models:
            self.active_model = self.models[model_name]['model']
            self.active_model_type = self.models[model_name]['type']
            self.active_model_name = model_name
            logger.info(f"Set active model to {model_name}")
            return True
        else:
            logger.warning(f"Model {model_name} not found. Available models: {list(self.models.keys())}")
            return False
    
    def get_available_models(self):
        """
        Get list of available models
        
        Returns:
            list: List of available model names
        """
        return list(self.models.keys())
    
    def preprocess_frame(self, frame):
        """
        Preprocess a video frame for model input.
        
        Args:
            frame (np.ndarray): Input frame
            
        Returns:
            np.ndarray: Preprocessed frame
        """
        # Dynamically determine the correct input shape from the active model
        if self.active_model is not None and hasattr(self.active_model, 'input_shape'):
            # Get the model's expected input shape
            model_input_shape = self.active_model.input_shape
            if len(model_input_shape) == 4:  # (None, height, width, channels)
                target_height, target_width = model_input_shape[1], model_input_shape[2]
            else:
                target_height, target_width = self.input_shape[0], self.input_shape[1]  # fallback to default
        else:
            target_height, target_width = self.input_shape[0], self.input_shape[1]
        
        # Resize frame to model input size
        resized = cv2.resize(frame, (target_width, target_height))
        
        # Convert BGR to RGB if needed
        if len(resized.shape) == 3 and resized.shape[2] == 3:
            if not (resized[:, :, 0] == resized[:, :, 2]).all():  # Check if BGR
                rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
            else:
                rgb = resized
        else:
            rgb = resized
        
        # Normalize pixel values to [0, 1]
        normalized = rgb.astype(np.float32) / 255.0
        
        return normalized
    
    def predict_anomaly(self, frame, threshold=0.0005):  # Lowered threshold for more sensitivity
        """
        Predict if a frame contains an anomaly using the active model.
        
        Args:
            frame (np.ndarray): Input frame
            threshold (float): Reconstruction error threshold for anomaly detection
            
        Returns:
            tuple: (is_anomaly, confidence_score, reconstructed_frame, activity_classification)
        """
        if self.active_model is None:
            raise ValueError("No active model set. Load a model first.")
        
        # Preprocess frame
        processed_frame = self.preprocess_frame(frame)
        processed_frame = np.expand_dims(processed_frame, axis=0)  # Add batch dimension
        
        try:
            # Get outputs from the active model
            if self.active_model_type == 'dual_output':  # Dual output model (autoencoder + classification)
                reconstruction_output, classification_output = self.active_model.predict(processed_frame)
                
                # Extract reconstructed frame and classification probabilities
                reconstructed = reconstruction_output[0]
                class_probs = classification_output[0]
                
                # Calculate reconstruction error
                reconstruction_error = np.mean(np.square(processed_frame[0] - reconstructed))
                            
                # Get the predicted activity class and its confidence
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
                    confidence_score = max(confidence_score, 0.05)  # Increased minimum confidence
                    confidence_score = min(confidence_score, 0.95)  # Maximum confidence
                            
                # Define activity class names (4-class system)
                activity_classes = [
                    'Normal',
                    'Violence', 
                    'Abandoned Object',
                    'Suspicious Activity'
                ]
                            
                predicted_activity = activity_classes[predicted_class_idx]
                            
                logger.debug(f"Is anomaly: {is_anomaly}, confidence: {confidence_score}")
                logger.debug(f"Predicted activity: {predicted_activity} with confidence: {predicted_class_confidence:.3f}")
                            
                return is_anomaly, confidence_score, reconstructed, (predicted_activity, predicted_class_confidence)
            
            else:  # Single output model (just autoencoder)
                reconstructed = self.active_model.predict(processed_frame)
                
                # Calculate reconstruction error
                reconstruction_error = np.mean(np.square(processed_frame[0] - reconstructed[0]))
                
                # Determine if it's an anomaly based on reconstruction error
                is_anomaly = reconstruction_error > threshold
                
                # Convert reconstruction error to confidence score
                max_expected_error = 0.05  # Increased to allow for higher confidence scores
                confidence_score = min(reconstruction_error / max_expected_error, 1.0)
                
                # Ensure confidence is 0 for normal frames and properly scaled for anomalies
                if not is_anomaly:
                    confidence_score = 0.0
                else:
                    confidence_score = max(confidence_score, 0.05)  # Increased minimum confidence
                    confidence_score = min(confidence_score, 0.95)  # Maximum confidence
                
                # For single output models, return generic classification
                return is_anomaly, confidence_score, reconstructed[0], ('Unknown', 0.0)
        
        except Exception as e:
            logger.error(f"Error during prediction: {str(e)}")
            # Return safe defaults
            return False, 0.0, processed_frame[0], ('Normal', 0.0)
    
    def select_best_model_for_frame(self, frame, yolo_results=None):
        """
        Select the most appropriate model for the given frame based on content analysis.
            
        Args:
            frame (np.ndarray): Input frame
            yolo_results (list): Results from YOLO detector with objects and poses
            
        Returns:
            str: Model name to use ('avenue', 'ucsd', 'aboda', 'scvd', '4class', or 'general')
        """
        if yolo_results is None:
            yolo_results = []
            
        # Analyze frame content to determine which model might be best
        person_count = 0
        object_count = 0
        objects = []
            
        for detection in yolo_results:
            if detection.get('class_name') == 'person':
                person_count += 1
            else:
                object_count += 1
                objects.append(detection.get('class_name', 'unknown'))
            
        # Model selection logic based on content
        # Avenue dataset: Good for general surveillance, crowd behavior, normal/abnormal activity
        # UCSD dataset: Good for pedestrian behavior, walking patterns, individual activities
        # Aboda dataset: Good for indoor activities, objects in rooms
        # SCVD dataset: Good for vehicle detection, traffic scenarios
            
        if person_count == 0 and object_count > 0:
            # Scene with objects but no people - likely abandoned object scenario
            if any(obj in ['backpack', 'bag', 'suitcase', 'box'] for obj in objects):
                # Abandoned object detection - use general or 4class model which is trained for this
                return '4class' if '4class' in self.models else 'general'
            else:
                # Other objects - might be from various datasets
                return 'aboda' if 'aboda' in self.models else 'general'
        elif person_count == 1:
            # Single person - UCSD model might be good for individual behavior
            return 'ucsd' if 'ucsd' in self.models else '4class'
        elif person_count > 1:
            # Multiple people - Avenue model might be good for crowd behavior
            if 'fighting' in str(yolo_results) or 'aggressive' in str(yolo_results):
                # Violence detection - use 4class model which is trained for this
                return '4class' if '4class' in self.models else 'avenue'
            else:
                # General crowd behavior
                return 'avenue' if 'avenue' in self.models else '4class'
        else:
            # No objects detected, analyze visual features
            # Calculate some basic statistics about the frame
            gray = cv2.cvtColor(frame, cv2.COLOR_RGB2GRAY)
            variance = cv2.Laplacian(gray, cv2.CV_64F).var()
                
            # High variance might indicate complex scene (like traffic)
            if variance > 1000:
                return 'scvd' if 'scvd' in self.models else '4class'
            else:
                return '4class' if '4class' in self.models else 'general'
        
    def classify_anomaly_type(self, frame, yolo_results=None, preferred_model=None):
        """
        Classify the type of anomaly based on frame and YOLO results.
        This method ensures only 4 specific anomaly types are returned.
            
        Args:
            frame (np.ndarray): Input frame
            yolo_results (list): Results from YOLO detector with objects and poses
            preferred_model (str): Preferred model to use for classification
            
        Returns:
            tuple: (anomaly_type, confidence, description)
        """
        if yolo_results is None:
            yolo_results = []
            
        # Determine which model to use
        model_to_use = None
            
        if preferred_model:
            # Use explicitly provided model
            model_to_use = preferred_model
        else:
            # Auto-select the best model based on frame content
            model_to_use = self.select_best_model_for_frame(frame, yolo_results)
            
        # Switch to selected model if different from current
        original_model = None
        if model_to_use != self.active_model_name:
            original_model = self.active_model_name
            self.set_active_model(model_to_use)
            
        try:
            # Get basic anomaly information using the selected model
            is_anomaly, confidence_score, reconstructed_frame, activity_classification = self.predict_anomaly(frame)
            predicted_activity, activity_confidence = activity_classification
                
            # Ensure we only return one of the 4 allowed anomaly types
            allowed_types = ['normal', 'violence', 'abandoned_object', 'suspicious_activity']
                
            # Map the predicted activity to one of the allowed types
            predicted_activity_lower = predicted_activity.lower().replace('/', '_').replace(' ', '_').replace('-', '_')
                
            if 'normal' in predicted_activity_lower:
                anomaly_type = 'normal'
                final_confidence = max(0.0, min(activity_confidence, 0.99))  # Ensure realistic confidence
                description = f'{model_to_use.upper()} model: Normal activity detected with {final_confidence:.2f} confidence'
            elif 'violence' in predicted_activity_lower or 'fight' in predicted_activity_lower:
                anomaly_type = 'violence'
                final_confidence = max(0.01, min(activity_confidence, 0.99))
                description = f'{model_to_use.upper()} model: Violence detected with {final_confidence:.2f} confidence'
            elif 'abandoned' in predicted_activity_lower or 'object' in predicted_activity_lower:
                anomaly_type = 'abandoned_object'
                final_confidence = max(0.01, min(activity_confidence, 0.99))
                description = f'{model_to_use.upper()} model: Abandoned object detected with {final_confidence:.2f} confidence'
            elif 'suspicious' in predicted_activity_lower or 'activity' in predicted_activity_lower:
                anomaly_type = 'suspicious_activity'
                final_confidence = max(0.01, min(activity_confidence, 0.99))
                description = f'{model_to_use.upper()} model: Suspicious activity detected with {final_confidence:.2f} confidence'
            else:
                # Default to suspicious_activity if not clearly one of the others
                anomaly_type = 'suspicious_activity'
                final_confidence = max(0.01, min(confidence_score, 0.99))
                description = f'{model_to_use.upper()} model: Anomaly detected (classified as suspicious activity) with {final_confidence:.2f} confidence'
                
            # Ensure the anomaly type is in the allowed list
            if anomaly_type not in allowed_types:
                logger.warning(f"Anomaly type '{anomaly_type}' not in allowed types. Defaulting to 'suspicious_activity'.")
                anomaly_type = 'suspicious_activity'
                final_confidence = max(0.01, min(confidence_score, 0.99))
                
            return anomaly_type, final_confidence, description
                
        except Exception as e:
            logger.error(f"Error in classify_anomaly_type: {str(e)}")
            # Return safe defaults ensuring only allowed types are used
            return 'normal', 0.0, f'Error in classification, defaulting to normal (model: {model_to_use})'
            
        finally:
            # Restore original model if we switched
            if original_model and original_model != self.active_model_name:
                self.set_active_model(original_model)
    
    def calculate_anomaly_score(self, frame):
        """
        Calculate anomaly score for a frame (reconstruction error).
        
        Args:
            frame (np.ndarray): Input frame
            
        Returns:
            float: Anomaly score (reconstruction error)
        """
        if self.active_model is None:
            logger.warning("No active model set, returning default anomaly score")
            return 0.0
        
        try:
            # Preprocess frame
            processed_frame = self.preprocess_frame(frame)
            processed_frame = np.expand_dims(processed_frame, axis=0)  # Add batch dimension
            
            # Get reconstruction
            if self.active_model_type == 'dual_output':
                reconstructed = self.active_model.predict(processed_frame)[0]  # Get first output (reconstruction)
            else:
                reconstructed = self.active_model.predict(processed_frame)
            
            # Calculate reconstruction error
            reconstruction_error = np.mean(np.square(processed_frame[0] - reconstructed[0]))
            
            return reconstruction_error
        except Exception as e:
            logger.error(f"Error calculating anomaly score: {str(e)}")
            return 0.0


# For backward compatibility
__all__ = ['DatasetSpecificAutoencoder']