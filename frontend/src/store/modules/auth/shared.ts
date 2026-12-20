import type { Role } from '@/service/api/types';
import { localStg } from '@/utils/storage';

const levelRoles = {
  level1: ['administrator'],
  level2: ['administrator', 'teacher'],
  level3: ['administrator', 'teacher', 'student']
} satisfies Record<string, Role[]>;

export type PermissionLevel = keyof typeof levelRoles;

/** 当前用户是否达到指定的权限等级。只用于控制界面，权限由后端检查 */
export function hasPermission(level: PermissionLevel) {
  const allowed: string[] = levelRoles[level];
  return getUserInfo().roles.some((role: string) => allowed.includes(role));
}

/** Get token */
export function getToken() {
  return localStg.get('token') || '';
}

export function getRefreshToken() {
  return localStg.get('refreshToken') || '';
}

/** Get user info */
export function getUserInfo() {
  const emptyInfo: any = {
    first_name: '',
    roles: [],
    email: '',
    username: ''
  };
  const userInfo = localStg.get('userInfo') || emptyInfo;
  return userInfo;
}

/** Clear auth storage */
export function clearAuthStorage() {
  localStg.remove('token');
  localStg.remove('refreshToken');
  localStg.remove('userInfo');
}
