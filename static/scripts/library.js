// Video Library page specific JavaScript functionality

document.addEventListener('DOMContentLoaded', function() {
    console.log('Video Library page loaded');
    
    // Initialize library page
    initializeLibraryPage();
    
    // Event listeners
    document.getElementById('refreshLibrary').addEventListener('click', loadVideos);
    document.getElementById('deleteAllVideos').addEventListener('click', deleteAllVideos);
    
    // Fullscreen change event listener
    document.addEventListener('fullscreenchange', handleFullscreenChange);
    document.addEventListener('webkitfullscreenchange', handleFullscreenChange);
    document.addEventListener('mozfullscreenchange', handleFullscreenChange);
    document.addEventListener('MSFullscreenChange', handleFullscreenChange);
    
    // Modal event listeners
    const modal = document.getElementById('videoDetailModal');
    const closeModalBtn = modal.querySelector('.close-modal');
    
    closeModalBtn.addEventListener('click', closeModal);
    window.addEventListener('click', function(event) {
        if (event.target === modal) {
            closeModal();
        }
    });
});

// Initialize library page
function initializeLibraryPage() {
    loadVideos();
    
    // Check if we need to refresh after navigating from upload
    if (typeof localStorage !== 'undefined') {
        const shouldRefresh = localStorage.getItem('refreshLibraryOnNavigate');
        if (shouldRefresh === 'true') {
            localStorage.removeItem('refreshLibraryOnNavigate');
            setTimeout(loadVideos, 500); // Refresh after half second
        }
    }
    
    // Listen for video upload events from other pages/tabs
    window.addEventListener('videoUploaded', function(event) {
        setTimeout(loadVideos, 1000); // Refresh after 1 second to allow for processing
    });
    
    // Also check for upload time in localStorage for cross-tab refresh
    if (typeof localStorage !== 'undefined') {
        setInterval(function() {
            const lastUploadTime = localStorage.getItem('lastVideoUploadTime');
            if (lastUploadTime && Date.now() - parseInt(lastUploadTime) < 5000) { // Within last 5 seconds
                loadVideos();
                localStorage.removeItem('lastVideoUploadTime');
            }
        }, 2000); // Check every 2 seconds
    }
}

// Load videos from API
async function loadVideos() {
    try {
        showLoadingMessage();
        const videos = await ivssAPI.getVideos();
        renderVideoGrid(videos);
    } catch (error) {
        console.error('Error loading videos:', error);
        showError('Failed to load videos. Please try again.');
    }
}

// Render video list
function renderVideoGrid(videos) {
    const list = document.getElementById('libraryList');
    
    if (!videos || videos.length === 0) {
        list.innerHTML = '<p class="no-videos-message"><i class="fas fa-video-slash"></i><br>No videos found. Upload a video to get started.</p>';
        return;
    }
    
    const videoItems = videos.map(video => createVideoListItem(video)).join('');
    list.innerHTML = videoItems;
    
    // Add event listeners to video previews for fullscreen and preview loading
    document.querySelectorAll('.video-list-preview').forEach(preview => {
        const videoElement = preview.querySelector('video');
        if (videoElement) {
            // Attempt to load video metadata to ensure preview shows
            videoElement.load();
            
            // Immediately try to generate preview when video metadata is loaded
            videoElement.addEventListener('loadedmetadata', function() {
                // Video metadata is loaded, try to capture a frame for preview
                try {
                    // Create canvas to capture video frame
                    const canvas = document.createElement('canvas');
                    canvas.width = videoElement.videoWidth || 300;
                    canvas.height = videoElement.videoHeight || 200;
                    
                    const ctx = canvas.getContext('2d');
                    // Draw current video frame to canvas
                    ctx.drawImage(videoElement, 0, 0, canvas.width, canvas.height);
                    
                    // Convert to data URL and set as poster
                    const dataUrl = canvas.toDataURL('image/jpeg');
                    videoElement.poster = dataUrl;
                    
                    // Also update the video source to ensure it displays properly
                    videoElement.style.display = 'block';
                } catch (e) {
                    console.log('Could not generate video preview from metadata:', e);
                }
            });
            
            // Set up event to capture a frame for preview when video data is loaded
            videoElement.addEventListener('loadeddata', function() {
                // Video data is loaded, try to capture a frame for preview
                if (videoElement.readyState >= 2) { // HAVE_CURRENT_DATA
                    try {
                        // Create canvas to capture video frame
                        const canvas = document.createElement('canvas');
                        canvas.width = videoElement.videoWidth || 300;
                        canvas.height = videoElement.videoHeight || 200;
                        
                        const ctx = canvas.getContext('2d');
                        // Draw current video frame to canvas
                        ctx.drawImage(videoElement, 0, 0, canvas.width, canvas.height);
                        
                        // Convert to data URL and set as poster
                        const dataUrl = canvas.toDataURL('image/jpeg');
                        videoElement.poster = dataUrl;
                        
                        // Also update the video source to ensure it displays properly
                        videoElement.style.display = 'block';
                    } catch (e) {
                        console.log('Could not generate video preview from data:', e);
                    }
                }
            });
            
            // Also try to set a preview after a short delay if loadeddata doesn't fire
            setTimeout(() => {
                if (videoElement.readyState >= 2 && !videoElement.poster) {
                    try {
                        const canvas = document.createElement('canvas');
                        canvas.width = videoElement.videoWidth || 300;
                        canvas.height = videoElement.videoHeight || 200;
                        
                        const ctx = canvas.getContext('2d');
                        ctx.drawImage(videoElement, 0, 0, canvas.width, canvas.height);
                        
                        const dataUrl = canvas.toDataURL('image/jpeg');
                        videoElement.poster = dataUrl;
                        
                        // Also update the video source to ensure it displays properly
                        videoElement.style.display = 'block';
                    } catch (e) {
                        console.log('Could not generate video preview after timeout:', e);
                    }
                }
            }, 500); // 0.5 second delay
            
            // Additional attempt to ensure preview loads
            setTimeout(() => {
                // Try to set a preview by seeking to a specific time
                if (!videoElement.poster && videoElement.readyState >= 1) { // HAVE_METADATA
                    try {
                        // Seek to 1 second to get a better frame
                        videoElement.currentTime = 1;
                        
                        // Create canvas to capture video frame after seeking
                        const canvas = document.createElement('canvas');
                        canvas.width = videoElement.videoWidth || 300;
                        canvas.height = videoElement.videoHeight || 200;
                        
                        const ctx = canvas.getContext('2d');
                        // Draw current video frame to canvas
                        ctx.drawImage(videoElement, 0, 0, canvas.width, canvas.height);
                        
                        // Convert to data URL and set as poster
                        const dataUrl = canvas.toDataURL('image/jpeg');
                        videoElement.poster = dataUrl;
                        
                        // Also update the video source to ensure it displays properly
                        videoElement.style.display = 'block';
                    } catch (e) {
                        console.log('Could not generate video preview after seeking:', e);
                    }
                }
            }, 1000); // 1 second delay
            
            // More robust preview generation for different video formats
            setTimeout(() => {
                // Try multiple attempts with different time positions
                if (!videoElement.poster && videoElement.readyState >= 1) { // HAVE_METADATA
                    try {
                        // Try different time positions to get a good frame
                        const timePositions = [0.5, 1, 2, 3]; // Different time positions to try
                        
                        for (let i = 0; i < timePositions.length; i++) {
                            const time = timePositions[i];
                            
                            // Create canvas to capture video frame
                            const canvas = document.createElement('canvas');
                            canvas.width = videoElement.videoWidth || 300;
                            canvas.height = videoElement.videoHeight || 200;
                            
                            const ctx = canvas.getContext('2d');
                            // Draw current video frame to canvas
                            ctx.drawImage(videoElement, 0, 0, canvas.width, canvas.height);
                            
                            // Convert to data URL and set as poster
                            const dataUrl = canvas.toDataURL('image/jpeg');
                            
                            // If we got a valid preview, use it
                            if (dataUrl && dataUrl.length > 100) { // Basic check for valid image data
                                videoElement.poster = dataUrl;
                                videoElement.style.display = 'block';
                                break; // Exit the loop if we got a good preview
                            }
                        }
                    } catch (e) {
                        console.log('Could not generate video preview with multiple attempts:', e);
                    }
                }
            }, 1500); // 1.5 second delay
            
            // Final fallback for AVI and other formats - ensure video element is visible
            setTimeout(() => {
                // Make sure the video element is visible and has a fallback poster
                if (!videoElement.poster) {
                    // Create a simple fallback image as base64
                    const fallbackPoster = 'data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIzMjAiIGhlaWdodD0iMjQwIiB2aWV3Qm94PSIwIDAgMzIwIDI0MCI+PHJlY3Qgd2lkdGg9IjMyMCIgaGVpZ2h0PSIyNDAiIGZpbGw9IiNmMGYwZjAiLz48dGV4dCB4PSIxNjAiIHk9IjEyMCIgZm9udC1mYW1pbHk9IkFyaWFsIiBmb250LXNpemU9IjEyIiBmaWxsPSIjNjY2IiB0ZXh0LWFuY2hvcj0ibWlkZGxlIiBkb21pbmFudC1iYXNlbGluZT0ibWlkZGxlIj5WaWRlbyBQcmV2aWV3PC90ZXh0Pjwvc3ZnPg==';
                    videoElement.poster = fallbackPoster;
                    videoElement.style.display = 'block';
                }
            }, 2000); // 2 second delay as final fallback
            
            // Add click event for fullscreen
            preview.addEventListener('click', function(e) {
                e.stopPropagation();
                if (videoElement.requestFullscreen) {
                    videoElement.requestFullscreen();
                } else if (videoElement.webkitRequestFullscreen) {
                    videoElement.webkitRequestFullscreen();
                } else if (videoElement.msRequestFullscreen) {
                    videoElement.msRequestFullscreen();
                }
            });
        }
    });
    
    // Add event listeners to delete buttons
    document.querySelectorAll('.video-delete').forEach(button => {
        button.addEventListener('click', function(e) {
            e.stopPropagation();
            const videoId = this.dataset.videoId;
            deleteVideo(videoId);
        });
    });
}

// Create video list item HTML
function createVideoListItem(video) {
    const uploadTime = new Date(video.upload_time).toLocaleString();
    const fileSize = formatFileSize(video.file_size);
    const duration = formatDuration(video.duration);
    
    return `
        <div class="video-list-item" data-video-id="${video.id}">
            <div class="video-delete" data-video-id="${video.id}">
                <i class="fas fa-times"></i>
            </div>
            <div class="video-list-preview">
                <video controls preload="metadata" muted playsinline poster="" style="display: block;">
                    <source src="${video.video_file}" type="video/mp4">
                    Your browser does not support the video tag.
                </video>
            </div>
            <div class="video-list-info">
                <div class="video-list-title">${video.title}</div>
                <div class="video-list-meta">
                    <span>${uploadTime}</span>
                    <span>${fileSize}</span>
                    <span>${duration}</span>
                </div>
                <span class="video-list-status ${video.status}">${formatStatus(video.status)}</span>
            </div>
        </div>
    `;
}

// Open video details modal
async function openVideoDetails(videoId) {
    try {
        const video = await ivssAPI.getVideo(videoId);
        renderVideoDetails(video);
        document.getElementById('videoDetailModal').style.display = 'flex';
    } catch (error) {
        console.error('Error loading video details:', error);
        showError('Failed to load video details.');
    }
}

// Render video details in modal
function renderVideoDetails(video) {
    document.getElementById('videoDetailTitle').textContent = video.title;
    document.getElementById('videoDetailStatus').textContent = formatStatus(video.status);
    document.getElementById('videoDetailStatus').className = `status-badge ${video.status}`;
    document.getElementById('videoDetailUploadTime').textContent = new Date(video.upload_time).toLocaleString();
    document.getElementById('videoDetailDuration').textContent = formatDuration(video.duration);
    document.getElementById('videoDetailFileSize').textContent = formatFileSize(video.file_size);
    document.getElementById('videoDetailFPS').textContent = video.fps || 'N/A';
    document.getElementById('videoDetailFrames').textContent = video.total_frames || 'N/A';
    
    // Set video source
    const videoPlayer = document.getElementById('videoPlayer');
    videoPlayer.src = video.video_file;
    
    // Update progress bar
    const progressRow = document.getElementById('progressRow');
    const progressFill = document.getElementById('videoDetailProgress');
    
    if (video.status === 'completed' || video.status === 'failed') {
        progressRow.style.display = 'none';
    } else {
        progressRow.style.display = 'flex';
        progressFill.style.width = `${video.processing_progress || 0}%`;
    }
    
    // Set button actions
    document.getElementById('viewDetectionsBtn').onclick = () => viewDetections(video.id);
    document.getElementById('downloadVideoBtn').onclick = () => downloadVideo(video.id);
    document.getElementById('deleteVideoBtn').onclick = () => deleteVideo(video.id);
}

// View detections for a video
function viewDetections(videoId) {
    // Navigate to detections page with video filter
    window.location.href = `/detection?video_id=${videoId}`;
}

// Download video
function downloadVideo(videoId) {
    // This would typically trigger a download via API
    showInfo('Download functionality would be implemented here.');
}

// Delete video
async function deleteVideo(videoId) {
    if (confirm('Are you sure you want to delete this video? This action cannot be undone.')) {
        try {
            // Call API to delete video
            await fetch(`/api/videos/${videoId}/`, {
                method: 'DELETE',
                headers: {
                    'X-CSRFToken': getCSRFToken()
                }
            });
            
            // Reload video list
            loadVideos();
            closeModal();
            // Backend creates notification via WebSocket, no need for frontend notification
        } catch (error) {
            console.error('Error deleting video:', error);
            showError('Failed to delete video.');
        }
    }
}

// Delete all videos
async function deleteAllVideos() {
    if (confirm('Are you sure you want to delete ALL videos? This action cannot be undone.')) {
        try {
            // Call API to delete all videos
            await fetch(`/api/videos/delete_all/`, {
                method: 'DELETE',
                headers: {
                    'X-CSRFToken': getCSRFToken()
                }
            });
            
            // Reload video list
            loadVideos();
            showSuccess('All videos deleted successfully.');
        } catch (error) {
            console.error('Error deleting all videos:', error);
            showError('Failed to delete all videos.');
        }
    }
}

// Handle fullscreen change
function handleFullscreenChange() {
    // This function can be used to handle fullscreen events if needed
    // For now, it's just a placeholder
}

// Close modal
function closeModal() {
    document.getElementById('videoDetailModal').style.display = 'none';
    const videoPlayer = document.getElementById('videoPlayer');
    videoPlayer.pause();
    videoPlayer.src = '';
}

// Filter videos
function filterVideos() {
    // This would filter videos based on search and filter criteria
    // For now, we'll just reload the videos
    loadVideos();
}

// Sort videos
function sortVideos() {
    // This would sort videos based on selected criteria
    // For now, we'll just reload the videos
    loadVideos();
}

// Show loading message
function showLoadingMessage() {
    document.getElementById('libraryList').innerHTML = '<p class="loading-message">Loading videos...</p>';
}

// Helper functions
function formatFileSize(bytes) {
    // Handle null, undefined, NaN, and other falsy values
    if (bytes == null || isNaN(bytes) || bytes <= 0) return 'N/A';
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
}

function formatDuration(seconds) {
    // Handle null, undefined, NaN, and other falsy values
    if (seconds == null || isNaN(seconds) || seconds < 0) return 'N/A';
    const hrs = Math.floor(seconds / 3600);
    const mins = Math.floor((seconds % 3600) / 60);
    const secs = Math.floor(seconds % 60);
    
    if (hrs > 0) {
        return `${hrs}:${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;
    }
    return `${mins}:${secs.toString().padStart(2, '0')}`;
}

function formatStatus(status) {
    const statusMap = {
        'uploaded': 'Uploaded',
        'extracting': 'Extracting Frames',
        'analyzing': 'Analyzing',
        'completed': 'Completed',
        'failed': 'Failed'
    };
    return statusMap[status] || status;
}

// Debounce function
function debounce(func, wait) {
    let timeout;
    return function executedFunction(...args) {
        const later = () => {
            clearTimeout(timeout);
            func(...args);
        };
        clearTimeout(timeout);
        timeout = setTimeout(later, wait);
    };
}

// Get CSRF token
function getCSRFToken() {
    return document.cookie.split('; ').find(row => row.startsWith('csrftoken='))?.split('=')[1];
}

// Show notifications
function showSuccess(message) {
    showSuccessNotification(message);
}

function showError(message) {
    showErrorNotification(message);
}

function showInfo(message) {
    showInfoNotification(message);
}