"""
Frame Selection Logic for Anomaly Detection

This module implements intelligent frame selection to identify anomaly segments
and only show the start and end frames of these segments, rather than all frames.
"""
import logging
from typing import List, Dict, Tuple
from django.conf import settings
from ..models import Detection
import os


logger = logging.getLogger(__name__)


class FrameSelector:
    """
    Implements intelligent frame selection logic to identify anomaly segments
    and select only the most representative frames (start and end of segments).
    """
    
    def __init__(self, video_id=None, time_threshold=5.0):
        """
        Initialize the frame selector.
        
        Args:
            video_id: ID of the video being processed (optional)
            time_threshold: Maximum time gap (in seconds) to consider frames as part of the same segment
        """
        self.video_id = video_id
        self.time_threshold = time_threshold  # seconds
        
    def identify_anomaly_segments(self, detections: List[Detection]) -> List[Dict]:
        """
        Identify continuous anomaly segments from a list of detections.
        
        Args:
            detections: List of Detection objects sorted by timestamp
            
        Returns:
            List of segments, each containing start_time, end_time, and associated detections
        """
        if not detections:
            return []
            
        # Sort detections by timestamp to ensure proper ordering
        sorted_detections = sorted(detections, key=lambda x: x.timestamp)
        
        segments = []
        current_segment = None
        
        for detection in sorted_detections:
            if current_segment is None:
                # Start a new segment
                current_segment = {
                    'start_time': detection.timestamp,
                    'end_time': detection.timestamp,
                    'detections': [detection],
                    'anomaly_types': {detection.anomaly_type},
                    'confidence_scores': [detection.confidence]
                }
            else:
                # Check if this detection is part of the current segment
                time_diff = detection.timestamp - current_segment['end_time']
                
                if time_diff <= self.time_threshold:
                    # This detection is part of the current segment
                    current_segment['end_time'] = detection.timestamp
                    current_segment['detections'].append(detection)
                    current_segment['anomaly_types'].add(detection.anomaly_type)
                    current_segment['confidence_scores'].append(detection.confidence)
                else:
                    # This detection starts a new segment
                    segments.append(current_segment)
                    current_segment = {
                        'start_time': detection.timestamp,
                        'end_time': detection.timestamp,
                        'detections': [detection],
                        'anomaly_types': {detection.anomaly_type},
                        'confidence_scores': [detection.confidence]
                    }
        
        # Don't forget the last segment
        if current_segment:
            segments.append(current_segment)
            
        return segments
    
    def select_key_frames(self, segments: List[Dict]) -> List[Detection]:
        """
        Select key frames from each anomaly segment (start and end frames).
        
        Args:
            segments: List of anomaly segments from identify_anomaly_segments
            
        Returns:
            List of selected Detection objects representing key frames
        """
        selected_frames = []
        
        for segment in segments:
            segment_detections = segment['detections']
            
            if len(segment_detections) == 1:
                # If segment has only one frame, include it
                selected_frames.append(segment_detections[0])
            else:
                # Include both start and end frames of the segment
                start_frame = min(segment_detections, key=lambda x: x.timestamp)
                end_frame = max(segment_detections, key=lambda x: x.timestamp)
                
                # Only add if they're different frames
                if start_frame.id != end_frame.id:
                    selected_frames.extend([start_frame, end_frame])
                else:
                    # If start and end are the same frame (rare case), just add once
                    selected_frames.append(start_frame)
        
        # Sort by timestamp to maintain order
        selected_frames = sorted(selected_frames, key=lambda x: x.timestamp)
        return selected_frames
    
    def select_all_frames_in_segments(self, segments: List[Dict]) -> List[Detection]:
        """
        Select all frames from each anomaly segment (from start to end of each segment).
        
        Args:
            segments: List of anomaly segments from identify_anomaly_segments
            
        Returns:
            List of all Detection objects within anomaly segments
        """
        selected_frames = []
        
        for segment in segments:
            # Include all detections in this segment
            selected_frames.extend(segment['detections'])
        
        # Sort by timestamp to maintain order
        selected_frames = sorted(selected_frames, key=lambda x: x.timestamp)
        return selected_frames
    
    def select_frames_for_video(self, video_id) -> List[Detection]:
        """
        Process a video and return only the selected key frames.
        
        Args:
            video_id: ID of the video to process
            
        Returns:
            List of selected Detection objects
        """
        # Get all detections for this video
        all_detections = Detection.objects.filter(
            video_id=video_id
        ).order_by('timestamp')
        
        # Identify anomaly segments
        segments = self.identify_anomaly_segments(list(all_detections))
        
        # Select key frames from each segment
        selected_frames = self.select_key_frames(segments)
        
        logger.info(f"Selected {len(selected_frames)} key frames from {len(all_detections)} total detections in {len(segments)} segments")
        
        return selected_frames
    
    def select_frames_for_time_range(self, start_time: float, end_time: float) -> List[Detection]:
        """
        Select key frames for a specific time range.
        
        Args:
            start_time: Start of time range (in seconds)
            end_time: End of time range (in seconds)
            
        Returns:
            List of selected Detection objects
        """
        # Get all detections in the time range
        all_detections = Detection.objects.filter(
            timestamp__gte=start_time,
            timestamp__lte=end_time
        ).order_by('timestamp')
        
        # Identify anomaly segments
        segments = self.identify_anomaly_segments(list(all_detections))
        
        # Select key frames from each segment
        selected_frames = self.select_key_frames(segments)
        
        logger.info(f"Selected {len(selected_frames)} key frames from {len(all_detections)} total detections in time range {start_time}-{end_time}")
        
        return selected_frames


def get_selected_frames_for_video(video_id):
    """
    Convenience function to get selected frames for a video.
    
    Args:
        video_id: ID of the video to process
        
    Returns:
        List of selected Detection objects
    """
    selector = FrameSelector(video_id=video_id)
    return selector.select_frames_for_video(video_id)


def get_selected_frames_for_time_range(start_time: float, end_time: float):
    """
    Convenience function to get selected frames for a time range.
    
    Args:
        start_time: Start of time range (in seconds)
        end_time: End of time range (in seconds)
        
    Returns:
        List of selected Detection objects
    """
    selector = FrameSelector()
    return selector.select_frames_for_time_range(start_time, end_time)