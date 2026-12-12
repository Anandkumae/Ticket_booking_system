import { useState, type ReactNode } from "react";
import { Link, NavLink, useNavigate } from "react-router-dom";

import { useAuth } from "../hooks/useAuth";
import { useToast } from "../context/ToastContext";
import { ToastList } from "./Toast";

interface LayoutProps {
  children: ReactNode;
}

export function Layout({ children }: LayoutProps) {
  const { user, isAuthenticated, isAdmin, logout } = useAuth();
  const { addToast } = useToast();
  const navigate = useNavigate();
  const [menuOpen, setMenuOpen] = useState(false);

  function handleLogout() {
    logout();
    addToast({ type: "info", message: "Signed out successfully." });
    navigate("/login");
  }

  const navLinkClass = ({ isActive }: { isActive: boolean }) =>
    `rounded-md px-3 py-2 text-sm font-medium transition ${
      isActive
        ? "text-red-600 bg-red-50"
        : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
    }`;

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <header className="sticky top-0 z-20 border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6 lg:px-8">
          <Link to="/" className="flex items-center gap-3">
            <span className="inline-flex h-9 w-9 items-center justify-center rounded-lg bg-red-600 text-sm font-bold text-white">
              ET
            </span>
            <span className="text-xl font-bold tracking-tight text-slate-900">
              EventTicket
            </span>
          </Link>

          <nav className="hidden items-center gap-1 sm:flex">
            <NavLink to="/" end className={navLinkClass}>Events</NavLink>

            {isAuthenticated && (
              <NavLink to="/my-bookings" className={navLinkClass}>
                My Bookings
              </NavLink>
            )}

            {isAdmin && (
              <NavLink to="/admin" className={navLinkClass}>
                Admin
              </NavLink>
            )}
          </nav>

          <div className="ml-auto flex items-center gap-3 sm:ml-0">
            {isAuthenticated && user ? (
              <div className="flex items-center gap-2">
                <span className="hidden text-sm font-medium text-slate-700 sm:inline">{user.name}</span>
                <span className="hidden rounded-sm bg-slate-100 px-2 py-1 text-[10px] font-semibold uppercase text-slate-600 sm:inline">{user.role}</span>
                <button
                  type="button"
                  onClick={handleLogout}
                  className="rounded-md border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 transition hover:border-red-200 hover:bg-red-50 hover:text-red-700"
                >
                  Logout
                </button>
              </div>
            ) : (
              <div className="hidden items-center gap-2 sm:flex">
                <NavLink to="/login" className={navLinkClass}>
                  Login
                </NavLink>
                <Link
                  to="/register"
                  className="rounded-md bg-red-600 px-4 py-2 text-sm font-semibold text-white transition hover:bg-red-700"
                >
                  Register
                </Link>
              </div>
            )}
          </div>
          <button
            type="button"
            className="inline-flex h-10 w-10 items-center justify-center rounded-md border border-slate-200 text-slate-700 sm:hidden"
            aria-label={menuOpen ? "Close navigation" : "Open navigation"}
            aria-expanded={menuOpen}
            onClick={() => setMenuOpen((open) => !open)}
          >
            <span className="text-xl leading-none" aria-hidden="true">{menuOpen ? "×" : "☰"}</span>
          </button>
        </div>
        {menuOpen && (
          <nav className="grid gap-1 border-t border-slate-200 px-4 py-3 sm:hidden">
            <NavLink to="/" end className={navLinkClass} onClick={() => setMenuOpen(false)}>Events</NavLink>
            {isAuthenticated && <NavLink to="/my-bookings" className={navLinkClass} onClick={() => setMenuOpen(false)}>My Bookings</NavLink>}
            {isAdmin && <NavLink to="/admin" className={navLinkClass} onClick={() => setMenuOpen(false)}>Admin</NavLink>}
            {!isAuthenticated && <NavLink to="/login" className={navLinkClass} onClick={() => setMenuOpen(false)}>Sign in</NavLink>}
            {!isAuthenticated && <Link to="/register" className="px-3 py-2 text-sm font-semibold text-red-700" onClick={() => setMenuOpen(false)}>Create account</Link>}
            {isAuthenticated && <button type="button" className="px-3 py-2 text-left text-sm font-medium text-slate-700" onClick={handleLogout}>Sign out</button>}
          </nav>
        )}
      </header>

      <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">{children}</main>
      <ToastList />
    </div>
  );
}