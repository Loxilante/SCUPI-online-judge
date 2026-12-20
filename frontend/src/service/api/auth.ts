import { request } from '../request';
import type { LoginResult, User } from './types';
import { userUrl } from './url';

export function fetchLogin(username: string, password: string) {
  return request<LoginResult>({ url: '/login/', method: 'post', data: { username, password } });
}

/** 使 refresh token 失效 */
export function fetchLogout(refresh: string) {
  return request({ url: '/logout/', method: 'post', data: { refresh } });
}

export function fetchRefreshToken(refresh: string) {
  return request<{ access: string }>({ url: '/refresh/', method: 'post', data: { refresh } });
}

export function fetchGetUserInfo(username: string) {
  return request<User>({ url: userUrl(username), method: 'get' });
}

/** 修改密码。成功后该用户已有的 token 全部失效，需要重新登录 */
export function changeUserPwd(data: { username: string; old_password: string; new_password: string }) {
  return request({
    url: userUrl(data.username),
    method: 'put',
    data: { old_password: data.old_password, new_password: data.new_password }
  });
}
