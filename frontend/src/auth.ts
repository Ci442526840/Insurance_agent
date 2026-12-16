import type { AuthSession } from './types';

const STORAGE_KEY = 'insurance-mall-auth-v2';

/**
 * 兼容旧版无 token 的本地会话：旧数据视为失效，强制重新登录。
 * JWT payload 为 base64url，这里仅读 exp 做本地过期判断，签名由后端校验。
 */
function decodeExp(token: string): number | null {
  try {
    const payload = token.split('.')[1];
    if (!payload) return null;
    const normalized = payload.replace(/-/g, '+').replace(/_/g, '/');
    const json = JSON.parse(atob(normalized));
    return typeof json.exp === 'number' ? json.exp : null;
  } catch {
    return null;
  }
}

export function isTokenValid(session: AuthSession | null): boolean {
  if (!session?.token) return false;
  const exp = decodeExp(session.token);
  if (exp === null) return true; // 无法解析则不在此处拦截，交给后端 401
  return exp * 1000 > Date.now();
}

export function readSession(): AuthSession | null {
  try {
    const value = window.localStorage.getItem(STORAGE_KEY);
    if (!value) return null;
    const session = JSON.parse(value) as AuthSession;
    if (!isTokenValid(session)) {
      window.localStorage.removeItem(STORAGE_KEY);
      return null;
    }
    return session;
  } catch {
    window.localStorage.removeItem(STORAGE_KEY);
    return null;
  }
}

export function saveSession(session: AuthSession): void {
  window.localStorage.setItem(STORAGE_KEY, JSON.stringify(session));
}

export function clearSession(): void {
  window.localStorage.removeItem(STORAGE_KEY);
}
