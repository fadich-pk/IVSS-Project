// static/ivss_api.js - Frontend API Connector
class IVSS_API {
    constructor() {
        this.baseURL = '/api';
    }

    // Get CSRF token
    getCSRFToken() {
        const cookieValue = document.cookie
            .split('; ')
            .find(row => row.startsWith('csrftoken='))
            ?.split('=')[1];
        return cookieValue;
    }

    // Video API
    async uploadVideo(file, title = null) {
        const formData = new FormData();
        formData.append('video_file', file);
        formData.append('title', title || file.name);

        const response = await fetch(`${this.baseURL}/videos/`, {
            method: 'POST',
            body: formData,
            headers: {
                'X-CSRFToken': this.getCSRFToken()
            }
        });
        return response.json();
    }

    async getVideos() {
        const response = await fetch(`${this.baseURL}/videos/`);
        return response.json();
    }

    async getVideo(id) {
        const response = await fetch(`${this.baseURL}/videos/${id}/`);
        return response.json();
    }

    // Detection API
    async getDetections(videoId = null, frameSelectionType = 'all') {
        let url = `${this.baseURL}/detections/`;
        if (videoId) {
            // Use key-frames endpoint for video-specific requests
            // By default, get all frames in segments ('all'), or use 'key' for just start/end frames
            url = `${this.baseURL}/detections/key-frames/?video_id=${videoId}&selection_type=${frameSelectionType}`;
        }
        
        // Create a timeout promise
        const timeoutPromise = new Promise((_, reject) => {
            setTimeout(() => reject(new Error('Request timeout')), 30000); // 30 second timeout
        });
        
        try {
            // Race the fetch request against the timeout
            const response = await Promise.race([
                fetch(url),
                timeoutPromise
            ]);
            
            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }
            
            const result = await response.json();
            
            // If using key-frames endpoint, return the detections array from the response
            if (videoId && result.detections !== undefined) {
                return result.detections;
            }
            
            return result;
        } catch (error) {
            if (error.message === 'Request timeout') {
                throw new Error('Request timed out. The server might be processing a large amount of data.');
            }
            throw error;
        }
    }

    async markFalseAlarm(detectionId) {
        const response = await fetch(`${this.baseURL}/detections/${detectionId}/mark_false_alarm/`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': this.getCSRFToken()
            }
        });
        return response.json();
    }

    // Live Session API
    async startLiveSession() {
        const response = await fetch(`${this.baseURL}/live-sessions/start/`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': this.getCSRFToken()
            }
        });
        return response.json();
    }

    async stopLiveSession(sessionId) {
        const response = await fetch(`${this.baseURL}/live-sessions/${sessionId}/stop/`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': this.getCSRFToken()
            }
        });
        return response.json();
    }
}

// Global instance
window.ivssAPI = new IVSS_API();