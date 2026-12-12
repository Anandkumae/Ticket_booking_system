import {
  createContext,
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";

import { fetchCurrentUser, loginUser, registerUser } from "../api/auth";
import {
  AUTH_TOKEN_STORAGE_KEY,
  registerUnauthorizedHandler,
} from "../api/client";
import type { LoginPayload, RegisterPayload, User } from "../types/api";

export interface AuthContextValue {
  user: User | null;
  token: string | null;
  isAuthenticated: boolean;
  isAdmin: boolean;
  loading: boolean;
  sessionMessage: string | null;
  clearSessionMessage: () => void;
  login: (payload: LoginPayload) => Promise<User>;
  register: (payload: RegisterPayload) => Promise<User>;
  logout: () => void;
}

export const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState<string | null>(() =>
    localStorage.getItem(AUTH_TOKEN_STORAGE_KEY)
  );
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState<boolean>(() => Boolean(token));
  const [sessionMessage, setSessionMessage] = useState<string | null>(null);
  const hydratedTokenRef = useRef<string | null>(null);

  const handleSessionExpired = useCallback(() => {
    localStorage.removeItem(AUTH_TOKEN_STORAGE_KEY);
    hydratedTokenRef.current = null;
    setToken(null);
    setUser(null);
    setSessionMessage("Your session has expired. Please sign in again.");
  }, []);

  useEffect(() => {
    return registerUnauthorizedHandler(handleSessionExpired);
  }, [handleSessionExpired]);

  useEffect(() => {
    if (!token) {
      hydratedTokenRef.current = null;
      setUser(null);
      setLoading(false);
      return;
    }

    if (hydratedTokenRef.current === token) {
      setLoading(false);
      return;
    }

    let active = true;
    setLoading(true);
    fetchCurrentUser()
      .then((profile) => {
        if (active) {
          hydratedTokenRef.current = token;
          setUser(profile);
        }
      })
      .catch(() => {
        if (active) {
          localStorage.removeItem(AUTH_TOKEN_STORAGE_KEY);
          hydratedTokenRef.current = null;
          setToken(null);
          setUser(null);
          setSessionMessage("Your session has expired. Please sign in again.");
        }
      })
      .finally(() => {
        if (active) {
          setLoading(false);
        }
      });

    return () => {
      active = false;
    };
  }, [token]);

  const clearSessionMessage = useCallback(() => {
    setSessionMessage(null);
  }, []);

  const login = useCallback(async (payload: LoginPayload): Promise<User> => {
    const tokenResp = await loginUser(payload);
    localStorage.setItem(AUTH_TOKEN_STORAGE_KEY, tokenResp.access_token);
    const profile = await fetchCurrentUser();
    hydratedTokenRef.current = tokenResp.access_token;
    setSessionMessage(null);
    setUser(profile);
    setToken(tokenResp.access_token);
    return profile;
  }, []);

  const register = useCallback(
    async (payload: RegisterPayload): Promise<User> => {
      return registerUser(payload);
    },
    []
  );

  const logout = useCallback(() => {
    localStorage.removeItem(AUTH_TOKEN_STORAGE_KEY);
    hydratedTokenRef.current = null;
    setToken(null);
    setUser(null);
    setSessionMessage(null);
  }, []);

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      token,
      isAuthenticated: Boolean(user && token),
      isAdmin: user?.role === "admin",
      loading,
      sessionMessage,
      clearSessionMessage,
      login,
      register,
      logout,
    }),
    [
      user,
      token,
      loading,
      sessionMessage,
      clearSessionMessage,
      login,
      register,
      logout,
    ]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
