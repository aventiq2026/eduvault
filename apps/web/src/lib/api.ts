const API_BASE = import.meta.env.VITE_API_BASE_URL || '/api/v1';

export function getAccessToken(): string | null {
  return localStorage.getItem('eduvault_access_token');
}

export function setAuthTokens(access: string, refresh: string) {
  localStorage.setItem('eduvault_access_token', access);
  localStorage.setItem('eduvault_refresh_token', refresh);
}

export function clearAuthTokens() {
  localStorage.removeItem('eduvault_access_token');
  localStorage.removeItem('eduvault_refresh_token');
}

export async function apiRequest<T = any>(
  path: string,
  options: RequestInit = {},
  isFormData = false
): Promise<T> {
  const token = getAccessToken();
  const headers: Record<string, string> = {};
  if (!isFormData) {
    headers['Content-Type'] = 'application/json';
  }
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: {
      ...headers,
      ...(options.headers as Record<string, string> | undefined),
    },
  });

  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const errData = await res.json();
      if (errData?.detail) {
        message = typeof errData.detail === 'string' ? errData.detail : JSON.stringify(errData.detail);
      }
    } catch {
      // ignore json parse error
    }
    throw new Error(message);
  }

  if (res.status === 204) {
    return undefined as T;
  }
  return res.json() as Promise<T>;
}

export function getCredentialPdfUrl(credentialId: string, shareToken?: string): string {
  const base = `${API_BASE}/credentials/${credentialId}/pdf`;
  return shareToken ? `${base}?share_token=${encodeURIComponent(shareToken)}` : base;
}

export async function openSignedCredentialPdf(credentialId: string): Promise<void> {
  const res = await apiRequest<{ url: string }>(`/credentials/${credentialId}/download-link`, {
    method: 'POST',
  });
  const origin = API_BASE.startsWith('http') ? new URL(API_BASE).origin : '';
  window.open(`${origin}${res.url}`, '_blank', 'noopener,noreferrer');
}
