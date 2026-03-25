import axios, { AxiosResponse, AxiosError, InternalAxiosRequestConfig } from 'axios';
import { APIResponse } from '../types/api';

const api = axios.create({
  // Base URL includes /api/v1 for all service calls
  baseURL: process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1',
  headers: {
    'Content-Type': 'application/json',
  },
});

// Request interceptor to add Authorization header
api.interceptors.request.use(
  (config: InternalAxiosRequestConfig) => {
    if (typeof window !== 'undefined') {
      const token = localStorage.getItem('access_token');
      if (token && config.headers) {
        config.headers.Authorization = `Bearer ${token}`;
      }
    }
    return config;
  },
  (error) => {
    return Promise.reject(error);
  }
);

// Response interceptor to handle global errors and unauthorized access
api.interceptors.response.use(
  (response: AxiosResponse<APIResponse<any>>) => {
    return response;
  },
  async (error: AxiosError<APIResponse<any>>) => {
    const originalRequest = error.config as any;

    // Handle 401 Unauthorized - Token Refresh Logic
    if (error.response?.status === 401 && !originalRequest._retry) {
      originalRequest._retry = true;
      
      if (typeof window !== 'undefined') {
        const refreshToken = localStorage.getItem('refresh_token');
        if (refreshToken) {
          try {
            // Attempt to refresh token
            const refreshRes = await axios.post<APIResponse<{access_token: string}>>(
              `${api.defaults.baseURL}/auth/refresh`,
              { refresh_token: refreshToken }
            );
            
            if (refreshRes.data.success && refreshRes.data.data) {
              const newToken = refreshRes.data.data.access_token;
              localStorage.setItem('access_token', newToken);
              
              // Retry original request with new token
              if (originalRequest.headers) {
                originalRequest.headers.Authorization = `Bearer ${newToken}`;
              }
              return axios(originalRequest);
            }
          } catch (refreshErr) {
            // Refresh failed - force logout
            localStorage.removeItem('access_token');
            localStorage.removeItem('refresh_token');
            localStorage.removeItem('user_role');
            if (!window.location.pathname.includes('/login')) {
              window.location.href = '/login';
            }
          }
        }
      }
    }

    // Extract formatted error from backend if available
    if (error.response?.data?.error) {
      return Promise.reject(error.response.data.error);
    }
    
    const fallbackError = {
      code: 'NETWORK_ERROR',
      message: error.message || 'An unexpected error occurred.',
    };
    return Promise.reject(fallbackError);
  }
);

export const apiGet = <T>(url: string, params?: any): Promise<APIResponse<T>> =>
  api.get<APIResponse<T>>(url, { params }).then(res => res.data);

export const apiPost = <T>(url: string, data?: any): Promise<APIResponse<T>> =>
  api.post<APIResponse<T>>(url, data).then(res => res.data);

export const apiPut = <T>(url: string, data?: any): Promise<APIResponse<T>> =>
  api.put<APIResponse<T>>(url, data).then(res => res.data);

export const apiPatch = <T>(url: string, data?: any): Promise<APIResponse<T>> =>
  api.patch<APIResponse<T>>(url, data).then(res => res.data);

export const apiPostForm = <T>(url: string, formData: FormData): Promise<APIResponse<T>> =>
  api.post<APIResponse<T>>(url, formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  }).then(res => res.data);

export default api;
