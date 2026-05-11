"""
Django management command to validate trained models
"""

from django.core.management.base import BaseCommand
from ivss_app.ml_models.validate_models import validate_models
import os

class Command(BaseCommand):
    help = 'Validate trained models and provide performance metrics'

    def add_arguments(self, parser):
        parser.add_argument('--dataset-path', type=str, 
                           default=None,
                           help='Path to the test dataset')
        parser.add_argument('--limit', type=int, default=50,
                           help='Maximum number of frames to test')
        parser.add_argument('--save-results', action='store_true',
                           help='Save validation results to file')

    def handle(self, *args, **options):
        self.stdout.write(
            self.style.SUCCESS('Starting model validation...')
        )

        try:
            # Run validation
            results = validate_models(dataset_path=options['dataset_path'])
            
            # Display results
            self.stdout.write(
                self.style.SUCCESS('\n' + '='*50)
            )
            self.stdout.write(
                self.style.SUCCESS('VALIDATION RESULTS')
            )
            self.stdout.write(
                self.style.SUCCESS('='*50)
            )
            
            if results.get('spatial_autoencoder'):
                sa_results = results['spatial_autoencoder']
                self.stdout.write(
                    self.style.SUCCESS('\nSpatial Autoencoder:')
                )
                self.stdout.write(
                    f"  Frames processed: {sa_results['total_frames']}"
                )
                self.stdout.write(
                    f"  Anomalies detected: {sa_results['anomaly_detections']}"
                )
                self.stdout.write(
                    f"  Anomaly rate: {sa_results['anomaly_rate']:.2%}"
                )
                self.stdout.write(
                    f"  Avg reconstruction error: {sa_results['avg_reconstruction_error']:.6f}"
                )
            
            if results.get('yolo_detector'):
                yolo_results = results['yolo_detector']
                self.stdout.write(
                    self.style.SUCCESS('\nYOLO Detector:')
                )
                self.stdout.write(
                    f"  Frames processed: {yolo_results['total_frames']}"
                )
                self.stdout.write(
                    f"  Total detections: {yolo_results['total_detections']}"
                )
                self.stdout.write(
                    f"  Avg detections/frame: {yolo_results['avg_detections_per_frame']:.2f}"
                )
            
            # Save results if requested
            if options['save_results']:
                from django.conf import settings
                import json
                output_path = os.path.join(settings.MEDIA_ROOT, 'validation_results.json')
                try:
                    with open(output_path, 'w') as f:
                        json.dump(results, f, indent=2)
                    self.stdout.write(
                        self.style.SUCCESS(f'\nResults saved to: {output_path}')
                    )
                except Exception as e:
                    self.stdout.write(
                        self.style.ERROR(f'\nFailed to save results: {str(e)}')
                    )
            
            self.stdout.write(
                self.style.SUCCESS('\nValidation completed successfully!')
            )
                
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'Validation failed with error: {str(e)}')
            )