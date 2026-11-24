import React, { createContext, useState, useEffect } from 'react';
import axios from 'axios';
import { api, forgotPassword as apiForgotPassword, resetPassword as apiResetPassword } from '../services/api';
import { trackEvent } from '../services/analytics';

export const AuthContext = createContext();

export const AuthProvider = ({ children }) => {
    const [user, setUser] = useState(null);
    const [loading, setLoading] = useState(true);

    useEffect(() => {
        // Recover user from localStorage on mount
        const storedUser = localStorage.getItem('user');
        const token = localStorage.getItem('token');
        if (storedUser && token) {
            setUser(JSON.parse(storedUser));
        }
        setLoading(false);
    }, []);

    const login = async (username, password) => {
        const formData = new URLSearchParams();
        formData.append('username', username);
        formData.append('password', password);

        const response = await api.post('/token', formData, {
            headers: {
                'Content-Type': 'application/x-www-form-urlencoded'
            }
        });
        
        const { access_token, user: userData } = response.data;
        
        localStorage.setItem('token', access_token);
        localStorage.setItem('user', JSON.stringify(userData));
        setUser(userData);
        trackEvent('login');
        return userData;
    };

    const register = async (userData) => {
        await api.post('/register', userData);
        trackEvent('cadastro', userData.ocupacao ? { ocupacao: userData.ocupacao } : undefined);
        // After register, automatically login
        return login(userData.username, userData.password);
    };

    const forgotPassword = async (email) => {
        return apiForgotPassword(email);
    };

    const resetPassword = async (email, code, newPassword) => {
        return apiResetPassword(email, code, newPassword);
    };

    const logout = () => {
        localStorage.removeItem('token');
        localStorage.removeItem('user');
        setUser(null);
    };

    return (
        <AuthContext.Provider value={{ user, login, logout, register, forgotPassword, resetPassword, loading }}>
            {children}
        </AuthContext.Provider>
    );
};
