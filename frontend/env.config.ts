/**
 * Create service config by current env
 *
 * The backend address is set by VITE_SERVICE_BASE_URL in .env.development and .env.production. Use .env.local or
 * .env.production.local to override it without changing the repository.
 *
 * @param env The current env
 */
export function createServiceConfig(env: Env.ImportMeta): App.Service.ServiceConfig {
  if (!env.VITE_SERVICE_BASE_URL) {
    throw new Error('VITE_SERVICE_BASE_URL is not set');
  }

  return { baseURL: env.VITE_SERVICE_BASE_URL.replace(/\/+$/, '') };
}

/** Get proxy pattern of service url */
export function createProxyPattern() {
  return '/proxy-api';
}
