# IVSS - Intelligent Video Surveillance System

## Overview
IVSS (Intelligent Video Surveillance System) is an advanced video surveillance platform that uses machine learning and computer vision techniques to detect anomalies and potential security threats in real-time video feeds. The system combines spatial autoencoder-based anomaly detection with YOLOv8 object detection to provide comprehensive video analysis capabilities.

## Features
- **Real-time Video Analysis**: Process live video feeds and uploaded videos for anomaly detection
- **Anomaly Detection**: Uses Spatial Autoencoder to identify unusual patterns in video content
- **Object Detection**: Integrates YOLOv8 for identifying and tracking objects in video frames
- **Notification System**: Real-time notifications for video uploads, processing completion, and detections
- **Detection Feedback**: Users can provide feedback on detections to improve system accuracy
- **Web Interface**: Modern UI with surveillance, library, detection, and help sections
- **Live Monitoring**: Real-time monitoring capabilities for continuous surveillance
- **Enhanced Video Preview**: All video formats including AVI now display previews immediately after upload
- **Priority-Based Classification**: Strict hierarchy ensuring violence is never misclassified as suspicious activity

## Architecture
The system follows an ENHANCED dual-model approach with activity classification capabilities:
1. **Spatial Autoencoder (Primary)**: Enhanced to perform activity classification and anomaly detection with improved accuracy
2. **YOLOv8 (Secondary)**: For object detection, pose estimation, and contextual information
3. **Fusion Logic**: Advanced rules that combine activity classification results with object detection to provide accurate, specific anomaly types instead of generic "anomaly" alerts
4. **Priority System**: Strict hierarchy ensuring violence detection takes precedence over other anomaly types

## Technology Stack
- **Backend**: Django with Django REST Framework
- **Frontend**: HTML, CSS, JavaScript with AJAX
- **Database**: MySQL (via XAMPP)
- **Machine Learning**: TensorFlow/Keras, OpenCV, YOLOv8
- **Real-time Communication**: WebSockets (ASGI server)
- **Task Queue**: Celery for background processing

## Installation

### Prerequisites
- Python 3.8+
- MySQL database (XAMPP recommended)
- Node.js (for frontend dependencies)

### Setup
1. Clone the repository:
```bash
git clone <repository-url>
cd IVSS-Project
```

2. Create and activate virtual environment:
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install Python dependencies:
```bash
pip install -r requirements.txt
```

4. Set up the database:
```bash
python manage.py makemigrations
python manage.py migrate
```

5. Create a superuser:
```bash
python manage.py createsuperuser
```

6. Start the development server:
```bash
python manage.py runserver
```

## Usage

### Running the Server
To run the server with WebSocket support:
```bash
# Using the provided batch file
RUN_SERVER_WITH_WEBSOCKETS.bat
```

### Training Models
To train the enhanced spatial autoencoder model with normal human activities:
```bash
python train_spatial_autoencoder_enhanced.py
```

To train the spatial autoencoder model (basic):
```bash
python train_spatial_autoencoder_final.py
```

To train the spatial autoencoder model separately on each dataset:
```bash
python manage.py train_spatial_autoencoder_by_dataset --dataset all
```

To train on a specific dataset:
```bash
python manage.py train_spatial_autoencoder_by_dataset --dataset avenue
```

To train the YOLO model:
```bash
python train_yolo_final.py
```

### Legacy Training Script (Restored)
To use the legacy training script:
```bash
TRAIN_SPATIAL_AUTOENCODER.bat
```

### Testing Models
To test the spatial autoencoder model:
```bash
python test_spatial_autoencoder_final.py
```

To test the YOLO model:
```bash
python test_yolo_final.py
```

### Data Requirements
- **Avenue Dataset**: For normal activity training (registration required)
- **UCSD Anomaly Dataset**: For pedestrian anomaly detection
- **SCVD Dataset**: For voilence anomaly detection
- **Aboda Dataset**: For suspicious activity anomaly detection
- All 4 datasets are used to train the Spatial Autoencoder for anomaly detection

## Project Structure
```
IVSS-Project/
├── accounts/          # User authentication and profiles
├── ivss_app/          # Main application logic
│   ├── ml_models/     # Machine learning models (Spatial Autoencoder, YOLO)
│   └── management/    # Django management commands
├── ivss_backend/      # Django settings and configuration
├── media/             # User uploaded content
│   └── trained_models/ # Trained Spatial Autoencoder models
├── ivss_app/ml_models/ # ML model implementations and pre-trained YOLO models
├── static/            # Static assets (CSS, JS, images)
├── templates/         # HTML templates
└── datasets/          # Training datasets (not included in repo)
```

## Machine Learning Models

### Spatial Autoencoder
- Enhanced to perform dual tasks: anomaly detection and 4-class activity classification
- Detects anomalies through reconstruction error and classifies specific activity types
- Uses Avenue and UCSD datasets for training both reconstruction and classification
- Outputs specific activity types: Normal Activity, Violence/Fighting, Abandoned Object, Suspicious Loitering.

### YOLOv8
- Pre-trained on COCO dataset
- Detects and classifies objects in video frames
- Used in combination with spatial autoencoder for comprehensive detection

## API Endpoints
- `/api/videos/` - Manage video uploads and processing
- `/api/detections/` - View and manage detection results
- `/api/notifications/` - Handle real-time notifications
- `/api/models/` - Model status and management

## Notification System
The system implements a comprehensive notification system with:
- Real-time popups for important events
- Persistent notification menu
- Unread message counters
- Device notifications where supported

## Contributing
1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add some amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## Acknowledgments
- Avenue Dataset for anomaly detection research
- UCSD Anomaly Dataset for pedestrian anomaly detection
- YOLOv8 for object detection capabilities
- Django community for the web framework
