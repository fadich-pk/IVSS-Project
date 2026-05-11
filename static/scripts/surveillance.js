// Surveillance page specific JavaScript functionality

document.addEventListener('DOMContentLoaded', function() {
    console.log('Surveillance page loaded');
    
    // Initialize surveillance page
    initializeSurveillancePage();
    
    // Event listeners
    const startLiveBtn = document.getElementById('startLiveBtn');
    const chooseFileBtn = document.getElementById('chooseFileBtn');
    const videoUpload = document.getElementById('videoUpload');
    const uploadVideoBtn = document.getElementById('uploadVideoBtn');
    
    if (startLiveBtn) startLiveBtn.addEventListener('click', startLiveMonitoring);
    if (chooseFileBtn) chooseFileBtn.addEventListener('click', triggerFileSelection);
    if (videoUpload) videoUpload.addEventListener('change', handleFileSelection);
    if (uploadVideoBtn) uploadVideoBtn.addEventListener('click', uploadVideo);
});

// Initialize surveillance page
function initializeSurveillancePage() {
    // No initialization needed for simplified surveillance page
}

// Start live monitoring
async function startLiveMonitoring() {
    try {
        // Check if we have camera permission or request it
        if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
            throw new Error('Your browser does not support camera access. Please try a modern browser.');
        }
        
        // Request camera permission
        const stream = await navigator.mediaDevices.getUserMedia({ video: true });
        
        // Display the camera stream
        const videoElement = document.getElementById('cameraPreview');
        if (videoElement) {
            videoElement.srcObject = stream;
            videoElement.style.display = 'block';
            
            // Hide the placeholder container
            const cameraFeedContainer = document.getElementById('cameraFeedContainer');
            if (cameraFeedContainer) {
                cameraFeedContainer.style.display = 'none';
            }
        }
        
        // Update button text to indicate it's now a stop button
        const startLiveBtn = document.getElementById('startLiveBtn');
        if (startLiveBtn) {
            startLiveBtn.textContent = 'Stop Live Monitoring';
            startLiveBtn.classList.remove('btn-primary');
            startLiveBtn.classList.add('btn-stop-live');
            // Apply inline styles to ensure red color
            startLiveBtn.style.backgroundColor = '#dc3545';
            startLiveBtn.style.borderColor = '#dc3545';
            startLiveBtn.style.color = 'white';
            // Remove existing event listener and add stop listener
            startLiveBtn.removeEventListener('click', startLiveMonitoring);
            startLiveBtn.addEventListener('click', stopLiveMonitoring);
        }
        
        showLiveMonitoringStartedNotification();
        
        // Reset WebSocket status flags for this session
        window.liveMonitoringWebSocketInfoShown = false;
        window.liveMonitoringWebSocketErrorShown = false;
        window.liveMonitoringReconnectAttempted = false;
        
        // Start WebSocket connection for real-time processing
        startWebSocketConnection(stream);
        
        // Start capturing and sending frames
        startFrameCapture(stream);
        
        // Ensure video feed stability
        ensureVideoFeedStability(videoElement);
    } catch (error) {
        console.error('Error starting live monitoring:', error);
        showLiveMonitoringErrorNotification('Failed to access camera: ' + error.message);
        
        // Reset button to start state
        const startLiveBtn = document.getElementById('startLiveBtn');
        if (startLiveBtn) {
            startLiveBtn.textContent = 'Start Live Monitoring';
            startLiveBtn.classList.remove('btn-stop-live');
            startLiveBtn.classList.add('btn-primary');
            // Reset inline styles
            startLiveBtn.style.backgroundColor = '';
            startLiveBtn.style.borderColor = '';
            startLiveBtn.style.color = '';
            // Remove existing event listener and add start listener
            startLiveBtn.removeEventListener('click', stopLiveMonitoring);
            startLiveBtn.addEventListener('click', startLiveMonitoring);
        }
    }
}

// Stop live monitoring
function stopLiveMonitoring() {
    // Clear video stability interval
    if (window.videoStabilityInterval) {
        clearInterval(window.videoStabilityInterval);
        delete window.videoStabilityInterval;
    }
    
    // Stop camera stream
    const videoElement = document.getElementById('cameraPreview');
    if (videoElement && videoElement.srcObject) {
        const tracks = videoElement.srcObject.getTracks();
        tracks.forEach(track => track.stop());
        videoElement.srcObject = null;
        videoElement.style.display = 'none';
        
        // Show the placeholder container again
        const cameraFeedContainer = document.getElementById('cameraFeedContainer');
        if (cameraFeedContainer) {
            cameraFeedContainer.style.display = 'flex';
        }
    }
    
    // Close WebSocket connection
    if (window.ws) {
        // Send stop stream message
        if (window.ws.readyState === WebSocket.OPEN) {
            window.ws.send(JSON.stringify({
                type: 'stop_stream'
            }));
        }
        window.ws.close();
        delete window.ws;
    }
    
    // Clear frame capture interval
    if (window.captureInterval) {
        clearInterval(window.captureInterval);
        delete window.captureInterval;
    }
    
    // Remove annotated frame display and show original video
    const annotatedImage = document.getElementById('annotated-frame-display');
    if (annotatedImage) {
        // Revoke the blob URL if it exists to prevent memory leaks
        if (annotatedImage.src && annotatedImage.src.startsWith('blob:')) {
            URL.revokeObjectURL(annotatedImage.src);
        }
        annotatedImage.remove();
    }
    
    const cameraPreview = document.getElementById('cameraPreview');
    if (cameraPreview) {
        cameraPreview.style.visibility = 'visible';
        cameraPreview.style.display = 'block';
    }
    
    // Update button text to indicate it's now a start button
    const startLiveBtn = document.getElementById('startLiveBtn');
    if (startLiveBtn) {
        startLiveBtn.textContent = 'Start Live Monitoring';
        startLiveBtn.classList.remove('btn-stop-live');
        startLiveBtn.classList.add('btn-primary');
        // Reset inline styles
        startLiveBtn.style.backgroundColor = '';
        startLiveBtn.style.borderColor = '';
        startLiveBtn.style.color = '';
        // Remove existing event listener and add start listener
        startLiveBtn.removeEventListener('click', stopLiveMonitoring);
        startLiveBtn.addEventListener('click', startLiveMonitoring);
    }
    
    // Clean up WebSocket status flags
    window.liveMonitoringWebSocketInfoShown = false;
    window.liveMonitoringWebSocketErrorShown = false;
    window.liveMonitoringReconnectAttempted = false;
    
    // Backend handles notifications, no need for frontend notification
    // showLiveMonitoringStoppedNotification();
}

// Ensure video feed stability
function ensureVideoFeedStability(videoElement) {
    if (!videoElement) return;
    
    // Make sure the video element remains visible
    videoElement.style.visibility = 'visible';
    videoElement.style.display = 'block';
    
    // Add event listeners to maintain video state
    videoElement.addEventListener('pause', function() {
        if (this.srcObject) {
            this.play().catch(e => console.warn('Could not resume video:', e));
        }
    });
    
    videoElement.addEventListener('ended', function() {
        if (this.srcObject) {
            this.play().catch(e => console.warn('Could not restart video:', e));
        }
    });
    
    // Add a check to ensure the stream is still active
    if (!window.videoStabilityInterval) {
        window.videoStabilityInterval = setInterval(() => {
            const currentVideoElement = document.getElementById('cameraPreview');
            if (currentVideoElement) {
                // If video is paused but should be playing, resume it
                if (currentVideoElement.paused && document.getElementById('startLiveBtn') && 
                    document.getElementById('startLiveBtn').textContent === 'Stop Live Monitoring') {
                    currentVideoElement.play().catch(e => console.warn('Could not resume video:', e));
                }
                
                // Ensure visibility is maintained
                currentVideoElement.style.visibility = 'visible';
                currentVideoElement.style.display = 'block';
                
                // Ensure the stream is still attached to the video element
                if (!currentVideoElement.srcObject) {
                    const videoElement = document.getElementById('cameraPreview');
                    if (videoElement.srcObject) {
                        currentVideoElement.srcObject = videoElement.srcObject;
                    }
                }
            }
        }, 1000); // Check every second
    }
}

// Start WebSocket connection
function startWebSocketConnection(stream) {
    try {
        // Check if WebSockets are supported in the browser
        if (!window.WebSocket) {
            console.warn('WebSocket not supported in this browser');
            showInfoNotification('Browser does not support WebSockets. Live detection will be limited.');
            return;
        }
        
        // Get the current protocol (http or https)
        const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
        // Get the host (hostname and port)
        const host = window.location.host;
        // Create WebSocket connection using the current host
        const wsUrl = `${protocol}//${host}/ws/live-stream/`;
        
        // Show info notification about connection attempt
        showInfo(`Connecting to live monitoring at ${host}`);
        
        // Inform user about connection status
        // Only show this once per session to avoid spam
        if (!window.liveMonitoringWebSocketInfoShown) {
            showInfoNotification('Live detection system connected and ready. Camera and detection systems operational.');
            window.liveMonitoringWebSocketInfoShown = true;
        }
        
        const ws = new WebSocket(wsUrl);
        window.ws = ws;
        
        // Handle WebSocket events
        ws.onopen = function() {
            console.log('WebSocket connection established');
            
            // Backend handles notifications, no need for frontend notification
            // showSuccess('Live monitoring connection established');
            
            // Show success notification
            // showSuccessNotification('Live monitoring connection established');
            
            // Ensure video remains visible
            const videoElement = document.getElementById('cameraPreview');
            if (videoElement) {
                videoElement.style.visibility = 'visible';
                videoElement.style.display = 'block';
            }
            
            // Send start stream message
            if (ws.readyState === WebSocket.OPEN) {
                ws.send(JSON.stringify({
                    type: 'start_stream',
                    session_id: 'live_' + Date.now()
                }));
            }
        };
        
        // Store the stream reference to prevent garbage collection
        ws.videoStream = stream;
        
        ws.onmessage = function(event) {
            try {
                const data = JSON.parse(event.data);
                handleWebSocketMessage(data);
            } catch (error) {
                // Silently handle parsing errors to avoid console output
            }
        };
        
        ws.onerror = function(error) {
            // Silent error handling - no console output
            
            // Do NOT hide the original video when connection has errors
            // Keep the original camera feed visible to maintain user experience
            const annotatedImage = document.getElementById('annotated-frame-display');
            if (annotatedImage) {
                // Revoke the blob URL if it exists to prevent memory leaks
                if (annotatedImage.src && annotatedImage.src.startsWith('blob:')) {
                    URL.revokeObjectURL(annotatedImage.src);
                }
                annotatedImage.remove();
            }
            
            // Ensure the original camera feed remains visible
            const videoElement = document.getElementById('cameraPreview');
            if (videoElement) {
                videoElement.style.visibility = 'visible';
                videoElement.style.display = 'block';
            }
            
            // Try to get more detailed error information
            let errorMessage = 'WebSocket connection error. ';
            
            // Check if we're using the correct host
            const currentHost = window.location.host;
            errorMessage += `Attempting to connect to ${ws.url}. Current host is ${currentHost}. `;
            
            // Check if server is running
            errorMessage += 'Check if the server is running and accessible. Live monitoring requires proper server configuration.';
            
            showLiveMonitoringErrorNotification(errorMessage);
            
            // Show info that system will continue with limited functionality
            showInfoNotification('Live monitoring connection failed, camera will still work but real-time detection may be limited');
        };
        
        ws.onclose = function(event) {
            // Silent close handling - no console output
            
            // Do NOT hide the original video when connection closes
            // Keep the original camera feed visible to maintain user experience
            const annotatedImage = document.getElementById('annotated-frame-display');
            if (annotatedImage) {
                // Revoke the blob URL if it exists to prevent memory leaks
                if (annotatedImage.src && annotatedImage.src.startsWith('blob:')) {
                    URL.revokeObjectURL(annotatedImage.src);
                }
                annotatedImage.remove();
            }
            
            // Ensure the original camera feed remains visible
            const videoElement = document.getElementById('cameraPreview');
            if (videoElement) {
                videoElement.style.visibility = 'visible';
                videoElement.style.display = 'block';
            }
            
            // Show different messages based on close code
            if (event.code === 1000) {
                // Silent normal close - no console output
                showInfo('Live monitoring connection closed');
            } else {
                // Don't repeatedly try to reconnect if it's clear WebSockets aren't supported
                if (!window.liveMonitoringReconnectAttempted) {
                    // Try to reconnect if the connection was closed unexpectedly
                    showWarningNotification('Live monitoring connection lost. Reconnecting...');
                    
                    // Only attempt to reconnect if the WebSocket is still closed
                    setTimeout(() => {
                        if (window.ws && window.ws.readyState === WebSocket.CLOSED) {
                            // Check if we should keep trying (for example, limit retries)
                            // For now, continue trying but show user that functionality may be limited
                            showInfoNotification('Attempting to reconnect to live monitoring...');
                            
                            // Don't restart the stream if we're still in a live monitoring session
                            // Just try to reestablish the WebSocket connection
                            if (document.getElementById('startLiveBtn') && document.getElementById('startLiveBtn').textContent === 'Stop Live Monitoring') {
                                // Get the current stream from the video element if available
                                const videoElement = document.getElementById('cameraPreview');
                                if (videoElement && videoElement.srcObject) {
                                    startWebSocketConnection(videoElement.srcObject);
                                } else {
                                    startWebSocketConnection(stream);
                                }
                            }
                        }
                    }, 5000); // Wait 5 seconds before reconnecting
                    
                    window.liveMonitoringReconnectAttempted = true;
                }
            }
        };
    } catch (error) {
        // Silent error handling - no console output
        showLiveMonitoringErrorNotification('Failed to establish WebSocket connection: ' + error.message);
        
        // Inform user that camera will still work
        showInfoNotification('Camera will still work, but live detection may be limited without proper WebSocket connection.');
    }
}

// Start frame capture and send frames to WebSocket
function startFrameCapture(stream) {
    const videoElement = document.getElementById('cameraPreview');
    if (!videoElement || !window.ws) return;
    
    // Create canvas for frame capture
    const canvas = document.createElement('canvas');
    const ctx = canvas.getContext('2d');
    
    // Set canvas dimensions to match video
    canvas.width = videoElement.videoWidth || 640;
    canvas.height = videoElement.videoHeight || 480;
    
    // Capture frames at 7 FPS for maximum real-time performance and reduced load
    const captureInterval = setInterval(() => {
        // Always capture frames to keep the camera feed active
        try {
            // Ensure video element is still available and playing
            if (!videoElement || !videoElement.srcObject || videoElement.ended) {
                // Video feed is not available, stop capture and show error
                clearInterval(window.captureInterval);
                showInfoNotification('Video feed disconnected. Please restart live monitoring if needed.');
                return;
            }
            
            // Check if video is paused and try to resume if needed
            if (videoElement.paused) {
                videoElement.play().catch(e => console.warn('Could not resume video:', e));
            }
            
            // Ensure video element is visible
            videoElement.style.visibility = 'visible';
            videoElement.style.display = 'block';
            
            // Draw video frame to canvas
            ctx.drawImage(videoElement, 0, 0, canvas.width, canvas.height);
            
            // Only send to WebSocket if connection is available
            if (window.ws && window.ws.readyState === WebSocket.OPEN) {
                // Convert canvas to blob and send as base64 with very low quality for speed
                canvas.toBlob((blob) => {
                    if (blob) {
                        const reader = new FileReader();
                        reader.onload = function() {
                            if (window.ws && window.ws.readyState === WebSocket.OPEN) {
                                // Send frame data
                                window.ws.send(reader.result.split(',')[1]); // Send base64 data without data URL prefix
                            }
                        };
                        reader.readAsDataURL(blob);
                    }
                }, 'image/jpeg', 0.3); // JPEG quality 30% for maximum speed
            }
        } catch (error) {
            console.error('Error capturing frame:', error);
            // Don't stop the video feed on capture errors
        }
    }, 143); // 143ms = ~7 FPS for maximum real-time performance and reduced load
    
    // Store interval ID for cleanup
    window.captureInterval = captureInterval;
}

// Handle WebSocket messages
function handleWebSocketMessage(data) {
    if (data.type === 'detection_alert') {
        // Show detection alert
        showDetectionAlert(data.confidence, data.timestamp);
        showAnomalyDetectedNotification(data.confidence, data.detection_id);
    }
    
    // Handle frame with detections for real-time display
    if (data.type === 'frame_with_detections' && data.frame_with_detections) {
        // Update the display with the annotated frame
        const videoElement = document.getElementById('cameraPreview');
        if (videoElement) {
            // Create or update an image element to display the annotated frame
            let annotatedImage = document.getElementById('annotated-frame-display');
            if (!annotatedImage) {
                annotatedImage = document.createElement('img');
                annotatedImage.id = 'annotated-frame-display';
                annotatedImage.style.position = 'absolute';
                annotatedImage.style.top = '0';
                annotatedImage.style.left = '0';
                annotatedImage.style.width = '100%';
                annotatedImage.style.height = '100%';
                annotatedImage.style.objectFit = 'cover';
                annotatedImage.style.display = 'block'; // Ensure it's visible
                
                // Position the image over the video
                const videoContainer = videoElement.parentElement;
                if (videoContainer) {
                    videoContainer.style.position = 'relative';
                    videoContainer.appendChild(annotatedImage);
                }
                
                // Keep the original video element visible as a fallback
                // This ensures the camera feed remains visible even if WebSocket processing fails
                videoElement.style.visibility = 'visible';
                videoElement.style.display = 'block';
            }
            
            // Create a temporary image to properly handle loading
            const tempImg = new Image();
            tempImg.onload = function() {
                // Clean up the previous blob URL if it exists
                if (annotatedImage.src.startsWith('blob:')) {
                    URL.revokeObjectURL(annotatedImage.src);
                }
                
                // Update the display image once loaded to prevent flickering
                annotatedImage.src = this.src;
                
                // Ensure the original video feed remains visible
                videoElement.style.visibility = 'visible';
                videoElement.style.display = 'block';
            };
            
            // Convert base64 to blob to avoid caching issues
            const binary = atob(data.frame_with_detections);
            const array = new Uint8Array(binary.length);
            for (let i = 0; i < binary.length; i++) {
                array[i] = binary.charCodeAt(i);
            }
            const blob = new Blob([array], {type: 'image/jpeg'});
            tempImg.src = URL.createObjectURL(blob);
        }
    }
    
    // Handle detection alerts (when anomalies are detected)
    if (data.type === 'detection_alert') {
        // Show detection alert
        showDetectionAlert(data.confidence, data.timestamp);
        // Backend handles notifications, no need for frontend notification
        // showAnomalyDetectedNotification(data.confidence, data.detection_id);
    }
    
    // Handle frame processed acknowledgment
    if (data.type === 'frame_processed') {
        // Update UI to show that frames are being processed
        const statusElement = document.getElementById('liveStatus');
        if (statusElement) {
            statusElement.textContent = 'Processing: ' + data.frame_number + ' frames';
            statusElement.style.color = '#28a745';
            
            // Reset color after a brief moment
            setTimeout(() => {
                if (statusElement) {
                    statusElement.style.color = 'white';
                }
            }, 500);
        }
    }
}

// Trigger file selection
function triggerFileSelection() {
    const videoUpload = document.getElementById('videoUpload');
    if (videoUpload) {
        videoUpload.click();
    }
}

// Handle file selection
function handleFileSelection(event) {
    const file = event.target.files[0];
    if (file) {
        // Update UI
        const videoPreviewContainer = document.getElementById('videoPreviewContainer');
        const uploadedVideoPreview = document.getElementById('uploadedVideoPreview');
        const uploadVideoBtn = document.getElementById('uploadVideoBtn');
        
        if (videoPreviewContainer) videoPreviewContainer.style.display = 'none';
        if (uploadedVideoPreview) {
            uploadedVideoPreview.style.display = 'block';
            uploadedVideoPreview.src = URL.createObjectURL(file);
        }
        
        // Enable upload button
        if (uploadVideoBtn) uploadVideoBtn.disabled = false;
    }
}

// Upload video
async function uploadVideo() {
    const fileInput = document.getElementById('videoUpload');
    const file = fileInput ? fileInput.files[0] : null;
    
    if (!file) {
        showError('Please select a video file first.');
        return;
    }
    
    // Validate file size (max 50MB)
    if (file.size > 50 * 1024 * 1024) {
        showError('File size exceeds 50MB limit.');
        return;
    }
    
    // For user information only - allow all video formats
    if (!file.type.startsWith('video/')) {
        showError('Unsupported video format. Supported Formats: All | Max Size: 50 MB.');
        return;
    }
    
    try {
        // Show upload progress
        showUploadProgress(0);
        
        // Upload via API
        const response = await ivssAPI.uploadVideo(file);
        
        // Show success
        showUploadProgress(100);
        
        // Show upload success notification (frontend handles upload notifications per requirements)
        showSuccessNotification(`Your video "${file.name}" has been uploaded successfully. Processing started...`, 5000, 'video_upload', null, `/detection?video_id=${response.id}`);
        
        // Trigger refresh of library page if user is on that page
        if (window.location.pathname.includes('/library')) {
            // Reload videos in library if on library page
            if (typeof loadVideos === 'function') {
                setTimeout(loadVideos, 500); // Refresh after 0.5 second to allow for processing
            }
        } else {
            // If on surveillance page, schedule library refresh for when user navigates there
            if (typeof localStorage !== 'undefined') {
                localStorage.setItem('refreshLibraryOnNavigate', 'true');
            }
            
            // Also try to notify other tabs to refresh if possible
            try {
                window.dispatchEvent(new CustomEvent('videoUploaded', { detail: { videoId: response.id } }));
            } catch (e) {
                // If CustomEvent is not supported, fallback to localStorage
                localStorage.setItem('lastVideoUploadTime', Date.now().toString());
            }
            
            // Also try to update library page if it's loaded in another part of the application
            if (typeof loadVideos === 'function') {
                setTimeout(loadVideos, 500); // Refresh library after 0.5 second
            }
        }
        
        // Reset form
        if (fileInput) fileInput.value = '';
        const uploadedVideoPreview = document.getElementById('uploadedVideoPreview');
        const videoPreviewContainer = document.getElementById('videoPreviewContainer');
        const uploadVideoBtn = document.getElementById('uploadVideoBtn');
        
        if (uploadedVideoPreview) uploadedVideoPreview.style.display = 'none';
        if (videoPreviewContainer) videoPreviewContainer.style.display = 'flex';
        if (uploadVideoBtn) uploadVideoBtn.disabled = true;
    } catch (error) {
        console.error('Error uploading video:', error);
        // Extract more specific error message if available
        let errorMessage = 'Failed to upload video';
        if (error.message) {
            errorMessage += ': ' + error.message;
        } else {
            errorMessage += ': Unknown error occurred';
        }
        showVideoUploadErrorNotification(errorMessage);
    }
}

// Show upload progress
function showUploadProgress(percent) {
    const progressBar = document.querySelector('#uploadProgressBar .progress-fill');
    const progressText = document.getElementById('uploadProgressText');
    
    if (progressBar) progressBar.style.width = percent + '%';
    if (progressText) progressText.textContent = percent + '%';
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

// Show detection alert
function showDetectionAlert(confidence, timestamp) {
    // Create a visual alert for the detection
    const alertElement = document.createElement('div');
    alertElement.className = 'detection-alert';
    alertElement.innerHTML = `
        <div class="alert-content">
            <i class="fas fa-exclamation-triangle"></i>
            <div class="alert-text">
                <strong>Anomaly Detected!</strong>
                <span>Confidence: ${(confidence * 100).toFixed(1)}%</span>
            </div>
        </div>
    `;
    
    // Style the alert
    alertElement.style.cssText = `
        position: fixed;
        top: 20px;
        right: 20px;
        background: #f8d7da;
        border-left: 4px solid #dc3545;
        border-radius: 4px;
        padding: 15px;
        box-shadow: 0 2px 8px rgba(0,0,0,0.15);
        z-index: 10000;
        max-width: 300px;
    `;
    
    // Add close button
    const closeBtn = document.createElement('button');
    closeBtn.innerHTML = '&times;';
    closeBtn.style.cssText = `
        position: absolute;
        top: 5px;
        right: 10px;
        background: none;
        border: none;
        font-size: 1.2rem;
        cursor: pointer;
        color: #dc3545;
    `;
    closeBtn.onclick = () => alertElement.remove();
    alertElement.appendChild(closeBtn);
    
    // Add to document
    document.body.appendChild(alertElement);
    
    // Auto-remove after 5 seconds
    setTimeout(() => {
        if (alertElement.parentNode) {
            alertElement.remove();
        }
    }, 5000);
}