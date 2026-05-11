"""
Django management command to train Spatial Autoencoder on each dataset separately
"""

import os
import numpy as np
import cv2
import tensorflow as tf
from django.core.management.base import BaseCommand
from django.conf import settings
from tensorflow.keras.optimizers import Adam
from tensorflow.keras import layers, Model
from tensorflow.keras.callbacks import EarlyStopping, ReduceLROnPlateau
import logging
from sklearn.model_selection import train_test_split

logger = logging.getLogger(__name__)


class SpatialAutoencoderSeparate:
    """
    Spatial Autoencoder that can be trained separately on different datasets
    """
    
    def __init__(self, input_shape=(224, 224, 3), latent_dim=128):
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
        
    def _build_encoder(self):
        """
        Build the encoder part of the autoencoder.
        
        Returns:
            tf.keras.Model: Encoder model
        """
        inputs = layers.Input(shape=self.input_shape)
        
        # Encoder with spatial pattern learning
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
        x = layers.Dense(14 * 14 * 256, activation='relu')(encoded_input)
        x = layers.Reshape((14, 14, 256))(x)
        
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
    
    def build_model(self):
        """
        Build the complete autoencoder model.
        """
        # Build encoder
        self.encoder = self._build_encoder()
        
        # Build decoder
        self.decoder = self._build_decoder()
        
        # Combine encoder and decoder
        inputs = layers.Input(shape=self.input_shape)
        encoded = self.encoder(inputs)
        decoded = self.decoder(encoded)
        
        # Create autoencoder model
        self.model = Model(inputs, decoded, name='spatial_autoencoder')
        
        # Compile model
        self.model.compile(
            optimizer=Adam(learning_rate=0.001),
            loss='mse',
            metrics=['mae'],
            run_eagerly=False
        )
        
        print("Spatial Autoencoder model built successfully")
        
    def preprocess_frame(self, frame):
        """
        Preprocess a video frame for model input.
        
        Args:
            frame (np.ndarray): Input frame
            
        Returns:
            np.ndarray: Preprocessed frame
        """
        # Resize frame to model input size
        resized = cv2.resize(frame, (self.input_shape[1], self.input_shape[0]))
        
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
    
    def train(self, train_data, val_data=None, epochs=30, batch_size=32):
        """
        Train the Spatial Autoencoder model.
        
        Args:
            train_data (np.ndarray): Training frames
            val_data (np.ndarray): Validation frames
            epochs (int): Number of training epochs
            batch_size (int): Batch size for training
            
        Returns:
            History: Training history
        """
        if self.model is None:
            self.build_model()
        
        # Define callbacks
        early_stopping = EarlyStopping(
            monitor='val_loss',
            patience=10,
            restore_best_weights=True
        )
        
        reduce_lr = ReduceLROnPlateau(
            monitor='val_loss',
            factor=0.2,
            patience=5,
            min_lr=0.0001
        )
        
        # Prepare validation data
        validation_data = None
        if val_data is not None:
            validation_data = (val_data, val_data)  # Input and target are the same for autoencoder
        
        # Train the model
        history = self.model.fit(
            train_data, train_data,  # Autoencoder: input == target
            validation_data=validation_data,
            epochs=epochs,
            batch_size=batch_size,
            callbacks=[early_stopping, reduce_lr],
            shuffle=True,
            verbose=1
        )
        
        print(f"Model trained for {epochs} epochs")
        return history
    
    def save_model(self, filepath):
        """
        Save the trained model.
        
        Args:
            filepath (str): Path to save the model
        """
        self.model.save(filepath)
        print(f"Model saved to {filepath}")
    
    def load_model(self, filepath):
        """
        Load a trained model.
        
        Args:
            filepath (str): Path to the saved model
        """
        self.model = tf.keras.models.load_model(filepath)
        print(f"Model loaded from {filepath}")


def extract_frames_from_video(video_path, interval=2, target_size=(224, 224)):
    """
    Extract frames from a video at specified intervals.
    
    Args:
        video_path (str): Path to video file
        interval (int): Extract every N frames
        target_size (tuple): Target size for frames
        
    Returns:
        list: List of extracted frames
    """
    frames = []
    cap = cv2.VideoCapture(video_path)
    
    if not cap.isOpened():
        print(f"Could not open video: {video_path}")
        return frames
    
    fps = cap.get(cv2.CAP_PROP_FPS)
    frame_interval = int(fps * interval)  # Convert seconds to frames
    
    frame_count = 0
    extracted_count = 0
    
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        
        if frame_count % frame_interval == 0:
            # Resize frame to target size
            resized_frame = cv2.resize(frame, target_size)
            frames.append(resized_frame)
            extracted_count += 1
        
        frame_count += 1
    
    cap.release()
    print(f"Extracted {extracted_count} frames from {video_path}")
    return frames


def load_avenue_dataset(avenue_path, target_size=(224, 224)):
    """
    Load Avenue dataset frames.
    
    Args:
        avenue_path (str): Path to Avenue Dataset
        target_size (tuple): Target size for frames
        
    Returns:
        list: List of frames from Avenue dataset
    """
    frames = []
    
    # Load training videos from Avenue Dataset
    training_videos_path = os.path.join(avenue_path, 'Avenue_Dataset', 'training_videos')
    if os.path.exists(training_videos_path):
        video_files = [f for f in os.listdir(training_videos_path) if f.endswith(('.mp4', '.avi', '.mov'))]
        
        for video_file in video_files:
            video_path = os.path.join(training_videos_path, video_file)
            extracted_frames = extract_frames_from_video(video_path, interval=5, target_size=target_size)
            frames.extend(extracted_frames)
    
    return frames


def load_ucsd_dataset(ucsd_path, target_size=(224, 224)):
    """
    Load UCSD dataset frames.
    
    Args:
        ucsd_path (str): Path to UCSD Dataset
        target_size (tuple): Target size for frames
        
    Returns:
        list: List of frames from UCSD dataset
    """
    frames = []
    
    # Load training data from both ped1 and ped2
    for ped_dir in ['ped1', 'ped2']:
        ped_path = os.path.join(ucsd_path, ped_dir, 'training', 'frames')
        if os.path.exists(ped_path):
            # In UCSD dataset, training frames are stored in subdirectories with images
            subdirs = [d for d in os.listdir(ped_path) if os.path.isdir(os.path.join(ped_path, d))]
            
            for subdir in subdirs:
                subdir_path = os.path.join(ped_path, subdir)
                image_files = [f for f in os.listdir(subdir_path) if f.lower().endswith(('.jpg', '.png', '.bmp', '.jpeg'))]
                
                for img_file in image_files[:50]:  # Limit to first 50 images per subdirectory to avoid too much data
                    img_path = os.path.join(subdir_path, img_file)
                    frame = cv2.imread(img_path)
                    if frame is not None:
                        frame_resized = cv2.resize(frame, target_size)
                        frames.append(frame_resized)
    
    return frames


def load_aboda_dataset(aboda_path, target_size=(224, 224)):
    """
    Load Aboda dataset frames.
    
    Args:
        aboda_path (str): Path to Aboda Dataset
        target_size (tuple): Target size for frames
        
    Returns:
        list: List of frames from Aboda dataset
    """
    frames = []
    
    # Load all video files from Aboda dataset
    video_files = [f for f in os.listdir(aboda_path) if f.endswith(('.mp4', '.avi', '.mov'))]
    
    for video_file in video_files:
        video_path = os.path.join(aboda_path, video_file)
        extracted_frames = extract_frames_from_video(video_path, interval=3, target_size=target_size)
        frames.extend(extracted_frames)
    
    return frames


def load_scvd_dataset(scvd_path, target_size=(224, 224)):
    """
    Load SCVD dataset frames.
    
    Args:
        scvd_path (str): Path to SCVD Dataset
        target_size (tuple): Target size for frames
        
    Returns:
        list: List of frames from SCVD dataset
    """
    frames = []
    
    # Check both subdirectories in SCVD
    for subdir in ['SCVD_converted', 'SCVD_converted_sec_split']:
        subdir_path = os.path.join(scvd_path, subdir)
        if os.path.exists(subdir_path):
            # Look for video files in subdirectories
            for root, dirs, files in os.walk(subdir_path):
                for file in files:
                    if file.endswith(('.mp4', '.avi', '.mov')):
                        video_path = os.path.join(root, file)
                        extracted_frames = extract_frames_from_video(video_path, interval=3, target_size=target_size)
                        frames.extend(extracted_frames)
    
    return frames


class Command(BaseCommand):
    help = 'Train Spatial Autoencoder on each dataset separately'

    def add_arguments(self, parser):
        parser.add_argument('--dataset', type=str, default='all',
                           help='Dataset to train on (avenue, ucsd, aboda, scvd, all)')
        parser.add_argument('--epochs', type=int, default=30,
                           help='Number of epochs to train (default: 30)')
        parser.add_argument('--batch-size', type=int, default=32,
                           help='Batch size for training (default: 32)')
        parser.add_argument('--input-size', type=int, default=224,
                           help='Input size for model (default: 224)')

    def handle(self, *args, **options):
        dataset = options['dataset']
        epochs = options['epochs']
        batch_size = options['batch_size']
        input_size = options['input_size']
        
        self.stdout.write(
            self.style.SUCCESS(f'Starting Spatial Autoencoder training on {dataset} dataset(s)...')
        )
        
        # Define dataset paths
        datasets_path = os.path.join(settings.BASE_DIR, 'datasets')
        
        # Define which datasets to train on
        if dataset == 'all':
            datasets_to_train = ['avenue', 'ucsd', 'aboda', 'scvd']
        else:
            datasets_to_train = [dataset]
        
        # Train on each dataset separately
        for dataset_name in datasets_to_train:
            self.stdout.write(
                self.style.SUCCESS(f'Training on {dataset_name} dataset...')
            )
            
            # Load dataset
            dataset_path = os.path.join(datasets_path, dataset_name)
            if not os.path.exists(dataset_path):
                self.stdout.write(
                    self.style.ERROR(f'Dataset {dataset_name} not found at {dataset_path}')
                )
                continue
            
            # Load frames based on dataset type
            if dataset_name == 'avenue':
                frames = load_avenue_dataset(dataset_path, target_size=(input_size, input_size))
            elif dataset_name == 'ucsd':
                frames = load_ucsd_dataset(dataset_path, target_size=(input_size, input_size))
            elif dataset_name == 'aboda':
                frames = load_aboda_dataset(dataset_path, target_size=(input_size, input_size))
            elif dataset_name == 'scvd':
                frames = load_scvd_dataset(dataset_path, target_size=(input_size, input_size))
            else:
                self.stdout.write(
                    self.style.ERROR(f'Unknown dataset: {dataset_name}')
                )
                continue
            
            if len(frames) == 0:
                self.stdout.write(
                    self.style.WARNING(f'No frames found for {dataset_name} dataset')
                )
                continue
            
            # Convert frames to numpy array and normalize
            data = np.array(frames, dtype=np.float32) / 255.0
            print(f"Loaded {len(frames)} frames from {dataset_name} dataset")
            
            # Split data into train and validation
            if len(data) > 1:
                train_data, val_data = train_test_split(data, test_size=0.2, random_state=42)
            else:
                train_data = data
                val_data = None
            
            print(f"Training data shape: {train_data.shape}")
            if val_data is not None:
                print(f"Validation data shape: {val_data.shape}")
            
            # Initialize and train model
            autoencoder = SpatialAutoencoderSeparate(
                input_shape=(input_size, input_size, 3),
                latent_dim=128
            )
            
            # Build and train the model
            autoencoder.build_model()
            
            history = autoencoder.train(
                train_data=train_data,
                val_data=val_data,
                epochs=epochs,
                batch_size=batch_size
            )
            
            # Save the trained model with dataset-specific name
            trained_models_dir = os.path.join(settings.MEDIA_ROOT, 'trained_models')
            os.makedirs(trained_models_dir, exist_ok=True)
            
            model_filename = f'spatial_autoencoder_{dataset_name}.h5'
            model_path = os.path.join(trained_models_dir, model_filename)
            
            autoencoder.save_model(model_path)
            
            self.stdout.write(
                self.style.SUCCESS(f'Model trained and saved for {dataset_name} dataset: {model_path}')
            )
        
        self.stdout.write(
            self.style.SUCCESS('All dataset training completed successfully!')
        )