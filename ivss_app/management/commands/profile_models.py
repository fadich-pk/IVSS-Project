"""
Django management command to profile model performance
"""

from django.core.management.base import BaseCommand
from ivss_app.ml_models.profile_performance import profile_models

class Command(BaseCommand):
    help = 'Profile model performance and measure inference speed'

    def add_arguments(self, parser):
        parser.add_argument('--iterations', type=int, default=10,
                           help='Number of iterations to test (default: 10)')

    def handle(self, *args, **options):
        self.stdout.write(
            self.style.SUCCESS('Starting model performance profiling...')
        )

        try:
            # Run profiling
            results = profile_models(num_iterations=options['iterations'])
            
            # Display results
            self.stdout.write(
                self.style.SUCCESS('\n' + '='*50)
            )
            self.stdout.write(
                self.style.SUCCESS('PERFORMANCE PROFILING RESULTS')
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
                    f"  Iterations: {sa_results['iterations']}"
                )
                self.stdout.write(
                    f"  Avg inference time: {sa_results['avg_inference_time']*1000:.2f} ms"
                )
                self.stdout.write(
                    f"  Std inference time: {sa_results['std_inference_time']*1000:.2f} ms"
                )
                self.stdout.write(
                    f"  Estimated FPS: {sa_results['fps']:.2f}"
                )
            
            if results.get('yolo_detector'):
                yolo_results = results['yolo_detector']
                self.stdout.write(
                    self.style.SUCCESS('\nYOLO Detector:')
                )
                self.stdout.write(
                    f"  Iterations: {yolo_results['iterations']}"
                )
                self.stdout.write(
                    f"  Detection - Avg time: {yolo_results['detection']['avg_inference_time']*1000:.2f} ms, FPS: {yolo_results['detection']['fps']:.2f}"
                )
                self.stdout.write(
                    f"  Tracking - Avg time: {yolo_results['tracking']['avg_inference_time']*1000:.2f} ms, FPS: {yolo_results['tracking']['fps']:.2f}"
                )
            
            self.stdout.write(
                self.style.SUCCESS('\nPerformance profiling completed successfully!')
            )
                
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'Performance profiling failed with error: {str(e)}')
            )