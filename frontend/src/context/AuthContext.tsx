"use client";

import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { useRouter, usePathname } from 'next/navigation';
import { apiGet, apiPost } from '@/services/api';
import { AuthState, TokenPair, MeResponse } from '@/types/auth';
import { toast } from 'react-hot-toast';

interface AuthContextValue {
  auth: AuthState;
  loginAdmin: (username: string, password: string) => Promise<void>;
  loginTenant: (apiKey: string) => Promise<void>;
  logout: () => void;
  refreshAccessToken: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

const initialState: AuthState = {
  isAuthenticated: false,
  role: null,
  userId: null,
  displayName: null,
  accessToken: null,
  refreshToken: null,
  isLoading: true,
};

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [auth, setAuth] = useState<AuthState>(initialState);
  const router = useRouter();
  const pathname = usePathname();

  const setSession = useCallback((tokens: TokenPair) => {
    localStorage.setItem('access_token', tokens.access_token);
    localStorage.setItem('refresh_token', tokens.refresh_token);
    localStorage.setItem('user_role', tokens.role);
    
    // Set cookies for middleware
    const expiry = new Date();
    expiry.setDate(expiry.getDate() + 7);
    document.cookie = `access_token=${tokens.access_token}; path=/; expires=${expiry.toUTCString()}; SameSite=Lax`;
    document.cookie = `user_role=${tokens.role}; path=/; expires=${expiry.toUTCString()}; SameSite=Lax`;
  }, []);

  const clearSession = useCallback(() => {
    localStorage.removeItem('access_token');
    localStorage.removeItem('refresh_token');
    localStorage.removeItem('user_role');
    
    // Clear cookies
    document.cookie = "access_token=; path=/; expires=Thu, 01 Jan 1970 00:00:00 GMT";
    document.cookie = "user_role=; path=/; expires=Thu, 01 Jan 1970 00:00:00 GMT";
    
    setAuth({ ...initialState, isLoading: false });
  }, []);

  const getCookie = (name: string) => {
    const value = `; ${document.cookie}`;
    const parts = value.split(`; ${name}=`);
    if (parts.length === 2) return parts.pop()?.split(';').shift();
    return null;
  };

  const hydrate = useCallback(async () => {
    const accessToken = localStorage.getItem('access_token') || getCookie('access_token');
    const refreshToken = localStorage.getItem('refresh_token');
    const role = (localStorage.getItem('user_role') || getCookie('user_role')) as 'admin' | 'tenant' | null;

    if (!accessToken || !refreshToken || !role) {
      setAuth(prev => ({ ...prev, isLoading: false }));
      return;
    }

    try {
      const response = await apiGet<MeResponse>('/auth/me');
      if (response.success && response.data) {
        setAuth({
          isAuthenticated: true,
          role: response.data.role,
          userId: response.data.id,
          displayName: response.data.display_name || response.data.username || null,
          accessToken,
          refreshToken,
          isLoading: false,
        });
      } else {
        throw new Error("Failed to validate session");
      }
    } catch (err) {
      console.error("Hydration failed:", err);
      // Try refresh if me fails?
      clearSession();
    }
  }, [clearSession]);

  useEffect(() => {
    hydrate();
  }, [hydrate]);

  const loginAdmin = async (username: string, password: string) => {
    const response = await apiPost<TokenPair>('/auth/admin/login', { username, password });
    if (response.success && response.data) {
      setSession(response.data);
      await hydrate();
      router.push('/admin/dashboard');
      toast.success("Welcome, Administrator");
    } else {
      throw new Error(response.error?.message || "Invalid credentials");
    }
  };

  const loginTenant = async (apiKey: string) => {
    const response = await apiPost<TokenPair>('/auth/tenant/login', { api_key: apiKey });
    if (response.success && response.data) {
      setSession(response.data);
      await hydrate();
      router.push('/dashboard');
      toast.success("Successfully connected instance");
    } else {
      throw new Error(response.error?.message || "Invalid API Key");
    }
  };

  const refreshAccessToken = async () => {
    const refreshToken = localStorage.getItem('refresh_token');
    if (!refreshToken) return;

    try {
      const response = await apiPost<{ access_token: string }>('/auth/refresh', { refresh_token: refreshToken });
      if (response.success && response.data) {
        localStorage.setItem('access_token', response.data.access_token);
        setAuth(prev => ({ ...prev, accessToken: response.data!.access_token }));
      }
    } catch (err) {
      logout();
    }
  };

  const logout = useCallback(() => {
    const role = auth.role;
    clearSession();
    if (role === 'admin') {
      router.push('/admin/login');
    } else {
      router.push('/login');
    }
    toast.success("Logged out safely");
  }, [auth.role, clearSession, router]);

  return (
    <AuthContext.Provider value={{ auth, loginAdmin, loginTenant, logout, refreshAccessToken }}>
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (context === undefined) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};
