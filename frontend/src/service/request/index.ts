import type { AxiosError, CustomAxiosRequestConfig, FlatResponseData } from '@sa/axios';
import { createFlatRequest } from '@sa/axios';
import { localStg } from '@/utils/storage';
import { createProxyPattern, createServiceConfig } from '~/env.config';
import { fetchRefreshToken } from '@/service/api/auth';
import { getRefreshToken } from '@/store/modules/auth/shared';
import { useAuthStore } from '@/store/modules/auth';
import publicUrls from './whiteList';

export const { baseURL } = createServiceConfig(import.meta.env);

const isHttpProxy = import.meta.env.VITE_HTTP_PROXY === 'Y';

const sendRequest = createFlatRequest(
  { baseURL: isHttpProxy ? createProxyPattern() : baseURL },
  {
    async onRequest(config) {
      const token = localStg.get('token');
      if (token && !publicUrls.includes(config.url ?? '')) {
        config.headers.set('Authorization', `Bearer ${token}`);
      }
      return config;
    },
    transformBackendResponse: response => response.data
  }
);

let refreshing: Promise<boolean> | null = null;

/** 续期 access token。多个请求同时过期时只续期一次 */
function refreshAccessToken() {
  refreshing ??= fetchRefreshToken(getRefreshToken())
    .then(({ data, error }) => {
      if (error) return false;
      useAuthStore().refreshToken(data.access);
      return true;
    })
    .finally(() => {
      refreshing = null;
    });
  return refreshing;
}

/** 从错误响应中找到第一条可读的消息。字段校验错误形如 {"score": ["..."]}，批量接口则是数组 */
function findMessage(data: unknown): string {
  if (typeof data === 'string') return data;
  if (!data || typeof data !== 'object') return '';
  if ('error' in data) return findMessage(data.error);
  if ('detail' in data) return findMessage(data.detail);
  for (const [key, value] of Object.entries(data)) {
    const message = findMessage(value);
    if (message) return Array.isArray(data) ? message : `${key}: ${message}`;
  }
  return '';
}

function showError(error: AxiosError) {
  const { response } = error;
  const isJson = String(response?.headers['content-type']).includes('json');
  window.$message?.error((isJson && findMessage(response?.data)) || error.message);
}

/**
 * 发送请求。失败时已经显示过错误消息，调用方只需检查 error
 *
 * 登录过期时自动续期并重试一次，仍然失败则回到登录页。
 */
export async function request<T = unknown>(config: CustomAxiosRequestConfig): Promise<FlatResponseData<T>> {
  let result: FlatResponseData<T> = await sendRequest<T>(config);

  const isPublic = publicUrls.includes(config.url ?? '');
  if (result.error?.response?.status === 401 && !isPublic) {
    if (await refreshAccessToken()) {
      result = await sendRequest<T>(config);
    }
    if (result.error?.response?.status === 401) {
      await useAuthStore().resetStore();
    }
  }

  if (result.error && config.url !== '/logout/') {
    showError(result.error);
  }
  return result;
}
