import React, { createContext, useState, useEffect, useContext } from 'react';
import { loginUser as apiLogin } from '../services/api';
import apiClient from '../services/api';

const AuthContext = createContext(null);

export const AuthProvider = ({ children }) => {
    // Initialize token from localStorage to persist session
    const [token, setToken] = useState(() => localStorage.getItem('news60-token'));

    // This effect runs whenever the token changes
    useEffect(() => {
        if (token) {
            // Store token for subsequent requests and page reloads
            localStorage.setItem('news60-token', token);
            // Set the authorization header for all future API calls
            apiClient.defaults.headers.common['Authorization'] = `Bearer ${token}`;
        } else {
            // Clear token and authorization header on logout
            localStorage.removeItem('news60-token');
            delete apiClient.defaults.headers.common['Authorization'];
        }
    }, [token]);

    // Function to handle user login
    const login = async (username, password) => {
        const data = await apiLogin(username, password);
        setToken(data.access_token);
    };

    // Function to handle user logout
    const logout = () => {
        setToken(null);
    };

    // The value provided to all consuming components
    const value = {
        token,
        login,
        logout,
        isAuthenticated: !!token, // Boolean flag for easy checking
    };

    return (
        <AuthContext.Provider value={value}>
            {children}
        </AuthContext.Provider>
    );
};

// Custom hook for easy access to the AuthContext
export const useAuth = () => {
    return useContext(AuthContext);
};
