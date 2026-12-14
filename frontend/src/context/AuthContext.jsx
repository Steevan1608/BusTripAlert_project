import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import {
  authApi,
  clearTokens,
  demoApi,
  getAccessToken,
  getRefreshToken,
  onAuthEvent,
  operatorApi,
  setTokens,
} from '../api/client';

const AuthContext = createContext(null);

export function getDashboardPathForRole(role) {
  switch (role) {
    case 'ADMIN':
      return '/dashboard/admin';
    case 'OPERATOR':
      return '/dashboard/operator';
    case 'DEMO':
      return '/dashboard/demo';
    default:
      return '/dashboard/passenger';
  }
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  const hydrateSession = useCallback(async () => {
    const access = getAccessToken();
    const refresh = getRefreshToken();
    if (!access && !refresh) {
      setUser(null);
      setLoading(false);
      return;
    }

    try {
      const res = await authApi.getProfile();
      setUser(res.data?.data?.user || null);
    } catch {
      clearTokens();
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    hydrateSession();
    return onAuthEvent((event) => {
      if (event.type === 'TOKENS_CLEARED') {
        setUser(null);
      }
    });
  }, [hydrateSession]);

  const login = async (email, password) => {
    const res = await authApi.login({ email, password });
    const data = res.data?.data || {};
    setTokens({ access: data.access, refresh: data.refresh });
    setUser(data.user);
    return data.user;
  };

  const loginDemo = async (email, password, internalKey) => {
    const res = await demoApi.login({ email, password }, internalKey);
    const data = res.data?.data || {};
    setTokens({ access: data.access, refresh: data.refresh });
    setUser(data.user);
    return data.user;
  };

  const registerPassenger = async (payload) => {
    const res = await authApi.registerPassenger(payload);
    return res.data?.data;
  };

  const registerOperator = async (payload) => {
    const res = await operatorApi.register(payload);
    return res.data?.data;
  };

  const refreshProfile = async () => {
    const res = await authApi.getProfile();
    const nextUser = res.data?.data?.user || null;
    setUser(nextUser);
    return nextUser;
  };

  const logout = async () => {
    const refresh = getRefreshToken();
    try {
      if (getAccessToken()) {
        await authApi.logout(refresh);
      }
    } catch {
      // Clear client tokens even if server session already expired
    } finally {
      clearTokens();
      setUser(null);
    }
  };

  const value = {
    user,
    operatorProfile: user?.operator_profile || null,
    isAuthenticated: Boolean(user),
    loading,
    login,
    loginDemo,
    registerPassenger,
    registerOperator,
    refreshProfile,
    logout,
    getDashboardPathForRole,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used within AuthProvider');
  return ctx;
}
