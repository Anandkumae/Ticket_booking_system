import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";

import { AdminRoute } from "./components/AdminRoute";
import { Layout } from "./components/Layout";
import { ProtectedRoute } from "./components/ProtectedRoute";
import { AuthProvider } from "./context/AuthContext";
import { ToastProvider } from "./context/ToastContext";
import { AdminDashboardPage } from "./pages/AdminDashboardPage";
import { CheckoutPage } from "./pages/CheckoutPage";
import { CreateEventPage } from "./pages/CreateEventPage";
import { EventDetailsPage } from "./pages/EventDetailsPage";
import { EventsDashboardPage } from "./pages/EventsDashboardPage";
import { LoginPage } from "./pages/LoginPage";
import { MyBookingsPage } from "./pages/MyBookingsPage";
import { RegisterPage } from "./pages/RegisterPage";
import { TicketVerificationPage } from "./pages/TicketVerificationPage";
import { UpdateEventPage } from "./pages/UpdateEventPage";

export function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <ToastProvider>
          <Layout>
            <Routes>
              <Route path="/" element={<EventsDashboardPage />} />
              <Route path="/events/:eventId" element={<EventDetailsPage />} />
              <Route path="/checkout/:eventId" element={<CheckoutPage />} />
              <Route path="/verify-ticket" element={<TicketVerificationPage />} />
              <Route path="/login" element={<LoginPage />} />
              <Route path="/register" element={<RegisterPage />} />

              <Route element={<ProtectedRoute />}>
                <Route path="/my-bookings" element={<MyBookingsPage />} />
              </Route>

              <Route element={<AdminRoute />}>
                <Route path="/admin" element={<AdminDashboardPage />} />
                <Route path="/admin/events/new" element={<CreateEventPage />} />
                <Route
                  path="/admin/events/:eventId/edit"
                  element={<UpdateEventPage />}
                />
              </Route>

              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </Layout>
        </ToastProvider>
      </AuthProvider>
    </BrowserRouter>
  );
}

export default App;
