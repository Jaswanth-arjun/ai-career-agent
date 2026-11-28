import axios, { AxiosError } from "axios";

const TOKEN_KEY = "aca_token";

export const tokenStore = {
  get: () => localStorage.getItem(TOKEN_KEY),
  set: (token: string) => localStorage.setItem(TOKEN_KEY, token),
  clear: () => localStorage.removeItem(TOKEN_KEY),
};

export const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || "/api",
  headers: { "Content-Type": "application/json" },
  timeout: 120000,
});

api.interceptors.request.use((config) => {
  const token = tokenStore.get();
  if (token) {
    if (!config.headers) {
      config.headers = {} as any;
    }
    (config.headers as any).Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (response) => response,
  (error: AxiosError) => {
    if (error.response?.status === 401) {
      const url = error.config?.url || "";
      if (!url.includes("/auth/me") && !url.includes("/auth/login") && !url.includes("/auth/register")) {
        tokenStore.clear();
        window.dispatchEvent(new Event("auth:logout"));
      }
    }
    return Promise.reject(error);
  },
);

export function errorMessage(error: unknown): string {
  const err = error as AxiosError<any>;
  const data = err?.response?.data;
  if (data?.detail && typeof data.detail === "string") return data.detail;
  if (Array.isArray(data?.errors) && data.errors.length) {
    return data.errors.map((e: any) => `${e.field}: ${e.message}`).join(", ");
  }
  if (Array.isArray(data?.detail)) {
    return data.detail.map((e: any) => e.msg || String(e)).join(", ");
  }
  if (err?.message) return err.message;
  return "Something went wrong. Please try again.";
}

export async function get<T = any>(url: string, params?: Record<string, any>): Promise<T> {
  const { data } = await api.get<T>(url, { params });
  return data;
}

export async function post<T = any>(url: string, body?: any): Promise<T> {
  const { data } = await api.post<T>(url, body);
  return data;
}

export async function put<T = any>(url: string, body?: any): Promise<T> {
  const { data } = await api.put<T>(url, body);
  return data;
}

export async function del<T = any>(url: string): Promise<T> {
  const { data } = await api.delete<T>(url);
  return data;
}
