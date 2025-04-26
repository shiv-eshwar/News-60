import axios from 'axios';

// Create an Axios instance
const apiClient = axios.create({
    // In Docker, the Nginx proxy forwards /api to the backend
    baseURL: '/api',
});

// --- Authentication Calls ---

export const loginUser = async (username, password) => {
    const params = new URLSearchParams();
    params.append('username', username);
    params.append('password', password);

    const response = await apiClient.post('/auth/token', params, {
        headers: {
            'Content-Type': 'application/x-www-form-urlencoded',
        },
    });
    return response.data;
};

export const registerUser = async (username, email, password) => {
    const response = await apiClient.post('/auth/register', {
        username,
        email,
        password,
    });
    return response.data;
};

// --- News Calls ---

export const getNews = async (category = 'all', page = 1) => {
    const response = await apiClient.get(`/news/${category}?page=${page}`);
    return response.data;
};

export default apiClient;
