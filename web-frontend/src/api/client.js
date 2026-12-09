import axios from 'axios';

import { humanizeApiMessage } from '../constants/deviceMeta';

export const TOKEN_STORAGE_KEY = 'rdl_access_token';
export const USER_STORAGE_KEY = 'rdl_auth_user';

const rawEnvBaseUrl = import.meta.env.VITE_API_BASE_URL;
export const API_BASE_URL =
  rawEnvBaseUrl === undefined
    ? 'http://127.0.0.1:8000'
    : rawEnvBaseUrl.trim() === '/'
      ? ''
      : rawEnvBaseUrl.trim().replace(/\/+$/, '');

/**
 * Chuyển đường dẫn media tương đối (/uploads/...) thành URL hiển thị hợp lệ.
 */
export function resolveMediaUrl(url) {
  if (!url || typeof url !== 'string') {
    return '';
  }
  const trimmed = url.trim();
  if (!trimmed) {
    return '';
  }
  if (/^(https?:|blob:|data:)/i.test(trimmed)) {
    return trimmed;
  }
  const normalizedPath = trimmed.startsWith('/') ? trimmed : `/${trimmed}`;
  return API_BASE_URL ? `${API_BASE_URL}${normalizedPath}` : normalizedPath;
}

/**
 * Lỗi chuẩn hóa từ JSON Envelope 4 trường của Backend ({success, code, message, errors}).
 */
export class ApiError extends Error {
  constructor(status, message, errors = [], isNetworkError = false) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.errors = errors;
    this.isNetworkError = isNetworkError;
  }
}

export const tokenStorage = {
  getToken() {
    try {
      return window.localStorage.getItem(TOKEN_STORAGE_KEY);
    } catch {
      return null;
    }
  },
  setToken(token) {
    window.localStorage.setItem(TOKEN_STORAGE_KEY, token);
  },
  getStoredUser() {
    try {
      const raw = window.localStorage.getItem(USER_STORAGE_KEY);
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  },
  setStoredUser(user) {
    window.localStorage.setItem(USER_STORAGE_KEY, JSON.stringify(user));
  },
  clearSession() {
    window.localStorage.removeItem(TOKEN_STORAGE_KEY);
    window.localStorage.removeItem(USER_STORAGE_KEY);
  },
};

let unauthorizedCallback = null;
let globalErrorNotifier = null;

export function registerAuthHandlers({ onUnauthorized, onGlobalError }) {
  unauthorizedCallback = onUnauthorized || null;
  globalErrorNotifier = onGlobalError || null;
}

const HTTP_FALLBACK_MESSAGES = {
  400: 'Yêu cầu gửi lên không hợp lệ.',
  401: 'Phiên đăng nhập đã hết hạn hoặc không hợp lệ.',
  403: 'Bạn không có quyền thực hiện thao tác này.',
  404: 'Không tìm thấy dữ liệu yêu cầu.',
  409: 'Xung đột trạng thái hoặc dữ liệu đang được xử lý.',
  422: 'Dữ liệu đầu vào chưa đúng định dạng quy định.',
  503: 'Dịch vụ tạm thời gián đoạn, vui lòng thử lại sau.',
};

function sanitizeApiErrorDetails(errors) {
  if (!Array.isArray(errors)) {
    return [];
  }
  return errors.map((item) => {
    if (!item || typeof item !== 'object') {
      return item;
    }
    if (typeof item.message === 'string') {
      return {
        ...item,
        message: humanizeApiMessage(item.message) || item.message,
      };
    }
    return item;
  });
}

function normalizeAxiosError(error) {
  if (!error.response) {
    return new ApiError(
      0,
      'Không kết nối được tới máy chủ. Vui lòng kiểm tra mạng và thử lại.',
      [],
      true,
    );
  }

  const status = error.response.status;
  const payload = error.response.data;
  const isEnvelope =
    payload && typeof payload === 'object' && ('message' in payload || 'errors' in payload);

  const rawMessage =
    (isEnvelope && payload.message) ||
    HTTP_FALLBACK_MESSAGES[status] ||
    'Đã xảy ra lỗi không xác định từ máy chủ.';
  const message =
    humanizeApiMessage(rawMessage) ||
    HTTP_FALLBACK_MESSAGES[status] ||
    'Đã xảy ra lỗi không xác định từ máy chủ.';
  const errors = isEnvelope ? sanitizeApiErrorDetails(payload.errors) : [];

  return new ApiError(status, message, errors, false);
}

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 15000,
  headers: {
    'Content-Type': 'application/json',
  },
});

apiClient.interceptors.request.use(
  (config) => {
    if (!config.skipAuth) {
      const token = tokenStorage.getToken();
      if (token && !config.headers.Authorization) {
        config.headers.Authorization = `Bearer ${token}`;
      }
    }
    if (typeof FormData !== 'undefined' && config.data instanceof FormData && config.headers) {
      delete config.headers['Content-Type'];
    }
    return config;
  },
  (error) => Promise.reject(error),
);

apiClient.interceptors.response.use(
  (response) => {
    const payload = response.data;
    if (
      payload &&
      typeof payload === 'object' &&
      'success' in payload &&
      'code' in payload &&
      'data' in payload
    ) {
      if (payload.success === false) {
        const cleanMessage =
          humanizeApiMessage(payload.message) || 'Yêu cầu xử lý thất bại.';
        return Promise.reject(
          new ApiError(
            payload.code || response.status,
            cleanMessage,
            sanitizeApiErrorDetails(payload.errors),
          ),
        );
      }
      return {
        data: payload.data,
        message: payload.message,
        code: payload.code,
        raw: payload,
      };
    }
    return {
      data: payload,
      message: 'Thành công',
      code: response.status,
      raw: payload,
    };
  },
  (error) => {
    const apiError = normalizeAxiosError(error);
    const requestConfig = error.config || {};

    if (apiError.status === 401 && !requestConfig.skipAuthRedirect) {
      const hadToken = Boolean(tokenStorage.getToken());
      tokenStorage.clearSession();
      if (hadToken && typeof unauthorizedCallback === 'function') {
        unauthorizedCallback(apiError);
      }
    } else if (
      (apiError.status === 403 || apiError.status === 409) &&
      !requestConfig.skipGlobalErrorHandler &&
      typeof globalErrorNotifier === 'function'
    ) {
      globalErrorNotifier(apiError);
    }

    return Promise.reject(apiError);
  },
);
