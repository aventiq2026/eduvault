import React, { createContext, useContext, useEffect, useState } from 'react';
import { apiRequest, clearAuthTokens, getAccessToken, setAuthTokens } from '../lib/api';

export interface Membership {
  id: string;
  institution_id: string;
  role: string;
  permissions: string[];
}

export interface AuthUser {
  id: string;
  email: string;
  full_name: string;
  phone?: string;
  country?: string;
  role: string;
  is_verified?: boolean;
  mfa_enabled: boolean;
  preferred_theme: 'light' | 'dark' | 'system';
  preferred_locale: string;
  memberships: Membership[];
}

interface AuthContextValue {
  user: AuthUser | null;
  loading: boolean;
  login: (email: string, password: string, mfaCode?: string) => Promise<AuthUser>;
  register: (data: { email: string; password: string; full_name: string; role: string; country?: string; phone?: string }) => Promise<AuthUser & { verification_required?: boolean }>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(true);

  const refreshUser = async () => {
    if (!getAccessToken()) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      const me = await apiRequest<AuthUser>('/auth/me');
      setUser(me);
    } catch {
      clearAuthTokens();
      setUser(null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    refreshUser();
  }, []);

  const login = async (email: string, password: string, mfaCode?: string) => {
    const res = await apiRequest<{ user: AuthUser; access_token: string; refresh_token: string }>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password, mfa_code: mfaCode || undefined }),
    });
    setAuthTokens(res.access_token, res.refresh_token);
    setUser(res.user);
    return res.user;
  };

  const register = async (data: { email: string; password: string; full_name: string; role: string; country?: string; phone?: string }) => {
    const res = await apiRequest<{ user: AuthUser; access_token?: string; refresh_token?: string; verification_required?: boolean }>('/auth/register', {
      method: 'POST',
      body: JSON.stringify(data),
    });
    if (res.access_token && res.refresh_token) {
      setAuthTokens(res.access_token, res.refresh_token);
      setUser(res.user);
    }
    return { ...res.user, verification_required: res.verification_required };
  };

  const logout = async () => {
    const refresh = localStorage.getItem('eduvault_refresh_token');
    try {
      if (refresh) {
        await apiRequest('/auth/logout', { method: 'POST', body: JSON.stringify({ refresh_token: refresh }) });
      }
    } catch {
      // ignore logout network errors
    }
    clearAuthTokens();
    setUser(null);
  };

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout, refreshUser }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
