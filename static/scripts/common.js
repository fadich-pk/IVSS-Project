// Common JavaScript functionality for all pages
console.log('Loading common.js');

// Navbar toggle functionality
document.addEventListener('DOMContentLoaded', function() {
    const hamburger = document.getElementById('hamburger');
    const navLinks = document.querySelector('.nav-links');
    
    if (hamburger && navLinks) {
        hamburger.addEventListener('click', function() {
            hamburger.classList.toggle('active');
            navLinks.classList.toggle('active');
        });
        
        // Handle navigation link clicks
        document.querySelectorAll('.nav-links a').forEach(link => {
            link.addEventListener('click', (e) => {
                e.preventDefault();
                console.log('Navigation link clicked:', link.getAttribute('data-page'));
                const page = link.getAttribute('data-page');
                navigateToPage(page);
            });
        });
        
        // Handle Start Surveillance button click
        const startSurveillanceBtn = document.getElementById('startSurveillanceBtn');
        if (startSurveillanceBtn) {
            startSurveillanceBtn.addEventListener('click', (e) => {
                e.preventDefault();
                navigateToPage('surveillance');
            });
        }
        
        // Handle logo click
        const navLogo = document.querySelector('.nav-logo a');
        if (navLogo) {
            navLogo.addEventListener('click', (e) => {
                e.preventDefault();
                navigateToPage('home');
            });
        }
    }
    
    // Set active page based on current URL
    setActivePage();
    
    // Show correct page section based on current URL
    showCorrectPage();
    
    // Initialize notification system
    initializeNotificationSystem();
    
    // Start notification polling
    setTimeout(() => {
        startNotificationPolling();
        connectNotificationWebSocket();
        // Request browser notification permissions on app load
        requestBrowserNotificationPermission();
    }, 100); // Small delay to ensure navigation is set up first
});

// Set active page in navigation
function setActivePage() {
    const currentPage = getCurrentPage();
    console.log('Setting active page in navigation:', currentPage);
    const navLinks = document.querySelectorAll('.nav-links a');
    
    navLinks.forEach(link => {
        link.classList.remove('active');
        if (link.getAttribute('data-page') === currentPage) {
            link.classList.add('active');
            console.log('Activated navigation link for page:', currentPage);
        }
    });
}

// Show correct page section based on current URL
function showCorrectPage() {
    const currentPage = getCurrentPage();
    console.log('Showing correct page for current path:', window.location.pathname, 'page:', currentPage);
    
    // Hide all page sections
    document.querySelectorAll('.page-section').forEach(section => {
        section.classList.remove('active');
    });
    
    // Show the correct page section
    let pageId;
    switch(currentPage) {
        case 'library':
            pageId = 'library-page';
            break;
        case 'surveillance':
            pageId = 'surveillance-page';
            break;
        case 'detection':
            pageId = 'detection-page';
            break;
        case 'help':
            pageId = 'help-page';
            break;
        case 'home':
        default:
            pageId = 'home-page';
            break;
    }
    
    console.log('Attempting to show page with ID:', pageId);
    
    const pageElement = document.getElementById(pageId);
    if (pageElement) {
        pageElement.classList.add('active');
        console.log('Successfully showed page:', pageId);
        
        // Initialize specific pages when they are shown
        if (pageId === 'detection-page') {
            // Trigger detection page initialization
            console.log('Initializing detection page');
            const event = new Event('detectionPageShown');
            document.dispatchEvent(event);
        }
    } else {
        console.log('Page element not found:', pageId);
    }
}

// Get current page from URL
function getCurrentPage() {
    const path = window.location.pathname;
    console.log('Getting current page from path:', path);
    
    if (path === '/' || path === '/index.html') {
        console.log('Current page is: home');
        return 'home';
    } else if (path.includes('/library')) {
        console.log('Current page is: library');
        return 'library';
    } else if (path.includes('/surveillance')) {
        console.log('Current page is: surveillance');
        return 'surveillance';
    } else if (path.includes('/detection')) {
        console.log('Current page is: detection');
        return 'detection';
    } else if (path.includes('/help')) {
        console.log('Current page is: help');
        return 'help';
    }
    
    console.log('Defaulting to home page');
    return 'home';
}

// Page navigation function
function navigateToPage(page) {
    console.log('Navigating to page:', page);
    
    // Update URL without page reload to maintain single-page app behavior
    const urls = {
        'home': '/',
        'library': '/library',
        'surveillance': '/surveillance',
        'detection': '/detection',
        'help': '/help'
    };
    
    // Update the URL without reloading the page
    if (urls[page]) {
        window.history.pushState({}, '', urls[page]);
    }
    
    // Show the correct page section
    showCorrectPage();
    
    // Set active page in navigation
    setActivePage();
}

// Notification system
const activeNotifications = new Map();
const notificationHistory = new Set();
const notificationEventTracker = new Map();
const dropdownNotifications = []; // Store notifications for dropdown
const shownNotifications = new Set(); // Track notifications already shown on screen
const unreadNotifications = new Set(); // Track unread notifications for badge count
let notificationPollingInterval = null;

// Browser notification permission status
let browserNotificationPermission = 'default';

// Request browser notification permission
async function requestBrowserNotificationPermission() {
    if (!('Notification' in window)) {
        console.log('This browser does not support desktop notification');
        return false;
    }
    
    if (Notification.permission === 'granted') {
        browserNotificationPermission = 'granted';
        return true;
    }
    
    if (Notification.permission !== 'denied') {
        try {
            const permission = await Notification.requestPermission();
            browserNotificationPermission = permission;
            return permission === 'granted';
        } catch (error) {
            console.error('Error requesting notification permission:', error);
            return false;
        }
    }
    
    return false;
}

// Show browser notification
function showBrowserNotification(title, options = {}) {
    // Only show browser notifications for important events
    if (browserNotificationPermission !== 'granted' || !('Notification' in window)) {
        return;
    }
    
    try {
        const notification = new Notification(title, {
            body: options.body || '',
            icon: options.icon || '/static/images/favicon.ico',
            ...options
        });
        
        // Handle click event
        if (options.onclick) {
            notification.onclick = options.onclick;
        }
        
        // Auto-close after 10 seconds
        setTimeout(() => {
            notification.close();
        }, 10000);
        
        return notification;
    } catch (error) {
        console.error('Error showing browser notification:', error);
    }
}

// Notification types
const NOTIFICATION_TYPES = {
    SUCCESS: 'success',
    ERROR: 'error',
    WARNING: 'warning',
    INFO: 'info'
};

// Create notification container if it doesn't exist
function createNotificationContainer() {
    let container = document.getElementById('notification-container');
    if (!container) {
        container = document.createElement('div');
        container.id = 'notification-container';
        container.style.cssText = `
            position: fixed;
            top: 20px;
            right: 20px;
            z-index: 10000;
            width: 350px;
            max-width: 90vw;
        `;
        document.body.appendChild(container);
    }
    return container;
}

// Get notification container height for stacking
function getNotificationContainerHeight() {
    const container = document.getElementById('notification-container');
    return container ? container.offsetHeight : 0;
}

// Generate unique notification ID
function generateNotificationId(type, message) {
    // Use encodeURIComponent to handle non-ASCII characters safely
    const encodedMessage = encodeURIComponent(message);
    // Use atob for base64 encoding instead of btoa to handle non-ASCII
    let encoded;
    try {
        // For non-ASCII characters, use a more robust encoding
        encoded = btoa(unescape(encodeURIComponent(message)));
    } catch (e) {
        // Fallback: create a simple hash-based ID if encoding fails
        encoded = Array.from(message).reduce((hash, char) => {
            return ((hash << 5) - hash + char.charCodeAt(0)) | 0;
        }, 0).toString(36);
    }
    return `${type}-${encoded.slice(0, 20)}-${Date.now()}`;
}

// Generate notification key for duplicate detection (without timestamp)
function generateNotificationKey(type, message) {
    // Use encodeURIComponent to handle non-ASCII characters safely
    let encoded;
    try {
        // For non-ASCII characters, use a more robust encoding
        encoded = btoa(unescape(encodeURIComponent(message)));
    } catch (e) {
        // Fallback: create a simple hash-based key if encoding fails
        encoded = Array.from(message).reduce((hash, char) => {
            return ((hash << 5) - hash + char.charCodeAt(0)) | 0;
        }, 0).toString(36);
    }
    return `${type}-${encoded.slice(0, 20)}`;
}

// Generate event-based notification ID to prevent duplicate events
function generateEventNotificationId(eventType, eventId) {
    return `${eventType}-${eventId}`;
}

// Check if event notification already exists
function hasEventNotification(eventType, eventId) {
    const eventKey = generateEventNotificationId(eventType, eventId);
    return notificationEventTracker.has(eventKey);
}

// Register event notification
function registerEventNotification(eventType, eventId) {
    const eventKey = generateEventNotificationId(eventType, eventId);
    notificationEventTracker.set(eventKey, Date.now());
}

// Initialize notification system - load shown notifications from localStorage
function initializeNotificationSystem() {
    try {
        const savedShown = localStorage.getItem('ivss_shown_notifications');
        if (savedShown) {
            const savedIds = JSON.parse(savedShown);
            savedIds.forEach(id => shownNotifications.add(id));
            console.log('Loaded', savedIds.length, 'previously shown notifications from localStorage');
        } else {
            console.log('No previously shown notifications found in localStorage');
        }
    } catch (e) {
        console.error('Error loading shown notifications from localStorage:', e);
        // Initialize with empty array if there's an error
        localStorage.setItem('ivss_shown_notifications', JSON.stringify([]));
    }
}

// Clean up old event notifications (older than 1 hour)
function cleanupOldEventNotifications() {
    const oneHourAgo = Date.now() - (60 * 60 * 1000);
    for (const [key, timestamp] of notificationEventTracker.entries()) {
        if (timestamp < oneHourAgo) {
            notificationEventTracker.delete(key);
        }
    }
    
    // Also clean up shown notifications set periodically to prevent memory leaks
    if (shownNotifications.size > 100) {
        // Clear the set if it gets too large (notifications are ephemeral anyway)
        shownNotifications.clear();
    }
}

// Save shown notifications to localStorage to persist across page refreshes
function saveShownNotifications() {
    try {
        const shownIds = Array.from(shownNotifications);
        localStorage.setItem('ivss_shown_notifications', JSON.stringify(shownIds));
        console.log('Saved', shownIds.length, 'shown notifications to localStorage');
    } catch (e) {
        console.error('Error saving shown notifications to localStorage:', e);
    }
}

// Show notification
function showNotification(type, message, duration = 5000, eventType = null, eventId = null, link = null, addToDropdown = true) {
    // If this is an event-based notification, check if we've already shown it
    if (eventType && eventId) {
        if (hasEventNotification(eventType, eventId)) {
            console.log('Duplicate event notification prevented:', eventType, eventId);
            return;
        }
        console.log('Registering new event notification:', eventType, eventId);
        // Register this event notification
        registerEventNotification(eventType, eventId);
    }
    
    // Clean up old event notifications periodically
    if (Math.random() < 0.1) { // 10% chance to clean up
        cleanupOldEventNotifications();
    }
    
    // Note: API polling handles fetching notifications
    // Don't fetch here to avoid duplicate API calls
    
    // Create notification container
    const container = createNotificationContainer();
    
    // Generate unique ID to prevent duplicates
    const notificationId = generateNotificationId(type, message);
    const notificationKey = generateNotificationKey(type, message);
    
    // Check if notification already exists
    if (activeNotifications.has(notificationId) || notificationHistory.has(notificationKey)) {
        console.log('Duplicate notification prevented:', message);
        return;
    }
    
    // Add to history to prevent future duplicates
    notificationHistory.add(notificationKey);
    
    // Create notification element
    const notification = document.createElement('div');
    notification.id = notificationId;
    notification.className = 'ivss-notification';
    notification.dataset.link = link || '';
    
    // Set styles based on type
    let backgroundColor, borderColor, icon;
    switch(type) {
        case NOTIFICATION_TYPES.SUCCESS:
            backgroundColor = '#d4edda';
            borderColor = '#c3e6cb';
            icon = 'fa-check-circle';
            break;
        case NOTIFICATION_TYPES.ERROR:
            backgroundColor = '#f8d7da';
            borderColor = '#f5c6cb';
            icon = 'fa-exclamation-circle';
            break;
        case NOTIFICATION_TYPES.WARNING:
            backgroundColor = '#fff3cd';
            borderColor = '#ffeaa7';
            icon = 'fa-exclamation-triangle';
            break;
        case NOTIFICATION_TYPES.INFO:
        default:
            backgroundColor = '#d1ecf1';
            borderColor = '#bee5eb';
            icon = 'fa-info-circle';
            break;
    }
    
    notification.style.cssText = `
        background: ${backgroundColor};
        border-left: 4px solid ${borderColor};
        border-radius: 4px;
        padding: 15px;
        margin-bottom: 10px;
        box-shadow: 0 2px 8px rgba(0,0,0,0.15);
        transform: translateX(100%);
        opacity: 0;
        transition: all 0.3s ease;
        position: relative;
        overflow: hidden;
        cursor: ${link ? 'pointer' : 'default'};
    `;
    
    // Check if this is a video completion notification with detections
    const isVideoCompleteWithDetections = eventType === 'video_analysis' && message.includes('detections found');
    
    // Add content
    notification.innerHTML = `
        <div style="display: flex; align-items: flex-start; gap: 10px;">
            <i class="fas ${icon}" style="font-size: 1.2rem; margin-top: 2px;"></i>
            <div style="flex: 1;">
                <div style="font-weight: 500; margin-bottom: 5px;">${message}</div>
                ${isVideoCompleteWithDetections ? '<div style="font-size: 0.8rem; color: #1e40af; margin-top: 5px; font-weight: 500;">See in detections page</div>' : '<div style="font-size: 0.8rem; opacity: 0.8;">Just now</div>'}
            </div>
            <button class="notification-close" style="
                background: none;
                border: none;
                font-size: 1rem;
                cursor: pointer;
                padding: 0;
                width: 20px;
                height: 20px;
                display: flex;
                align-items: center;
                justify-content: center;
                border-radius: 50%;
                transition: background 0.2s;
            " onmouseover="this.style.background='rgba(0,0,0,0.1)';" onmouseout="this.style.background='none';">
                &times;
            </button>
        </div>
    `;
    
    // Add to container
    container.appendChild(notification);
    
    // Store reference
    activeNotifications.set(notificationId, {
        element: notification,
        timeout: null
    });
    
    // Position for stacking
    const containerHeight = getNotificationContainerHeight();
    notification.style.top = `${containerHeight}px`;
    
    // Animate in
    setTimeout(() => {
        notification.style.transform = 'translateX(0)';
        notification.style.opacity = '1';
    }, 10);
    
    // Add click handler to mark as read
    notification.addEventListener('click', (e) => {
        // Don't process if clicking on close button
        if (e.target.classList.contains('notification-close')) return;
        // Mark notification as read in backend
        markNotificationAsRead(notificationId);
        // Redirect if there's a link
        if (link) {
            window.location.href = link;
        }
        hideNotification(notificationId);
    });
    
    // Add close functionality
    const closeBtn = notification.querySelector('.notification-close');
    closeBtn.addEventListener('click', (e) => {
        e.stopPropagation(); // Prevent triggering the main notification click
        // Mark notification as read in backend
        markNotificationAsRead(notificationId);
        hideNotification(notificationId);
    });
    
    // Auto-hide after duration
    if (duration > 0) {
        const timeout = setTimeout(() => {
            hideNotification(notificationId);
        }, duration);
        
        // Update timeout reference
        const notificationData = activeNotifications.get(notificationId);
        if (notificationData) {
            notificationData.timeout = timeout;
        }
    }
    
    // Add to dropdown notifications if requested
    if (addToDropdown) {
        const notificationObj = {
            id: notificationId,
            type: type,
            message: message,
            timestamp: new Date()
        };
        
        dropdownNotifications.push(notificationObj);
        console.log('Added notification to dropdown. Total notifications:', dropdownNotifications.length, 'Notification object:', notificationObj);
        console.log('Current dropdown notifications array:', dropdownNotifications);
        
        // Add to unread notifications
        if (!unreadNotifications.has(notificationId)) {
            unreadNotifications.add(notificationId);
            updateNotificationBadge(); // Update badge count when adding unread notification
        }
        
        updateNotificationDropdown();
    }
    
    // Play notification sound
    const notificationSound = document.getElementById('notificationSound');
    if (notificationSound) {
        notificationSound.play().catch(e => console.log('Audio play error:', e));
    }
    
    // Show browser notification for important events (warnings and errors)
    if (type === NOTIFICATION_TYPES.WARNING || type === NOTIFICATION_TYPES.ERROR) {
        showBrowserNotification('IVSS Alert', {
            body: message,
            icon: '/static/images/favicon.ico'
        });
    }
    
    return notificationId;
}

// Hide notification
function hideNotification(notificationId) {
    console.log('Hiding notification with ID:', notificationId);
    const notificationData = activeNotifications.get(notificationId);
    if (notificationData) {
        const { element, timeout } = notificationData;
        
        // Clear timeout if exists
        if (timeout) {
            clearTimeout(timeout);
        }
        
        // Animate out
        element.style.transform = 'translateX(100%)';
        element.style.opacity = '0';
        
        // Remove after animation
        setTimeout(() => {
            if (element.parentNode) {
                element.parentNode.removeChild(element);
            }
            activeNotifications.delete(notificationId);
            
            // DO NOT remove from dropdown - notifications should persist in dropdown
            // removeNotificationFromDropdown(notificationId);
            
            // Reposition remaining notifications
            repositionNotifications();
        }, 300);
    }
    // Note: We don't remove from dropdown when hiding, only when user explicitly dismisses
}

// Reposition notifications after one is removed
function repositionNotifications() {
    const container = document.getElementById('notification-container');
    if (!container) return;
    
    let cumulativeHeight = 0;
    const notifications = container.children;
    
    for (let i = 0; i < notifications.length; i++) {
        const notification = notifications[i];
        notification.style.top = `${cumulativeHeight}px`;
        cumulativeHeight += notification.offsetHeight + 10; // 10px spacing
    }
}

// Update notification badge only
function updateNotificationBadge() {
    const badge = document.getElementById('notificationBadge');
    
    // Update badge count based on unread notifications
    const count = unreadNotifications.size;
    console.log('Updating badge with unread count:', count);
    if (badge) {
        badge.textContent = count;
        badge.style.display = count > 0 ? 'block' : 'none';
        console.log('Badge display set to:', badge.style.display);
    }
}

// Update notification dropdown
function updateNotificationDropdown() {
    console.log('Updating notification dropdown. Current notifications count:', dropdownNotifications.length);
    const dropdownContainer = document.getElementById('dropdownNotifications');
    
    console.log('Dropdown container found:', !!dropdownContainer);
    if (!dropdownContainer) return;
    
    updateNotificationBadge();
    
    // Update dropdown content
    if (dropdownNotifications.length === 0) {
        console.log('No notifications to display');
        dropdownContainer.innerHTML = '<p class="no-notifications">No notifications</p>';
        return;
    }
    
    console.log('Displaying', dropdownNotifications.length, 'notifications');
    // Sort notifications by timestamp (newest first)
    const sortedNotifications = [...dropdownNotifications].sort((a, b) => b.timestamp - a.timestamp);
    
    // Generate HTML for notifications
    let html = '';
    sortedNotifications.forEach(notification => {
        let iconClass = '';
        let iconColor = '';
        
        switch(notification.type) {
            case NOTIFICATION_TYPES.SUCCESS:
                iconClass = 'fa-check-circle';
                iconColor = 'var(--success-color)';
                break;
            case NOTIFICATION_TYPES.ERROR:
                iconClass = 'fa-exclamation-circle';
                iconColor = 'var(--danger-color)';
                break;
            case NOTIFICATION_TYPES.WARNING:
                iconClass = 'fa-exclamation-triangle';
                iconColor = 'var(--warning-color)';
                break;
            case NOTIFICATION_TYPES.INFO:
            default:
                iconClass = 'fa-info-circle';
                iconColor = 'var(--primary-color)';
                break;
        }
        
        // Format time
        const timeString = notification.timestamp.toLocaleTimeString([], {hour: '2-digit', minute:'2-digit'});
        
        html += `
            <div class="notification-item" data-notification-id="${notification.id}">
                <i class="fas ${iconClass} icon" style="color: ${iconColor};"></i>
                <div class="content">
                    <div class="message">${notification.message}</div>
                    <div class="time">${timeString}</div>
                </div>
                <button class="close-btn" data-notification-id="${notification.id}" title="Remove">&times;</button>
            </div>
        `;
    });
    
    console.log('Generated HTML for dropdown:', html);
    dropdownContainer.innerHTML = html;
    console.log('Dropdown container updated with notifications');
    
    // Add event listeners to close buttons
    document.querySelectorAll('.notification-item .close-btn').forEach(btn => {
        btn.addEventListener('click', function() {
            const notificationId = this.getAttribute('data-notification-id');
            removeNotificationFromDropdown(notificationId);
        });
    });
}

// Remove specific notification from dropdown
function removeNotificationFromDropdown(notificationId) {
    const index = dropdownNotifications.findIndex(n => n.id === notificationId);
    if (index !== -1) {
        const removedNotification = dropdownNotifications.splice(index, 1)[0];
        console.log('Removed notification from dropdown. Total notifications:', dropdownNotifications.length, 'Removed notification:', removedNotification);
        // Also remove from unread notifications
        unreadNotifications.delete(notificationId);
        updateNotificationDropdown();
    }
}

// Convenience functions
function showSuccessNotification(message, duration, eventType = null, eventId = null, link = null, addToDropdown = true) {
    return showNotification(NOTIFICATION_TYPES.SUCCESS, message, duration, eventType, eventId, link, addToDropdown);
}

function showErrorNotification(message, duration, eventType = null, eventId = null, link = null, addToDropdown = true) {
    return showNotification(NOTIFICATION_TYPES.ERROR, message, duration, eventType, eventId, link, addToDropdown);
}

function showWarningNotification(message, duration, eventType = null, eventId = null, link = null, addToDropdown = true) {
    return showNotification(NOTIFICATION_TYPES.WARNING, message, duration, eventType, eventId, link, addToDropdown);
}

function showInfoNotification(message, duration, eventType = null, eventId = null, link = null, addToDropdown = true) {
    return showNotification(NOTIFICATION_TYPES.INFO, message, duration, eventType, eventId, link, addToDropdown);
}

// Event-based notification functions
function showLiveMonitoringStartedNotification() {
    return showSuccessNotification('Live monitoring started successfully.', 5000, 'live_monitoring', 'started_' + Date.now());
}

function showLiveMonitoringStoppedNotification() {
    return showInfoNotification('Live monitoring stopped.', 5000, 'live_monitoring', 'stopped_' + Date.now());
}

function showLiveMonitoringErrorNotification(message) {
    return showErrorNotification(message, 5000, 'live_monitoring', 'error_' + Date.now());
}

// Video upload success notification
function showVideoUploadSuccessNotification() {
    // Create a unique event ID based on timestamp to ensure it always shows
    const eventId = 'upload_' + Date.now();
    
    // Show popup message
    const notificationId = showSuccessNotification('Video uploaded successfully', 5000, 'video_upload', eventId);
    
    // The notification is automatically saved to the menu and increases the unread badge count
    // through the existing notification system
    
    // Do NOT trigger a device-level notification
    
    return notificationId;
}

function showVideoUploadErrorNotification(message) {
    return showErrorNotification(message, 5000, 'video_upload', 'error_' + Date.now());
}

// Removed unwanted video analysis notifications to keep only the two required ones

// Video processing completed notification
function showVideoProcessingCompletedNotification(videoName, detectionCount, link) {
    let message;
    if (detectionCount === 0) {
        message = `Your video ${videoName} processing completed successfully, no anomalies found`;
    } else {
        message = `Your video ${videoName} processing completed successfully, ${detectionCount} anomalies found`;
    }
    
    // For WebSocket notifications, we want to show them every time they come in
    // The deduplication is handled at the event level in the calling functions
    const notificationId = showSuccessNotification(message, 10000, 'video_complete', null, link, true);
    
    // Show device-level notification
    showBrowserNotification('IVSS Video Processing Complete', {
        body: message,
        icon: '/static/images/favicon.ico',
        onclick: link ? () => {
            window.location.href = link;
        } : null
    });
    
    return notificationId;
}

function showVideoAnalysisErrorNotification(message) {
    // Show in-app notification
    const notificationId = showErrorNotification(message, 5000, 'video_analysis', 'error_' + Date.now());
    
    // Also show browser notification for errors
    showBrowserNotification('IVSS Video Processing Failed', {
        body: message,
        icon: '/static/images/favicon.ico'
    });
    
    return notificationId;
}

function showAnomalyDetectedNotification(confidence, detectionId) {
    const confidencePercent = (confidence * 100).toFixed(1);
    const message = `Anomaly detected with ${confidencePercent}% confidence.`;
    const notificationId = showWarningNotification(message, 10000, 'anomaly_detection', detectionId + '_' + Date.now());
    
    // Also show browser notification for high-confidence anomalies
    if (confidence >= 0.85) {
        showBrowserNotification('IVSS Anomaly Detected', {
            body: message,
            icon: '/static/images/favicon.ico'
        });
    }
    
    return notificationId;
}

// Show live detection notification
function showLiveDetectionNotification(detectionType, detectionTime, notificationId, link) {
    const message = `Live Monitoring Alert: ${detectionType} detected at ${detectionTime}`;
    const fullNotificationId = showWarningNotification(message, 10000, 'live_detection', notificationId);
    
    // Always show browser notification for live detections (critical)
    showBrowserNotification('IVSS Live Detection Alert', {
        body: message,
        icon: '/static/images/favicon.ico',
        onclick: link ? () => {
            window.location.href = link;
        } : null
    });
    
    return fullNotificationId;
}

// Mark notification as read in backend
async function markNotificationAsRead(notificationId) {
    try {
        await fetch(`/api/notifications/${notificationId}/mark_read/`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': getCSRFToken()
            }
        });
    } catch (error) {
        console.error('Error marking notification as read:', error);
    }
}

// Clear notification history (for testing)
function clearNotificationHistory() {
    notificationHistory.clear();
}

// Fetch notifications from API
async function fetchNotificationsFromAPI() {
    try {
        const response = await fetch('/api/notifications/unread/?format=json');
        if (response.ok) {
            const notifications = await response.json();
            // Update dropdown with fetched notifications
            updateDropdownWithNotifications(notifications);
        }
    } catch (error) {
        console.error('Error fetching notifications:', error);
    }
}

// Update dropdown with fetched notifications
function updateDropdownWithNotifications(notifications) {
    // Add new notifications to dropdown (avoid duplicates)
    notifications.forEach(notification => {
        // Check if notification already exists in dropdown
        const existsInDropdown = dropdownNotifications.some(n => n.id === notification.id);
        if (!existsInDropdown) {
            dropdownNotifications.push({
                id: notification.id,
                message: notification.message,
                timestamp: new Date(notification.created_at),
                type: notification.notification_type
            });
        }
        
        // Add to unread notifications if the notification is not read
        if (notification.is_read === false && !unreadNotifications.has(notification.id)) {
            unreadNotifications.add(notification.id);
        }
        
        // Check if notification has already been shown to prevent duplicates
        // Use the notification ID as the key to ensure each notification is only shown once
        const notificationKey = notification.id;
        
        // Log for debugging
        console.log(`Handling notification ${notification.id} from API polling of type ${notification.notification_type}: ${notification.message}`);
        console.log(`Already shown? ${shownNotifications.has(notificationKey)}`);
        
        if (!shownNotifications.has(notificationKey)) {
            // Mark as shown and display notification
            shownNotifications.add(notificationKey);
            saveShownNotifications();
            console.log(`Showing notification ${notification.id} from API polling for the first time`);
            showNotificationByType(notification);
            
            // Don't automatically mark as read when shown as popup
            // Notification remains unread until user explicitly marks it
        } else {
            console.log(`Notification ${notification.id} already shown, skipping from API polling`);
        }
    });
    
    // Keep only the most recent 20 notifications
    dropdownNotifications.sort((a, b) => b.timestamp - a.timestamp);
    dropdownNotifications.splice(20);
    
    // Update the dropdown UI
    updateNotificationDropdown();
    
    // Ensure badge count is updated
    updateNotificationBadge();
}

// Clear all notifications via API
async function clearAllNotificationsAPI() {
    try {
        // First mark all as read for immediate UI update
        await fetch('/api/notifications/mark_all_read/', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': getCSRFToken()
            }
        });
        
        // Then actually delete all notifications from database
        await fetch('/api/notifications/destroy_all/', {
            method: 'DELETE',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': getCSRFToken()
            }
        });
    } catch (error) {
        console.error('Error clearing notifications:', error);
    }
}

// Start polling for notifications
function startNotificationPolling() {
    if (notificationPollingInterval) {
        clearInterval(notificationPollingInterval);
    }
    
    // Poll every 30 seconds
    notificationPollingInterval = setInterval(fetchNotificationsFromAPI, 30000);
    
    // Fetch immediately
    fetchNotificationsFromAPI();
}

// Stop polling for notifications
function stopNotificationPolling() {
    if (notificationPollingInterval) {
        clearInterval(notificationPollingInterval);
        notificationPollingInterval = null;
    }
}

// Connect to notification WebSocket
function connectNotificationWebSocket(retryCount = 0) {
    try {
        // Limit retries to prevent infinite loop
        if (retryCount > 10) {
            console.log('Max retry attempts reached for notification WebSocket');
            // Ensure polling is active if WebSocket fails completely
            if (!notificationPollingInterval) {
                notificationPollingInterval = setInterval(fetchNotificationsFromAPI, 30000); // Poll every 30 seconds
            }
            return;
        }
        
        // Get the current protocol (http or https)
        const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
        // Get the host (hostname and port)
        const host = window.location.host;
        // Create WebSocket connection for notifications
        const wsUrl = `${protocol}//${host}/ws/notifications/`;
        
        // Create WebSocket connection for notifications
        const notificationWs = new WebSocket(wsUrl);
        
        notificationWs.onopen = function() {
            console.log('Notification WebSocket connection established');
            
            // If WebSocket is successful, clear any existing polling to avoid duplicates
            if (notificationPollingInterval) {
                clearInterval(notificationPollingInterval);
                notificationPollingInterval = null;
            }
        };
        
        notificationWs.onmessage = function(event) {
            try {
                const data = JSON.parse(event.data);
                if (data.type === 'notification') {
                    // Handle incoming notification
                    handleIncomingNotification(data.notification);
                }
            } catch (error) {
                // Silently handle parsing errors to avoid console output
            }
        };
        
        notificationWs.onerror = function(error) {
            // Silent error handling - no console output
            // WebSocket failed, ensure polling continues
            if (notificationPollingInterval) {
                clearInterval(notificationPollingInterval);
            }
            // Restart polling to ensure notifications still work with standard interval
            notificationPollingInterval = setInterval(fetchNotificationsFromAPI, 30000); // Poll every 30 seconds like normal polling
        };
        
        notificationWs.onclose = function() {
            // Silent close handling - no console output
            
            // WebSocket closed, ensure polling continues
            if (!notificationPollingInterval) {
                // If no polling is active, start it
                notificationPollingInterval = setInterval(fetchNotificationsFromAPI, 30000); // Poll every 30 seconds
            }
            // Try to reconnect after 30 seconds to avoid excessive reconnection attempts
            setTimeout(() => connectNotificationWebSocket(retryCount + 1), 30000);
        };
        
        // Store reference to WebSocket
        window.notificationWs = notificationWs;
    } catch (error) {
        // Silent error handling - no console output
        
        // If WebSocket fails completely, ensure polling is active
        if (!notificationPollingInterval) {
            notificationPollingInterval = setInterval(fetchNotificationsFromAPI, 30000); // Poll every 30 seconds
        }
    }
}

// Handle incoming notification from WebSocket
function handleIncomingNotification(notification) {
    // Add to dropdown notifications
    const notificationData = {
        id: notification.id,
        message: notification.message,
        timestamp: new Date(notification.created_at),
        type: notification.notification_type
    };
    
    // Check if notification already exists in dropdown
    const existsInDropdown = dropdownNotifications.some(n => n.id === notificationData.id);
    if (!existsInDropdown) {
        dropdownNotifications.push(notificationData);
        // Keep only the most recent 20 notifications
        dropdownNotifications.sort((a, b) => b.timestamp - a.timestamp);
        dropdownNotifications.splice(20);
        updateNotificationDropdown();
    }
    
    // Add to unread notifications if not already read
    if (!notification.is_read && !unreadNotifications.has(notification.id)) {
        unreadNotifications.add(notification.id);
        updateNotificationBadge(); // Update badge count when adding unread notification
    }
    
    // Check if notification has already been shown to prevent duplicates
    // Use the notification ID as the key to ensure each notification is only shown once
    const notificationKey = notification.id;
    
    // Log for debugging
    console.log(`Handling notification ${notification.id} of type ${notification.notification_type}: ${notification.message}`);
    console.log(`Already shown? ${shownNotifications.has(notificationKey)}`);
    
    if (!shownNotifications.has(notificationKey)) {
        // Mark as shown and display notification
        shownNotifications.add(notificationKey);
        saveShownNotifications();
        console.log(`Showing notification ${notification.id} for the first time`);
        showNotificationByType(notification);
        
        // Don't automatically mark as read when shown as popup
        // Notification remains unread until user explicitly marks it
    } else {
        console.log(`Notification ${notification.id} already shown, skipping`);
    }
}

// Show notification by type
function showNotificationByType(notification) {
    switch (notification.notification_type) {
        case 'detection':
            // Check if this is a live monitoring alert
            if (notification.message.startsWith('Live Monitoring Alert:')) {
                // Extract detection type and time from message
                const detectionMatch = notification.message.match(/Live Monitoring Alert: (.+) detected at (.+)/);
                if (detectionMatch) {
                    const detectionType = detectionMatch[1];
                    const detectionTime = detectionMatch[2];
                    showLiveDetectionNotification(detectionType, detectionTime, notification.id, notification.link);
                } else {
                    showLiveDetectionNotification('Anomaly', '', notification.id, notification.link);
                }
            } else {
                // Regular detection notification
                showAnomalyDetectedNotification(parseFloat(notification.message.match(/(\d+(?:\.\d+)?)%/)?.[1] || 0), notification.id);
            }
            break;
        case 'video_complete':
            // Extract video name and detection count from message
            const videoNameMatch = notification.message.match(/Your video "([^"]+)" processing completed successfully/);
                    
            // Handle both 'X anomalies found' and 'no anomalies found' cases
            const anomaliesFoundMatch = notification.message.match(/(\d+) anomalies found/);
            const noAnomaliesMatch = notification.message.match(/no anomalies found/);
                    
            const videoName = videoNameMatch ? videoNameMatch[1] : 'Unknown';
            const detectionCount = anomaliesFoundMatch ? parseInt(anomaliesFoundMatch[1]) : (noAnomaliesMatch ? 0 : 0);
                    
            showVideoProcessingCompletedNotification(videoName, detectionCount, notification.link);
            break;
        case 'video_failed':
            showVideoAnalysisErrorNotification(notification.message);
            break;
        case 'video_upload':
            // Differentiate between upload and delete based on message content
            if (notification.message.includes('deleted successfully')) {
                // This is a delete notification - show as info notification
                showInfoNotification(notification.message, 5000, 'video_delete', notification.id, notification.link);
            } else if (notification.message.includes('uploaded successfully')) {
                // This is an upload notification
                showSuccessNotification(notification.message, 5000, 'video_upload', notification.id, notification.link);
            } else {
                // Fallback for other video_upload notifications
                showInfoNotification(notification.message, 5000, null, null, notification.link);
            }
            break;
        case 'system':
            showInfoNotification(notification.message, 5000, null, null, notification.link);
            break;
        default:
            showInfoNotification(notification.message, 5000, null, null, notification.link);
            break;
    }
}

// Save shown notifications before page unload
window.addEventListener('beforeunload', function() {
    saveShownNotifications();
});

// Save shown notifications on page hide (mobile browsers, etc.)
window.addEventListener('pagehide', function() {
    saveShownNotifications();
});

// Clear all notifications
function clearAllNotifications() {
    console.log('Clearing all notifications');
    // Clear dropdown notifications
    dropdownNotifications.length = 0;
    // Clear unread notifications
    unreadNotifications.clear();
    updateNotificationDropdown();
    
    // Clear active notifications
    const container = document.getElementById('notification-container');
    if (container) {
        container.innerHTML = '';
    }
    activeNotifications.clear();
    
    // Update badge
    const badge = document.getElementById('notificationBadge');
    if (badge) {
        badge.textContent = '0';
        badge.style.display = 'none';
    }
    
    // Also clear notifications from API
    clearAllNotificationsAPI();
    
    console.log('All notifications cleared');
}

// Test notification system (for testing purposes)
function testNotificationSystem() {
    console.log('Testing notification system...');
    
    // Test success notification
    showSuccessNotification('Test success notification');
    
    // Test error notification
    showErrorNotification('Test error notification');
    
    // Test warning notification
    showWarningNotification('Test warning notification');
    
    // Test info notification
    showInfoNotification('Test info notification');
    
    // Test event-based notifications
    showLiveMonitoringStartedNotification();
    showLiveMonitoringStoppedNotification();
    showLiveMonitoringErrorNotification('Test camera error');
    
    showVideoUploadSuccessNotification();
    showVideoUploadErrorNotification('Test upload error');
    
    showVideoAnalysisErrorNotification('Test analysis error');
    
    // Test video processing completed notification
    showVideoProcessingCompletedNotification('test_video.mp4', 3, '/detection');
    
    showAnomalyDetectedNotification(95.5, 'test-detection-001');
    
    console.log('Notification system test completed');
}

// Initialize notification dropdown functionality
document.addEventListener('DOMContentLoaded', function() {
    // Request browser notification permission
    requestBrowserNotificationPermission();
    
    // Add click event to notification icon
    const notificationIcon = document.getElementById('notificationIcon');
    if (notificationIcon) {
        notificationIcon.addEventListener('click', function(e) {
            console.log('Notification icon clicked');
            e.stopPropagation();
            toggleNotificationDropdown();
        });
    }
    
    // Add click event to clear all button
    const clearAllBtn = document.getElementById('clearAllNotifications');
    if (clearAllBtn) {
        clearAllBtn.addEventListener('click', function(e) {
            console.log('Clear all notifications button clicked');
            e.stopPropagation();
            clearAllNotifications();
        });
    }
    
    // Handle notification item clicks
    document.addEventListener('click', function(e) {
        const notificationItem = e.target.closest('.notification-item');
        const closeButton = e.target.closest('.close-btn');
        
        if (notificationItem && !closeButton) {
            console.log('Notification item clicked');
            const notificationId = notificationItem.getAttribute('data-notification-id');
            // Mark notification as read in backend
            markNotificationAsRead(notificationId);
            // Remove notification from dropdown when user clicks on it
            removeNotificationFromDropdown(notificationId);
        }
        
        if (closeButton) {
            console.log('Close button clicked');
            const notificationId = closeButton.getAttribute('data-notification-id');
            // Mark notification as read in backend
            markNotificationAsRead(notificationId);
            // Remove notification from dropdown when user clicks close button
            removeNotificationFromDropdown(notificationId);
        }
    });
    
    // Test notifications (remove this in production)
    // testNotificationSystem();
    
    // Test that notifications are stored in dropdown
    // Uncomment the following lines to test:
    // setTimeout(() => {
    //     showSuccessNotification('Test notification for dropdown');
    // }, 1000);
    
    // Verify dropdown functionality is working
    console.log('Notification system initialized. Dropdown notifications array length:', dropdownNotifications.length);
    
    // Start WebSocket connection for real-time notifications
    connectNotificationWebSocket();
    
    // Add a test notification to verify the system is working
    // Uncomment the following lines to test:
    // setTimeout(() => {
    //     showSuccessNotification('Test notification for dropdown');
    //     console.log('Added test notification. Dropdown notifications array length:', dropdownNotifications.length);
    // }, 2000);
    
    // Add a test notification immediately to verify the system is working
    // setTimeout(() => {
    //     showSuccessNotification('Notification system is working');
    //     console.log('Added test notification. Dropdown notifications array length:', dropdownNotifications.length);
    // }, 1000);
});

// Toggle notification dropdown
function toggleNotificationDropdown() {
    console.log('Toggling notification dropdown');
    const dropdown = document.getElementById('notificationDropdown');
    if (dropdown) {
        const isVisible = dropdown.style.display === 'flex';
        console.log('Dropdown currently visible:', isVisible);
        dropdown.style.display = isVisible ? 'none' : 'flex';
        console.log('Dropdown display set to:', dropdown.style.display);
        
        // Log current notifications in dropdown
        console.log('Current notifications in dropdown:', dropdownNotifications);
        
        // Close dropdown when clicking outside
        if (!isVisible) {
            setTimeout(() => {
                const closeHandler = (e) => {
                    if (!dropdown.contains(e.target) && !document.getElementById('notificationIcon').contains(e.target)) {
                        dropdown.style.display = 'none';
                        document.removeEventListener('click', closeHandler);
                    }
                };
                document.addEventListener('click', closeHandler);
            }, 10);
        }
    }
}

// Handle browser back/forward buttons
window.addEventListener('popstate', function(event) {
    showCorrectPage();
    setActivePage();
});
