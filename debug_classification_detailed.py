#!/usr/bin/env python
"""
Detailed debug script for video classification
"""
import os
import sys
import django

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'ivss_backend.settings')
django.setup()

from ivss_app.models import Video, Detection

def debug_detailed():
    """Debug the video classification process in detail"""
    with open('debug_detailed_output.txt', 'w') as f:
        try:
            # Get the video
            video = Video.objects.get(id='dd70d425-e30a-4cca-8640-50e3d31e1c90')
            f.write(f"Video: {video.title}, file: {video.video_file.path}\n")

            # Check existing detections
            existing_detections = Detection.objects.filter(video=video).order_by('-confidence')
            f.write(f"Existing detections: {existing_detections.count()}\n")

            if existing_detections.exists():
                f.write("Branch: Has existing detections\n")
                # This branch should create overall classification
                anomaly_counts = {}
                total_confidence = 0.0

                for detection in existing_detections:
                    anomaly_type = detection.anomaly_type
                    if anomaly_type not in anomaly_counts:
                        anomaly_counts[anomaly_type] = 0
                    anomaly_counts[anomaly_type] += 1
                    total_confidence += detection.confidence

                predominant_type = max(anomaly_counts.keys(), key=lambda x: anomaly_counts[x])
                avg_confidence = total_confidence / len(existing_detections) if existing_detections else 0.0
                f.write(f"Predominant type: {predominant_type}, avg confidence: {avg_confidence}\n")

                # Create overall classification detection if it doesn't exist
                overall_detection_exists = existing_detections.filter(
                    description__icontains='overall video classification'
                ).exists()
                f.write(f"Overall detection exists: {overall_detection_exists}\n")

                if not overall_detection_exists:
                    f.write("Creating overall classification detection\n")
                    try:
                        detection = Detection.objects.create(
                            video=video,
                            source='uploaded_video',
                            frame_path='',  # No specific frame for overall classification
                            anomaly_type=predominant_type,
                            confidence=min(avg_confidence, 0.99),  # Cap at 99%
                            timestamp=0.0,  # Start of video
                            description=f'Overall video classification: {predominant_type.replace("_", " ").title()} - {anomaly_counts[predominant_type]} detections found',
                            is_false_alarm=False,
                            bounding_box={'x': 0, 'y': 0, 'width': 0, 'height': 0}
                        )
                        f.write(f"Overall classification detection created with ID: {detection.id}\n")
                    except Exception as create_error:
                        f.write(f"Error creating overall detection: {str(create_error)}\n")
                        import traceback
                        f.write(traceback.format_exc())
                else:
                    f.write("Overall classification detection already exists\n")
            else:
                f.write("Branch: No existing detections - analyzing video\n")
                # Get video path and extract a representative frame
                video_path = video.video_file.path
                f.write(f"Video path: {video_path}\n")

                import cv2
                cap = cv2.VideoCapture(video_path)
                f.write(f"VideoCapture opened: {cap.isOpened()}\n")

                if cap.isOpened():
                    # Get middle frame of video for analysis
                    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
                    middle_frame_idx = max(0, total_frames // 2)
                    f.write(f"Total frames: {total_frames}, middle frame: {middle_frame_idx}\n")

                    cap.set(cv2.CAP_PROP_POS_FRAMES, middle_frame_idx)
                    ret, frame = cap.read()
                    f.write(f"Frame read successful: {ret}\n")

                    if ret and frame is not None:
                        f.write("Frame extracted successfully, proceeding with analysis\n")
                        # Initialize ML components for analysis
                        try:
                            from ivss_app.ml_models.dataset_specific_autoencoder import DatasetSpecificAutoencoder
                            from ivss_app.ml_models.yolo_detector import YOLODetector
                            from ivss_app.ml_models.fusion_logic import FusionLogic

                            f.write("Initializing ML components...\n")
                            autoencoder = DatasetSpecificAutoencoder()
                            yolo_detector = YOLODetector(model_size='n', confidence_threshold=0.5)
                            fusion_logic = FusionLogic()
                            f.write("ML components initialized successfully\n")

                            # Analyze the frame
                            height, width = frame.shape[:2]
                            max_dimension = 640
                            if width > height:
                                new_width = max_dimension
                                new_height = int(height * max_dimension / width)
                            else:
                                new_height = max_dimension
                                new_width = int(width * max_dimension / height)

                            processing_frame = cv2.resize(frame, (new_width, new_height), interpolation=cv2.INTER_LINEAR)
                            f.write("Frame resized for processing\n")

                            # Get predictions
                            f.write("Running autoencoder prediction...\n")
                            is_anomaly, confidence, reconstructed_frame, activity_classification = autoencoder.predict_anomaly(processing_frame)
                            f.write(f"Autoencoder prediction: is_anomaly={is_anomaly}, confidence={confidence}\n")

                            f.write("Running YOLO detection...\n")
                            yolo_detections = yolo_detector.detect_objects(frame)
                            f.write(f"YOLO detections: {len(yolo_detections)}\n")

                            # Prepare for fusion logic
                            autoencoder_result = {
                                'is_anomaly': is_anomaly,
                                'confidence_score': confidence,
                                'reconstruction_error': confidence * 0.05,
                                'activity_classification': activity_classification
                            }

                            f.write("Running fusion logic...\n")
                            fusion_result = fusion_logic.is_real_anomaly(autoencoder_result, yolo_detections)
                            f.write(f"Fusion result: {fusion_result}\n")

                            # Determine final classification
                            final_anomaly_type = fusion_result.get('anomaly_type', 'normal')
                            final_confidence = fusion_result.get('confidence', 0.5)

                            # Ensure it's one of the 4 allowed types
                            allowed_types = ['normal', 'violence', 'abandoned_object', 'suspicious_activity']
                            if final_anomaly_type not in allowed_types:
                                final_anomaly_type = 'suspicious_activity'

                            f.write(f"Final classification: {final_anomaly_type}, confidence: {final_confidence}\n")

                            # Create detection record for overall video classification
                            f.write("Creating detection record...\n")
                            detection = Detection.objects.create(
                                video=video,
                                source='uploaded_video',
                                frame_path='',  # No specific frame
                                anomaly_type=final_anomaly_type,
                                confidence=min(final_confidence, 0.99),
                                timestamp=0.0,
                                description=f'Overall video classification: {final_anomaly_type.replace("_", " ").title()} - Video analysis completed',
                                is_false_alarm=False,
                                bounding_box={'x': 0, 'y': 0, 'width': 0, 'height': 0}
                            )
                            f.write(f"Detection created with ID: {detection.id}\n")

                        except Exception as analysis_error:
                            f.write(f"Error during video analysis: {str(analysis_error)}\n")
                            import traceback
                            f.write(traceback.format_exc())
                            # Fallback: classify as normal
                            f.write("Creating fallback detection...\n")
                            detection = Detection.objects.create(
                                video=video,
                                source='uploaded_video',
                                frame_path='',
                                anomaly_type='normal',
                                confidence=0.5,
                                timestamp=0.0,
                                description='Overall video classification: Normal - Analysis completed',
                                is_false_alarm=False,
                                bounding_box={'x': 0, 'y': 0, 'width': 0, 'height': 0}
                            )
                            f.write(f"Fallback detection created with ID: {detection.id}\n")

                    else:
                        f.write("Failed to read frame from video\n")
                        # Create a default normal classification
                        f.write("Creating default detection...\n")
                        detection = Detection.objects.create(
                            video=video,
                            source='uploaded_video',
                            frame_path='',
                            anomaly_type='normal',
                            confidence=0.5,
                            timestamp=0.0,
                            description='Overall video classification: Normal - Could not analyze video',
                            is_false_alarm=False,
                            bounding_box={'x': 0, 'y': 0, 'width': 0, 'height': 0}
                        )
                        f.write(f"Default detection created with ID: {detection.id}\n")

                    cap.release()
                else:
                    f.write("Could not open video file for analysis\n")
                    # Create a default normal classification
                    f.write("Creating default detection for unopenable video...\n")
                    detection = Detection.objects.create(
                        video=video,
                        source='uploaded_video',
                        frame_path='',
                        anomaly_type='normal',
                        confidence=0.5,
                        timestamp=0.0,
                        description='Overall video classification: Normal - Could not analyze video',
                        is_false_alarm=False,
                        bounding_box={'x': 0, 'y': 0, 'width': 0, 'height': 0}
                    )
                    f.write(f"Default detection created with ID: {detection.id}\n")

        except Exception as e:
            f.write(f"Error: {str(e)}\n")
            import traceback
            f.write(traceback.format_exc())

if __name__ == "__main__":
    debug_detailed()
