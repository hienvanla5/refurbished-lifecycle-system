import { App as AntApp } from 'antd';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';

import { authApi } from '../api/authApi';
import { registerAuthHandlers, tokenStorage } from '../api/client';
import { humanizeApiMessage } from '../constants/deviceMeta';
import { WEB_ALLOWED_ROLES } from '../constants/navigation';
import { AuthContext } from './authContextStore';

export function AuthProvider({ children }) {
  const { message } = AntApp.useApp();
  const navigate = useNavigate();
  const location = useLocation();

  const [token, setToken] = useState(() => tokenStorage.getToken());
  const [user, setUser] = useState(() => tokenStorage.getStoredUser());
  const [isBootstrapping, setIsBootstrapping] = useState(() => Boolean(tokenStorage.getToken()));
  const [authNotice, setAuthNotice] = useState(null);

  const clearSession = useCallback(() => {
    tokenStorage.clearSession();
    setToken(null);
    setUser(null);
  }, []);

  const logout = useCallback(
    (reasonNotice = null) => {
      clearSession();
      setAuthNotice(reasonNotice);
      navigate('/login', { replace: true });
    },
    [clearSession, navigate],
  );

  useEffect(() => {
    registerAuthHandlers({
      onUnauthorized: () => {
        setToken(null);
        setUser(null);
        setAuthNotice('Phiên đăng nhập đã hết hạn hoặc không hợp lệ. Vui lòng đăng nhập lại.');
        navigate('/login', {
          replace: true,
          state: { from: location },
        });
      },
      onGlobalError: (apiError) => {
        message.error(humanizeApiMessage(apiError.message) || apiError.message);
      },
    });

    return () => {
      registerAuthHandlers({ onUnauthorized: null, onGlobalError: null });
    };
  }, [location, message, navigate]);

  useEffect(() => {
    let active = true;
    const existingToken = tokenStorage.getToken();

    if (!existingToken) {
      return undefined;
    }

    authApi
      .getCurrentUser()
      .then((res) => {
        if (!active) return;
        const verifiedUser = res.data;
        if (!WEB_ALLOWED_ROLES.includes(verifiedUser?.role)) {
          clearSession();
          setAuthNotice(
            'Tài khoản Kỹ thuật viên chỉ sử dụng trên ứng dụng Android chuyên dụng.',
          );
          return;
        }
        tokenStorage.setStoredUser(verifiedUser);
        setUser(verifiedUser);
        setToken(existingToken);
      })
      .catch((err) => {
        if (!active) return;
        if (err.status === 403) {
          clearSession();
          setAuthNotice(humanizeApiMessage(err.message) || err.message);
        }
      })
      .finally(() => {
        if (active) {
          setIsBootstrapping(false);
        }
      });

    return () => {
      active = false;
    };
  }, [clearSession]);

  const login = useCallback(
    async (credentials) => {
      setAuthNotice(null);
      const res = await authApi.login(credentials);
      const { access_token: accessToken, user: loggedInUser } = res.data;

      if (!WEB_ALLOWED_ROLES.includes(loggedInUser?.role)) {
        clearSession();
        throw new Error(
          'Tài khoản Kỹ thuật viên chỉ đăng nhập trên ứng dụng Android chuyên dụng.',
        );
      }

      tokenStorage.setToken(accessToken);
      tokenStorage.setStoredUser(loggedInUser);
      setToken(accessToken);
      setUser(loggedInUser);
      return loggedInUser;
    },
    [clearSession],
  );

  const clearAuthNotice = useCallback(() => setAuthNotice(null), []);

  const value = useMemo(
    () => ({
      token,
      user,
      isAuthenticated: Boolean(token && user && WEB_ALLOWED_ROLES.includes(user.role)),
      isBootstrapping,
      authNotice,
      login,
      logout,
      clearAuthNotice,
    }),
    [authNotice, clearAuthNotice, isBootstrapping, login, logout, token, user],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
