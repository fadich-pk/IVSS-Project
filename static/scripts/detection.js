// Detection page specific JavaScript functionality

function initDetectionPage() {
    console.log('Detection page loaded');
    
    // Initialize detection page
    initializeDetectionPage();
    
    // Check for video_id parameter in URL
    const urlParams = new URLSearchParams(window.location.search);
    const videoId = urlParams.get('video_id');
    
    // Load initial detections with filter if video_id is present
    console.log('Loading initial detections...', videoId ? {video_id: videoId} : {});
    loadDetections(videoId ? {video_id: videoId} : {});
    
    // Add refresh button functionality
    const refreshBtn = document.getElementById('refreshDetections');
    if (refreshBtn) {
        refreshBtn.addEventListener('click', () => {
            // Reload with same filters
            loadDetections(videoId ? {video_id: videoId} : {});
        });
    }
}

// Initialize on DOM load
document.addEventListener('DOMContentLoaded', initDetectionPage);

// Initialize when detection page is shown in SPA
document.addEventListener('detectionPageShown', initDetectionPage);

// Initialize detection page
function initializeDetectionPage() {
    // Event listeners are now added dynamically when detections are rendered
}
    // Add event listener for fullscreen modal close
    const closeFullscreen = document.querySelector('.close-fullscreen');
    if (closeFullscreen) {
        closeFullscreen.addEventListener('click', closeFullscreenImage);
    }
    
    // Close modal when clicking outside
    const fullscreenModal = document.getElementById('fullscreenModal');
    if (fullscreenModal) {
        fullscreenModal.addEventListener('click', function(event) {
            if (event.target === fullscreenModal) {
                closeFullscreenImage();
            }
        });
    }

// Load detections from API
async function loadDetections(filters = {}) {
    try {
        console.log('loadDetections called with filters:', filters);
        showLoadingMessage();
        console.log('Fetching detections from API...');
        const detections = await ivssAPI.getDetections(filters.video_id, 'all');
        console.log('Received detections:', detections);
        
        // Handle paginated response
        let detectionsData;
        if (detections.results) {
            // This is a paginated response
            detectionsData = detections.results;
            console.log(`Received ${detectionsData.length} detections out of ${detections.count} total`);
        } else {
            // This is an unpaginated response
            detectionsData = detections;
        }
        
        renderDetections(detectionsData);
        updateStatistics(detectionsData);
    } catch (error) {
        console.error('Error loading detections:', error);
        let errorMessage = 'Failed to load detections. Please try again.';
        
        // Provide more specific error messages based on error type
        if (error.message.includes('timeout')) {
            errorMessage = 'Loading detections is taking longer than expected. The server might be processing a large amount of data. Please try again.';
        } else if (error.message.includes('HTTP error')) {
            errorMessage = 'Server error occurred while loading detections. Please try again later.';
        }
        
        document.getElementById('detectionResults').innerHTML = `<p class="error-message">${errorMessage}</p>`;
    }
}

// Render detections
function renderDetections(detections) {
    console.log('renderDetections called with:', detections);
    const resultsContainer = document.getElementById('detectionResults');
    
    if (!detections || detections.length === 0) {
        resultsContainer.innerHTML = `
            <div class="detection-actions-container">
                <button class="btn btn-secondary" id="refreshDetections" style="margin-right: 10px;">
                    <i class="fas fa-sync-alt"></i> Refresh
                </button>
                <button class="btn btn-danger" id="clearAllDetections" disabled>
                    <i class="fas fa-trash"></i> Clear All
                </button>
            </div>
            <p class="no-detections-message"><i class="fas fa-exclamation-circle"></i><br>No detections to show yet.</p>
        `;
        // Add event listener for refresh button
        const refreshBtn = document.getElementById('refreshDetections');
        if (refreshBtn) {
            refreshBtn.addEventListener('click', () => {
                // Reload with same filters
                const urlParams = new URLSearchParams(window.location.search);
                const videoId = urlParams.get('video_id');
                loadDetections(videoId ? {video_id: videoId} : {});
            });
        }
        return;
    }
    
    // Group detections: by video for uploaded videos, by day for live monitoring
    const videoGroups = {};
    const liveGroups = {};
    
    detections.forEach(detection => {
        if (detection.source === 'uploaded_video' && detection.video && detection.video.id) {
            // This is an uploaded video detection with valid video reference
            const videoId = detection.video.id;
            
            // Validate that the video ID is a proper UUID format before grouping
            const uuidRegex = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;
            if (!uuidRegex.test(videoId)) {
                console.warn(`Invalid video ID format for detection ${detection.id}: ${videoId}`);
                // Treat as live monitoring if video ID is invalid
                const date = new Date(detection.created_at);
                const dateKey = date.toISOString().split('T')[0]; // YYYY-MM-DD format
                
                // Format date for display
                // Set both dates to midnight to compare just the date part, not time
                const today = new Date();
                today.setHours(0, 0, 0, 0);
                
                const detectionDate = new Date(detection.created_at);
                detectionDate.setHours(0, 0, 0, 0);
                
                const yesterday = new Date(today);
                yesterday.setDate(yesterday.getDate() - 1);
                
                let dateLabel;
                if (detectionDate.getTime() === today.getTime()) {
                    dateLabel = 'Today';
                } else if (detectionDate.getTime() === yesterday.getTime()) {
                    dateLabel = 'Yesterday';
                } else {
                    dateLabel = date.toLocaleDateString('en-US', { 
                        weekday: 'long', 
                        year: 'numeric', 
                        month: 'long', 
                        day: 'numeric' 
                    });
                }
                
                if (!liveGroups[dateKey]) {
                    liveGroups[dateKey] = {
                        label: dateLabel,
                        detections: []
                    };
                }
                liveGroups[dateKey].detections.push(detection);
                return; // Skip to next detection
            }
            
            // Additional check: Ensure video has proper title
            if (!detection.video.title) {
                console.warn(`Video has no title for detection ${detection.id}, using fallback`);
                // Treat as live monitoring if video doesn't have proper title
                const date = new Date(detection.created_at);
                const dateKey = date.toISOString().split('T')[0]; // YYYY-MM-DD format
                
                // Format date for display
                // Set both dates to midnight to compare just the date part, not time
                const today = new Date();
                today.setHours(0, 0, 0, 0);
                
                const detectionDate = new Date(detection.created_at);
                detectionDate.setHours(0, 0, 0, 0);
                
                const yesterday = new Date(today);
                yesterday.setDate(yesterday.getDate() - 1);
                
                let dateLabel;
                if (detectionDate.getTime() === today.getTime()) {
                    dateLabel = 'Today';
                } else if (detectionDate.getTime() === yesterday.getTime()) {
                    dateLabel = 'Yesterday';
                } else {
                    dateLabel = date.toLocaleDateString('en-US', { 
                        weekday: 'long', 
                        year: 'numeric', 
                        month: 'long', 
                        day: 'numeric' 
                    });
                }
                
                if (!liveGroups[dateKey]) {
                    liveGroups[dateKey] = {
                        label: dateLabel,
                        detections: []
                    };
                }
                liveGroups[dateKey].detections.push(detection);
                return; // Skip to next detection
            }
            
            if (!videoGroups[videoId]) {
                videoGroups[videoId] = {
                    video: detection.video,
                    detections: []
                };
            }
            videoGroups[videoId].detections.push(detection);
        } else if (detection.source === 'live_monitoring') {
            // This is a live monitoring detection
            const date = new Date(detection.created_at);
            const dateKey = date.toISOString().split('T')[0]; // YYYY-MM-DD format
            
            // Format date for display
            // Set both dates to midnight to compare just the date part, not time
            const today = new Date();
            today.setHours(0, 0, 0, 0);
            
            const detectionDate = new Date(detection.created_at);
            detectionDate.setHours(0, 0, 0, 0);
            
            const yesterday = new Date(today);
            yesterday.setDate(yesterday.getDate() - 1);
            
            let dateLabel;
            if (detectionDate.getTime() === today.getTime()) {
                dateLabel = 'Today';
            } else if (detectionDate.getTime() === yesterday.getTime()) {
                dateLabel = 'Yesterday';
            } else {
                dateLabel = date.toLocaleDateString('en-US', { 
                    weekday: 'long', 
                    year: 'numeric', 
                    month: 'long', 
                    day: 'numeric' 
                });
            }
            
            if (!liveGroups[dateKey]) {
                liveGroups[dateKey] = {
                    label: dateLabel,
                    detections: []
                };
            }
            liveGroups[dateKey].detections.push(detection);
        } else {
            // This is an uploaded video detection without proper video reference
            // Treat as live monitoring to avoid showing under 'Today'
            const date = new Date(detection.created_at);
            const dateKey = date.toISOString().split('T')[0]; // YYYY-MM-DD format
            
            // Format date for display
            // Set both dates to midnight to compare just the date part, not time
            const today = new Date();
            today.setHours(0, 0, 0, 0);
            
            const detectionDate = new Date(detection.created_at);
            detectionDate.setHours(0, 0, 0, 0);
            
            const yesterday = new Date(today);
            yesterday.setDate(yesterday.getDate() - 1);
            
            let dateLabel;
            if (detectionDate.getTime() === today.getTime()) {
                dateLabel = 'Today';
            } else if (detectionDate.getTime() === yesterday.getTime()) {
                dateLabel = 'Yesterday';
            } else {
                dateLabel = date.toLocaleDateString('en-US', { 
                    weekday: 'long', 
                    year: 'numeric', 
                    month: 'long', 
                    day: 'numeric' 
                });
            }
            
            if (!liveGroups[dateKey]) {
                liveGroups[dateKey] = {
                    label: dateLabel,
                    detections: []
                };
            }
            liveGroups[dateKey].detections.push(detection);
        }
    });
    
    // Create HTML for grouped detections
    let groupedDetectionsHTML = '';
    
    // Add video groups (uploaded videos)
    Object.keys(videoGroups).forEach(videoId => {
        const group = videoGroups[videoId];
        const detectionList = group.detections.map(detection => createDetectionListItem(detection)).join('');
        
        groupedDetectionsHTML += `
            <div class="video-detection-group">
                <div class="group-header">
                    <h3 class="video-title">
                        <i class="fas fa-file-video"></i>
                        ${group.video.title}
                    </h3>
                    <button class="btn btn-warning group-feedback-btn" data-video-id="${group.video.id}" title="Provide feedback for all detections in this video">
                        <i class="fas fa-comment"></i> Feedback
                    </button>
                </div>
                <div class="detections-list">${detectionList}</div>
            </div>
        `;
    });
    
    // Add live monitoring groups (grouped by day)
    // Sort dates in descending order (newest first)
    const sortedDates = Object.keys(liveGroups).sort((a, b) => new Date(b) - new Date(a));
    
    sortedDates.forEach(dateKey => {
        const group = liveGroups[dateKey];
        const detectionList = group.detections.map(detection => createDetectionListItem(detection)).join('');
        
        groupedDetectionsHTML += `
            <div class="video-detection-group">
                <div class="group-header">
                    <h3 class="video-title">
                        <i class="fas fa-video"></i>
                        ${group.label}
                    </h3>
                    <button class="btn btn-warning group-feedback-btn" data-date="${dateKey}" title="Provide feedback for all detections on this day">
                        <i class="fas fa-comment"></i> Feedback
                    </button>
                </div>
                <div class="detections-list">${detectionList}</div>
            </div>
        `;
    });
    
    resultsContainer.innerHTML = `
        <div class="detection-actions-container">
            <button class="btn btn-secondary" id="refreshDetections" style="margin-right: 10px;">
                <i class="fas fa-sync-alt"></i> Refresh
            </button>
            <button class="btn btn-danger" id="clearAllDetections">
                <i class="fas fa-trash"></i> Clear All
            </button>
        </div>
        ${groupedDetectionsHTML}
    `;
    
    // Add event listeners to group feedback buttons
    document.querySelectorAll('.group-feedback-btn').forEach(btn => {
        btn.addEventListener('click', function() {
            const videoId = this.getAttribute('data-video-id');
            const date = this.getAttribute('data-date');
            
            if (videoId) {
                // Validate UUID format before calling provideGroupFeedback
                const uuidRegex = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;
                if (!uuidRegex.test(videoId)) {
                    showError(`Invalid video ID format: ${videoId}`);
                    console.error(`Invalid video ID format: ${videoId}`);
                    return;
                }
                provideGroupFeedback('video', videoId);
            } else if (date) {
                provideGroupFeedback('date', date);
            }
        });
    });
    
    // Add event listeners for action buttons
    const clearAllBtn = document.getElementById('clearAllDetections');
    if (clearAllBtn) {
        clearAllBtn.addEventListener('click', clearAllDetections);
    }
    
    const refreshBtn = document.getElementById('refreshDetections');
    if (refreshBtn) {
        refreshBtn.addEventListener('click', () => {
            // Reload with same filters
            const urlParams = new URLSearchParams(window.location.search);
            const videoId = urlParams.get('video_id');
            loadDetections(videoId ? {video_id: videoId} : {});
        });
    }
    
    // Add event listeners for fullscreen images
    document.querySelectorAll('.thumbnail-image').forEach(img => {
        img.addEventListener('click', function() {
            openFullscreenImage(this.dataset.fullscreenSrc);
        });
    });
}

// Create detection list item HTML
function createDetectionListItem(detection) {
    const timestamp = new Date(detection.created_at).toLocaleString();
    const confidence = (detection.confidence * 100).toFixed(1); // Convert to percentage
    
    // Get the frame image URL
    const frameImageUrl = detection.frame_path ? `/media/${detection.frame_path}` : 'data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iMjAwIiBoZWlnaHQ9IjE1MCIgeG1sbnM9Imh0dHA6Ly93d3cudzMub3JnLzIwMDAvc3ZnIj48cmVjdCB3aWR0aD0iMTAwJSIgaGVpZ2h0PSIxMDAlIiBmaWxsPSIjZGRkIi8+PHRleHQgeD0iNTAlIiB5PSI1MCUiIGZvbnQtZmFtaWx5PSJBcmlhbCIgZm9udC1zaXplPSIxNCIgZmlsbD0iIzk5OSIgdGV4dC1hbmNob3I9Im1pZGRsZSIgZHk9Ii4zZW0iPmRlZmF1bHQ8L3RleHQ+PC9zdmc+';
    
    // Show appropriate source based on detection source field
    const sourceTitle = detection.source === 'uploaded_video' ? (detection.video && detection.video.title ? detection.video.title : 'Uploaded Video') : 'Live Monitoring';
    
    return `
        <div class="detection-list-item" data-detection-id="${detection.id}">
            <span class="remove-detection" onclick="removeDetection('${detection.id}', this)" title="Remove detection">&times;</span>
            <div class="detection-image">
                <img src="${frameImageUrl}" alt="Detection frame" class="thumbnail-image" data-fullscreen-src="${frameImageUrl}">
            </div>
            <div class="detection-details">
                <div class="detection-info">
                    <div class="detection-type">${formatAnomalyType(detection.anomaly_type)}</div>
                    <div class="detection-confidence">${confidence}%</div>
                </div>
                <div class="detection-meta">
                    <span class="detection-timestamp">${timestamp}</span>
                    <span class="detection-source">${sourceTitle}</span>
                </div>
            </div>
        </div>
    `;
}

// Provide feedback for a group of detections
async function provideGroupFeedback(groupType, groupId) {
    // Validate UUID format for video group type
    if (groupType === 'video') {
        const uuidRegex = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;
        if (!uuidRegex.test(groupId)) {
            showError(`Invalid video ID format: ${groupId}`);
            console.error(`Invalid video ID format: ${groupId}`);
            return;
        }
    }
    
    // Show feedback dialog with only the 2 required feedback types
    const feedbackTypes = [
        'Incorrect Anomaly Type',
        'Incorrect Object Label'
    ];
    
    let feedbackMessage = 'Please provide feedback for all detections in this group to help improve the detection model:\n\n';
    feedbackTypes.forEach((type, index) => {
        feedbackMessage += `${index + 1}. ${type}\n`;
    });
    
    const feedbackChoice = prompt(feedbackMessage + '\nEnter the number of your choice (1-2) or type your own feedback:', '');
    
    if (feedbackChoice !== null) {
        try {
            let feedbackText = '';
            const choiceNum = parseInt(feedbackChoice);
            let correctedAnomalyType = null;
            let correctedObjectLabel = null;
            
            if (!isNaN(choiceNum) && choiceNum >= 1 && choiceNum <= 2) {
                feedbackText = feedbackTypes[choiceNum - 1];
                
                // Handle different feedback types
                if (choiceNum === 1) { // 'Incorrect Anomaly Type'
                    // Ask for corrected anomaly type from the 4 required types
                    const anomalyTypes = [
                        'normal',
                        'violence',
                        'abandoned_object',
                        'suspicious_activity'
                    ];
                    
                    let anomalyTypeMessage = 'Please select the correct anomaly type from the 4 required types for these detections:\n\n';
                    anomalyTypes.forEach((type, index) => {
                        anomalyTypeMessage += `${index + 1}. ${type}\n`;
                    });
                    
                    const anomalyChoice = prompt(anomalyTypeMessage + '\nEnter the number of the correct anomaly type OR type the anomaly type name directly:', '');
                    if (anomalyChoice !== null && anomalyChoice.trim() !== '') {
                        const trimmedChoice = anomalyChoice.trim();
                        const anomalyIndex = parseInt(trimmedChoice) - 1;
                        
                        // Check if user entered a number (1-5)
                        if (!isNaN(anomalyIndex) && anomalyIndex >= 0 && anomalyIndex < anomalyTypes.length) {
                            correctedAnomalyType = anomalyTypes[anomalyIndex];
                        } else {
                            // Check if user entered the anomaly type name directly
                            const matchedType = anomalyTypes.find(type => type.toLowerCase() === trimmedChoice.toLowerCase());
                            if (matchedType) {
                                correctedAnomalyType = matchedType;
                            }
                        }
                    }
                } else if (choiceNum === 2) { // 'Incorrect Object Label'
                    // Ask for corrected object label
                    const objectLabel = prompt('Please specify the correct object label for these detections (e.g., person, bag, vehicle, etc.):', '');
                    if (objectLabel !== null) {
                        correctedObjectLabel = objectLabel.trim();
                    }
                }
            } else if (feedbackChoice.trim() !== '') {
                feedbackText = feedbackChoice;
            }
            
            // Send group feedback to backend
            const response = await fetch('/api/detections/group_feedback/', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': getCSRFToken()
                },
                body: JSON.stringify({
                    group_type: groupType,
                    group_id: groupId,
                    feedback: feedbackText,
                    feedback_timestamp: new Date().toISOString(),
                    corrected_anomaly_type: correctedAnomalyType,
                    corrected_object_label: correctedObjectLabel
                })
            });
            
            if (response.ok) {
                showSuccess('Thank you for your feedback! This will help improve the model.');
            } else {
                let errorMessage = 'Unknown error';
                try {
                    const errorData = await response.json();
                    errorMessage = errorData.message || 'Unknown error';
                } catch (e) {
                    // If response is not JSON, try to get text or use default message
                    try {
                        errorMessage = await response.text();
                    } catch (textError) {
                        errorMessage = 'Failed to submit group feedback';
                    }
                }
                // Avoid duplicating the error message if it already contains the prefix
                if (errorMessage.startsWith('Failed to submit group feedback')) {
                    showError(errorMessage);
                } else {
                    showError(`Failed to submit group feedback: ${errorMessage}`);
                }
            }
        } catch (error) {
            console.error('Error submitting group feedback:', error);
            // Check if the error message already contains the prefix to avoid duplication
            const errorMessage = error.message || 'Failed to submit group feedback';
            if (errorMessage.startsWith('Failed to submit group feedback')) {
                showError(errorMessage);
            } else {
                showError(`Failed to submit group feedback: ${errorMessage}`);
            }
        }
    }
}

// Update statistics
function updateStatistics(detections) {
    if (!detections) return;
    
    const totalDetections = detections.length;
    const feedbackCount = detections.filter(d => d.feedback && d.feedback.trim() !== '').length; // Count detections that have received actual feedback text
    const trueDetections = totalDetections; // All detections are valid detections
    
    // Calculate average confidence
    const avgConfidence = totalDetections > 0 
        ? (detections.reduce((sum, d) => sum + d.confidence, 0) / totalDetections).toFixed(1)
        : 0;
    
    // Update UI
    document.getElementById('totalDetections').textContent = totalDetections;
    document.getElementById('trueDetections').textContent = trueDetections;
    document.getElementById('feedbackCount').textContent = feedbackCount;
    document.getElementById('avgConfidence').textContent = avgConfidence + '%';
}

// Format anomaly type
function formatAnomalyType(type) {
    const typeMap = {
        'normal': 'Normal',
        'violence': 'Violence',
        'abandoned_object': 'Abandoned Object',
        'suspicious_activity': 'Suspicious Activity'
    };
    return typeMap[type] || type;
}

// Download detection as PDF
async function downloadDetection(detectionId) {
    try {
        // In a real implementation, this would call an API endpoint to generate and download a PDF
        showInfo('PDF report generation would be implemented here.');
        
        // Example implementation (commented out):
        /*
        const response = await fetch(`/api/detections/${detectionId}/pdf-report/`, {
            method: 'GET',
            headers: {
                'X-CSRFToken': getCSRFToken()
            }
        });
        
        if (response.ok) {
            const blob = await response.blob();
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = `detection_report_${detectionId}.pdf`;
            document.body.appendChild(a);
            a.click();
            window.URL.revokeObjectURL(url);
            document.body.removeChild(a);
            showSuccess('PDF report downloaded successfully.');
        } else {
            throw new Error('Failed to generate PDF report');
        }
        */
    } catch (error) {
        console.error('Error downloading PDF:', error);
        showError('Failed to download PDF report.');
    }
}

// Provide feedback for detection
async function provideFeedback(detectionId) {
    // Show feedback dialog with only the 2 required feedback types
    const feedbackTypes = [
        'Incorrect Anomaly Type',
        'Incorrect Object Label'
    ];
    
    let feedbackMessage = 'Please provide feedback to help improve the detection model:\n\n';
    feedbackTypes.forEach((type, index) => {
        feedbackMessage += `${index + 1}. ${type}\n`;
    });
    
    const feedbackChoice = prompt(feedbackMessage + '\nEnter the number of your choice (1-2) or type your own feedback:', '');
    
    if (feedbackChoice !== null) {
        try {
            let feedbackText = '';
            const choiceNum = parseInt(feedbackChoice);
            let isFalseAlarm = false;
            let correctedAnomalyType = null;
            let correctedObjectLabel = null;
            
            if (!isNaN(choiceNum) && choiceNum >= 1 && choiceNum <= 2) {
                feedbackText = feedbackTypes[choiceNum - 1];
                
                // Handle different feedback types
                if (choiceNum === 1) { // 'Incorrect Anomaly Type'
                    // Ask for corrected anomaly type from the 4 required types
                    const anomalyTypes = [
                        'normal',
                        'violence',
                        'abandoned_object',
                        'suspicious_activity'
                    ];
                    
                    let anomalyTypeMessage = 'Please select the correct anomaly type from the 4 required types:\n\n';
                    anomalyTypes.forEach((type, index) => {
                        anomalyTypeMessage += `${index + 1}. ${type}\n`;
                    });
                    
                    const anomalyChoice = prompt(anomalyTypeMessage + '\nEnter the number of the correct anomaly type OR type the anomaly type name directly:', '');
                    if (anomalyChoice !== null && anomalyChoice.trim() !== '') {
                        const trimmedChoice = anomalyChoice.trim();
                        const anomalyIndex = parseInt(trimmedChoice) - 1;
                        
                        // Check if user entered a number (1-5)
                        if (!isNaN(anomalyIndex) && anomalyIndex >= 0 && anomalyIndex < anomalyTypes.length) {
                            correctedAnomalyType = anomalyTypes[anomalyIndex];
                        } else {
                            // Check if user entered the anomaly type name directly
                            const matchedType = anomalyTypes.find(type => type.toLowerCase() === trimmedChoice.toLowerCase());
                            if (matchedType) {
                                correctedAnomalyType = matchedType;
                            }
                        }
                    }
                } else if (choiceNum === 2) { // 'Incorrect Object Label'
                    // Ask for corrected object label
                    const objectLabel = prompt('Please specify the correct object label (e.g., person, bag, vehicle, etc.):', '');
                    if (objectLabel !== null) {
                        correctedObjectLabel = objectLabel.trim();
                    }
                }
            } else if (feedbackChoice.trim() !== '') {
                feedbackText = feedbackChoice;
            }
            
            // Send detailed feedback to backend for model improvement
            try {
                const response = await fetch(`/api/detections/${detectionId}/submit_feedback/`, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'X-CSRFToken': getCSRFToken()
                    },
                    body: JSON.stringify({
                        feedback: feedbackText,
                        is_false_alarm: isFalseAlarm,
                        feedback_timestamp: new Date().toISOString(),
                        detection_id: detectionId,
                        corrected_anomaly_type: correctedAnomalyType,
                        corrected_object_label: correctedObjectLabel
                    })
                });
                
                if (response.ok) {
                    showSuccess('Thank you for your feedback! This will help improve the model.');
                } else {
                    const errorData = await response.json();
                    showError(`Failed to submit feedback: ${errorData.message || 'Unknown error'}`);
                }
            } catch (feedbackError) {
                console.error('Error submitting feedback:', feedbackError);
                showError('Failed to submit feedback. Please try again.');
            }
            
            // Reload detections to reflect changes
            loadDetections();
        } catch (error) {
            console.error('Error submitting feedback:', error);
            showError('Failed to submit feedback.');
        }
    }
}

// Delete detection
async function deleteDetection(detectionId) {
    if (confirm('Are you sure you want to delete this detection? This action cannot be undone.')) {
        try {
            // Call API to delete detection
            await fetch(`/api/detections/${detectionId}/`, {
                method: 'DELETE',
                headers: {
                    'X-CSRFToken': getCSRFToken()
                }
            });
            
            // Reload detections
            loadDetections();
            showSuccess('Detection deleted successfully.');
        } catch (error) {
            console.error('Error deleting detection:', error);
            showError('Failed to delete detection.');
        }
    }
}

// Show loading message
function showLoadingMessage() {
    document.getElementById('detectionResults').innerHTML = `
        <div class="detection-actions-container">
            <button class="btn btn-secondary" id="refreshDetections" style="margin-right: 10px;" disabled>
                <i class="fas fa-sync-alt"></i> Refresh
            </button>
            <button class="btn btn-danger" id="clearAllDetections" disabled>
                <i class="fas fa-trash"></i> Clear All
            </button>
        </div>
        <p class="loading-message">Loading detections...</p>
    `;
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

// Clear all detections
async function clearAllDetections() {
    if (!confirm('Are you sure you want to delete ALL detections? This action cannot be undone.')) {
        return;
    }
    
    try {
        // Disable the button during processing
        const clearAllBtn = document.getElementById('clearAllDetections');
        if (clearAllBtn) {
            clearAllBtn.disabled = true;
            clearAllBtn.textContent = 'Clearing...';
        }
        
        // Call API to delete all detections
        const response = await fetch('/api/detections/clear-all/', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': getCSRFToken()
            }
        });
        
        if (response.ok) {
            // Reload detections
            loadDetections();
            showSuccess('All detections cleared successfully.');
        } else {
            throw new Error('Failed to clear detections');
        }
    } catch (error) {
        console.error('Error clearing detections:', error);
        showError('Failed to clear all detections.');
        
        // Re-enable the button
        const clearAllBtn = document.getElementById('clearAllDetections');
        if (clearAllBtn) {
            clearAllBtn.disabled = false;
            clearAllBtn.textContent = 'Clear All Detections';
        }
    }
}

// Remove individual detection
async function removeDetection(detectionId, element) {
    if (confirm('Are you sure you want to remove this detection?')) {
        try {
            const response = await fetch(`/api/detections/${detectionId}/`, {
                method: 'DELETE',
                headers: {
                    'X-CSRFToken': getCSRFToken()
                }
            });
            
            if (response.ok) {
                // Remove the detection element from the UI
                const detectionItem = element.closest('.detection-list-item');
                if (detectionItem) {
                    detectionItem.remove();
                    
                    // Check if this was the last detection in the group
                    const group = detectionItem.closest('.video-detection-group');
                    if (group && group.querySelector('.detection-list-item') === null) {
                        // Remove the entire group if it has no more detections
                        group.remove();
                    }
                }
                showSuccess('Detection removed successfully.');
            } else {
                throw new Error('Failed to remove detection');
            }
        } catch (error) {
            console.error('Error removing detection:', error);
            showError('Failed to remove detection.');
        }
    }
}

// Open fullscreen image
function openFullscreenImage(imageSrc) {
    const modal = document.getElementById('fullscreenModal');
    const modalImg = document.getElementById('fullscreenImage');
    
    if (modal && modalImg) {
        modal.style.display = 'block';
        modalImg.src = imageSrc;
    }
}

// Close fullscreen image
function closeFullscreenImage() {
    const modal = document.getElementById('fullscreenModal');
    if (modal) {
        modal.style.display = 'none';
    }
}