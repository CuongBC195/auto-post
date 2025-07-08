// Facebook OAuth Helper for Frontend
class FacebookAuth {
    constructor(apiBaseUrl = 'https://solid-melons-jump.loca.lt/api/v1/facebook') {
        this.apiBaseUrl = apiBaseUrl;
        this.popup = null;
    }

    // Khởi tạo Facebook OAuth flow
    async initiateAuth() {
        try {
            const response = await fetch(`${this.apiBaseUrl}/auth/facebook/init`);
            const data = await response.json();
            
            if (!response.ok) {
                throw new Error(data.detail || 'Không thể khởi tạo Facebook OAuth');
            }

            return data;
        } catch (error) {
            console.error('Lỗi khởi tạo Facebook OAuth:', error);
            throw error;
        }
    }

    // Mở popup window để đăng nhập Facebook và lấy token
    async openAuthPopup() {
        try {
            // Lấy auth URL từ backend
            const { auth_url, state } = await this.initiateAuth();
            
            // Lưu state để verify sau này
            sessionStorage.setItem('facebook_auth_state', state);
            
            // Mở popup window
            const popupWidth = 600;
            const popupHeight = 600;
            const left = (window.screen.width - popupWidth) / 2;
            const top = (window.screen.height - popupHeight) / 2;
            
            this.popup = window.open(
                auth_url,
                'facebook_auth',
                `width=${popupWidth},height=${popupHeight},left=${left},top=${top},scrollbars=yes,resizable=yes`
            );

            // Lắng nghe message từ popup hoặc kiểm tra URL redirect
            return new Promise((resolve, reject) => {
                const checkClosed = setInterval(() => {
                    if (this.popup.closed) {
                        clearInterval(checkClosed);
                        reject(new Error('User đã đóng popup'));
                    }
                }, 1000);

                // Kiểm tra URL của popup để lấy token
                const checkUrl = setInterval(() => {
                    try {
                        if (this.popup.closed) {
                            clearInterval(checkUrl);
                            return;
                        }

                        const currentUrl = this.popup.location.href;
                        
                        // Nếu URL chứa callback và có code parameter
                        if (currentUrl.includes('/auth/facebook/callback') && currentUrl.includes('code=')) {
                            clearInterval(checkUrl);
                            clearInterval(checkClosed);
                            
                            // Lấy code từ URL
                            const urlParams = new URLSearchParams(currentUrl.split('?')[1]);
                            const code = urlParams.get('code');
                            const returnedState = urlParams.get('state');
                            
                            if (code && returnedState === state) {
                                // Gọi callback API để lấy token
                                this.getTokenFromCode(code, returnedState)
                                    .then(resolve)
                                    .catch(reject);
                            } else {
                                reject(new Error('Code hoặc state không hợp lệ'));
                            }
                        }
                    } catch (error) {
                        // CORS error khi kiểm tra URL, tiếp tục
                    }
                }, 500);
            });

        } catch (error) {
            console.error('Lỗi mở popup Facebook OAuth:', error);
            throw error;
        }
    }

    // Gọi callback API để lấy user access token
    async getTokenFromCode(code, state) {
        try {
            const response = await fetch(`${this.apiBaseUrl}/auth/facebook/callback?code=${code}&state=${state}`);
            const data = await response.json();
            
            if (!response.ok) {
                throw new Error(data.detail || 'Không thể lấy token từ Facebook');
            }

            return data.user_access_token;
        } catch (error) {
            console.error('Lỗi lấy token:', error);
            throw error;
        }
    }

    // Lưu tất cả Facebook Pages và Instagram accounts
    async saveAccounts(userAccessToken) {
        try {
            const response = await fetch(`${this.apiBaseUrl}/save-accounts`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'Authorization': `Bearer ${this.getAuthToken()}`
                },
                body: JSON.stringify({
                    user_access_token: userAccessToken
                })
            });

            const data = await response.json();
            
            if (!response.ok) {
                throw new Error(data.detail || 'Không thể lưu tài khoản');
            }

            return data;
        } catch (error) {
            console.error('Lỗi lưu tài khoản:', error);
            throw error;
        }
    }

    // Lấy auth token của user (từ localStorage, context, etc.)
    getAuthToken() {
        // Thay đổi logic này theo cách bạn lưu auth token
        return localStorage.getItem('auth_token') || 
               sessionStorage.getItem('auth_token') ||
               localStorage.getItem('access_token') ||
               sessionStorage.getItem('access_token');
    }

    // Flow hoàn chỉnh: đăng nhập Facebook và lưu tài khoản
    async completeAuthFlow() {
        try {
            console.log('Bắt đầu Facebook OAuth flow...');
            
            // Bước 1: Mở popup và lấy user access token
            const userAccessToken = await this.openAuthPopup();
            console.log('Đã lấy được user access token');
            
            // Bước 2: Lưu tất cả tài khoản
            const savedAccounts = await this.saveAccounts(userAccessToken);
            console.log('Đã lưu tài khoản:', savedAccounts);
            
            return savedAccounts;
        } catch (error) {
            console.error('Lỗi trong Facebook OAuth flow:', error);
            throw error;
        }
    }

    // Chỉ lấy token mà không lưu tài khoản
    async getTokenOnly() {
        try {
            console.log('Bắt đầu lấy Facebook token...');
            
            const userAccessToken = await this.openAuthPopup();
            console.log('Đã lấy được user access token');
            
            return userAccessToken;
        } catch (error) {
            console.error('Lỗi lấy token:', error);
            throw error;
        }
    }

    // Đóng popup nếu còn mở
    closePopup() {
        if (this.popup && !this.popup.closed) {
            this.popup.close();
        }
    }
}

// Export cho module systems
if (typeof module !== 'undefined' && module.exports) {
    module.exports = FacebookAuth;
}

// Export cho ES6 modules
if (typeof exports !== 'undefined') {
    exports.FacebookAuth = FacebookAuth;
} 