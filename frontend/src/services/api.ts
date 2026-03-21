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
      const token = localStorage.getItem('auth_token') || 'test-bypass-token';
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
  (error: AxiosError<APIResponse<any>>) => {
    // Handle 401 Unauthorized - DISABLED FOR TESTING
    if (error.response?.status === 401) {
      console.warn("401 Unauthorized detected, but redirection is disabled for testing.");
      /*
      if (typeof window !== 'undefined') {
        localStorage.removeItem('auth_token');
        localStorage.removeItem('tenant_id');
        if (!window.location.pathname.includes('/auth/login')) {
          window.location.href = '/auth/login';
        }
      }
      */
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

export const apiPostForm = <T>(url: string, formData: FormData): Promise<APIResponse<T>> =>
  api.post<APIResponse<T>>(url, formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  }).then(res => res.data);

export default api;
