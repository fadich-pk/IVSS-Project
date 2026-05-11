/**
 * Authentication Module for IVSS
 * Handles user login, registration, session management
 */

const Auth = {
    // Current user data
    currentUser: null,
    isAuthenticated: false,
    
    /**
     * Initialize authentication system
     */
    async init() {
        // Check if user is already authenticated
        await this.checkAuthStatus();
    },
    
    /**
     * Check authentication status
     */
    async checkAuthStatus() {
        try {
            const response = await fetch('/api/accounts/status/', {
                credentials: 'include'
            });
            
            if (response.ok) {
                const data = await response.json();
                this.isAuthenticated = data.authenticated;
                this.currentUser = data.user || null;
                this.updateUI();
                return this.isAuthenticated;
            }
        } catch (error) {
            console.error('Error checking auth status:', error);
        }
        return false;
    },
    
    /**
     * Login user
     */
    async login(username, password, rememberMe = false) {
        try {
            const response = await fetch('/api/accounts/login/', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': getCSRFToken()
                },
                credentials: 'include',
                body: JSON.stringify({
                    username: username,
                    password: password,
                    remember_me: rememberMe
                })
            });
            
            const data = await response.json();
            
            if (response.ok) {
                this.isAuthenticated = true;
                this.currentUser = data.user;
                this.updateUI();
                return { success: true, message: data.message };
            } else {
                return { success: false, error: data.error || 'Login failed' };
            }
        } catch (error) {
            console.error('Login error:', error);
            return { success: false, error: 'Network error' };
        }
    },
    
    /**
     * Register new user
     */
    async register(userData) {
        try {
            const response = await fetch('/api/accounts/register/', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': getCSRFToken()
                },
                credentials: 'include',
                body: JSON.stringify(userData)
            });
            
            const data = await response.json();
            
            if (response.ok) {
                this.isAuthenticated = true;
                this.currentUser = data.user;
                this.updateUI();
                return { success: true, message: data.message };
            } else {
                return { success: false, errors: data };
            }
        } catch (error) {
            console.error('Registration error:', error);
            return { success: false, error: 'Network error' };
        }
    },
    
    /**
     * Logout user
     */
    async logout() {
        try {
            const response = await fetch('/api/accounts/logout/', {
                method: 'POST',
                headers: {
                    'X-CSRFToken': getCSRFToken()
                },
                credentials: 'include'
            });
            
            if (response.ok) {
                this.isAuthenticated = false;
                this.currentUser = null;
                this.updateUI();
                return true;
            }
        } catch (error) {
            console.error('Logout error:', error);
        }
        return false;
    },
    
    /**
     * Get current user
     */
    async getCurrentUser() {
        if (this.currentUser) {
            return this.currentUser;
        }
        
        try {
            const response = await fetch('/api/accounts/me/', {
                credentials: 'include'
            });
            
            if (response.ok) {
                const data = await response.json();
                this.currentUser = data.user;
                return this.currentUser;
            }
        } catch (error) {
            console.error('Error getting current user:', error);
        }
        return null;
    },
    
    /**
     * Update user profile
     */
    async updateProfile(profileData) {
        try {
            const formData = new FormData();
            
            // Add text fields
            for (const key in profileData) {
                if (key !== 'profile_picture') {
                    formData.append(key, profileData[key]);
                }
            }
            
            // Add profile picture if exists
            if (profileData.profile_picture instanceof File) {
                formData.append('profile_picture', profileData.profile_picture);
            }
            
            const response = await fetch('/api/accounts/profile/update/', {
                method: 'PUT',
                headers: {
                    'X-CSRFToken': getCSRFToken()
                },
                credentials: 'include',
                body: formData
            });
            
            const data = await response.json();
            
            if (response.ok) {
                this.currentUser = data.user;
                this.updateUI();
                return { success: true, message: data.message };
            } else {
                return { success: false, error: data.error };
            }
        } catch (error) {
            console.error('Profile update error:', error);
            return { success: false, error: 'Network error' };
        }
    },
    
    /**
     * Require authentication for an action
     */
    requireAuth(callback) {
        console.log('🔐 Auth check - isAuthenticated:', this.isAuthenticated);
        if (this.isAuthenticated) {
            console.log('✅ Auth passed, executing callback');
            callback();
        } else {
            console.log('❌ Not authenticated, showing login modal');
            // Show login modal
            const loginModal = document.getElementById('loginModal');
            if (loginModal) {
                loginModal.classList.add('active');
            } else {
                console.error('❌ Login modal not found in DOM!');
            }
        }
    },
    
    /**
     * Update UI based on authentication state
     */
    updateUI() {
        const authBtn = document.getElementById('authBtn');
        const authIcon = document.getElementById('authIcon');
        const authText = document.getElementById('authText');
        const profileIcon = document.getElementById('profileIcon');
        
        if (authBtn && authIcon && authText) {
            if (this.isAuthenticated) {
                authIcon.className = 'fas fa-sign-out-alt';
                authText.textContent = 'Logout';
                
                // Update profile icon to show user initials or picture
                if (profileIcon && this.currentUser) {
                    // Check if user has a profile picture
                    if (this.currentUser.profile && this.currentUser.profile.profile_picture) {
                        profileIcon.innerHTML = `
                            <img src="${this.currentUser.profile.profile_picture}" alt="Profile" style="
                                width: 40px;
                                height: 40px;
                                border-radius: 50%;
                                object-fit: cover;
                                cursor: pointer;
                            ">
                        `;
                    } else {
                        const initials = this.getUserInitials();
                        profileIcon.innerHTML = `
                            <div style="
                                width: 40px;
                                height: 40px;
                                border-radius: 50%;
                                background: linear-gradient(135deg, var(--primary-color), var(--primary-dark));
                                color: white;
                                display: flex;
                                align-items: center;
                                justify-content: center;
                                font-weight: 600;
                                font-size: 1.1rem;
                                cursor: pointer;
                            ">${initials}</div>
                        `;
                    }
                }
            } else {
                authIcon.className = 'fas fa-sign-in-alt';
                authText.textContent = 'Login';
                
                // Reset profile icon to default
                if (profileIcon) {
                    profileIcon.innerHTML = '<i class="fas fa-user-circle"></i>';
                }
            }
        }
        
        // Update profile info if exists
        if (this.currentUser) {
            const profileName = document.getElementById('profileName');
            const profileEmail = document.getElementById('profileEmail');
            
            if (profileName) {
                profileName.value = this.currentUser.first_name + ' ' + this.currentUser.last_name;
            }
            if (profileEmail) {
                profileEmail.value = this.currentUser.email;
            }
        }
        
        // Trigger custom event for other modules
        window.dispatchEvent(new CustomEvent('authStateChanged', {
            detail: {
                isAuthenticated: this.isAuthenticated,
                user: this.currentUser
            }
        }));
    },
    
    /**
     * Get user initials for profile icon
     */
    getUserInitials() {
        if (!this.currentUser) return '?';
        
        const firstName = this.currentUser.first_name || '';
        const lastName = this.currentUser.last_name || '';
        const username = this.currentUser.username || '';
        
        if (firstName && lastName) {
            return (firstName.charAt(0) + lastName.charAt(0)).toUpperCase();
        } else if (firstName) {
            return firstName.substring(0, 2).toUpperCase();
        } else if (username) {
            return username.substring(0, 2).toUpperCase();
        }
        return '?';
    }
};

// Initialize on page load
if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => Auth.init());
} else {
    Auth.init();
}
