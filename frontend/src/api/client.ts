import axios from "axios";

export const AUTH_TOKEN_STORAGE_KEY = "tbs_access_token";

const apiBaseUrl =
  import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000/api";

export const apiClient = axios.create({
  baseURL: apiBaseUrl,
  timeout: 10000,
  headers: {
    "Content-Type": "application/json",
  },
});

let unauthorizedHandler: (() => void) | null = null;

export function registerUnauthorizedHandler(handler: () => void): () => void {
  unauthorizedHandler = handler;
  return () => {
    if (unauthorizedHandler === handler) {
      unauthorizedHandler = null;
    }
  };
}

apiClient.interceptors.request.use((config) => {
  const token = localStorage.getItem(AUTH_TOKEN_STORAGE_KEY);
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

apiClient.interceptors.response.use(
  (response) => response,
  (error: unknown) => {
    if (axios.isAxiosError(error) && error.response?.status === 401) {
      const requestUrl = error.config?.url ?? "";
      const isAuthCredentialEndpoint =
        requestUrl.includes("/auth/login") ||
        requestUrl.includes("/auth/register");
      if (
        !isAuthCredentialEndpoint &&
        localStorage.getItem(AUTH_TOKEN_STORAGE_KEY)
      ) {
        unauthorizedHandler?.();
      }
    }
    return Promise.reject(error);
  }
);

export function extractApiErrorMessage(
  error: unknown,
  fallback = "An unexpected error occurred"
): string {
  if (axios.isAxiosError(error)) {
    if (
      error.code === "ECONNABORTED" ||
      error.message.toLowerCase().includes("timeout")
    ) {
      return "Request timed out. Please check your connection and try again.";
    }
    if (!error.response) {
      return "Unable to reach the server. Please verify the API is running.";
    }

    const detail = error.response.data?.detail;
    if (typeof detail === "string" && detail.trim().length > 0) {
      return detail;
    }
    if (Array.isArray(detail) && detail.length > 0) {
      return detail
        .map((item) =>
          typeof item?.msg === "string" ? item.msg : JSON.stringify(item)
        )
        .join("; ");
    }

    const status = error.response.status;
    if (status === 401) return "Authentication required. Please sign in.";
    if (status === 403) return "You do not have permission for this action.";
    if (status === 404) return "Requested resource was not found.";
    if (status === 409) return "Action conflicts with current server state.";
    if (status >= 500) return "Server error. Please try again later.";
    if (error.message) return error.message;
  } else if (error instanceof Error && error.message) {
    return error.message;
  }
  return fallback;
}
