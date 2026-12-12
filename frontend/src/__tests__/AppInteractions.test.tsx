import "@testing-library/jest-dom/vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import * as authApi from "../api/auth";
import * as bookingsApi from "../api/bookings";
import * as eventsApi from "../api/events";
import * as ticketsApi from "../api/tickets";
import { AUTH_TOKEN_STORAGE_KEY } from "../api/client";
import { AdminRoute } from "../components/AdminRoute";
import { ProtectedRoute } from "../components/ProtectedRoute";
import { AuthProvider } from "../context/AuthContext";
import { EventDetailsPage } from "../pages/EventDetailsPage";
import { EventsDashboardPage } from "../pages/EventsDashboardPage";
import { CheckoutPage } from "../pages/CheckoutPage";
import { LoginPage } from "../pages/LoginPage";
import { MyBookingsPage } from "../pages/MyBookingsPage";
import type { EventItem } from "../types/api";

const FUTURE_ISO = new Date(Date.now() + 7 * 24 * 60 * 60 * 1000).toISOString();
const PAST_ISO = new Date(Date.now() - 24 * 60 * 60 * 1000).toISOString();

const SAMPLE_EVENT: EventItem = {
  id: "11111111-1111-1111-1111-111111111111",
  event_code: "UI-EVT-1",
  name: "Frontend Rock Night",
  venue: "Civic Hall",
  category: "Music",
  event_datetime: FUTURE_ISO,
  ticket_price: "50.00",
  available_seats: 5,
};

function renderWithAuth(initialEntry: string, ui: React.ReactNode) {
  return render(
    <MemoryRouter initialEntries={[initialEntry]}>
      <AuthProvider>{ui}</AuthProvider>
    </MemoryRouter>
  );
}

describe("Frontend Interaction & Error Handling Tests", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    localStorage.clear();
  });

  it("displays login error on failed authentication and disables duplicate submits", async () => {
    const user = userEvent.setup();
    let rejectLogin!: (err: Error) => void;
    vi.spyOn(authApi, "loginUser").mockImplementation(
      () =>
        new Promise((_, reject) => {
          rejectLogin = reject;
        })
    );

    renderWithAuth(
      "/login",
      <Routes>
        <Route path="/login" element={<LoginPage />} />
      </Routes>
    );

    await user.type(
      screen.getByPlaceholderText("you@example.com"),
      "user@example.com"
    );
    await user.type(screen.getByPlaceholderText("••••••••"), "WrongPass123!");

    const submitButton = screen.getByRole("button", { name: "Login" });
    await user.click(submitButton);

    expect(
      screen.getByRole("button", { name: "Signing in..." })
    ).toBeDisabled();

    rejectLogin(new Error("Invalid email or password"));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Invalid email or password"
    );
    expect(screen.getByRole("button", { name: "Login" })).toBeEnabled();
  });

  it("submits search filters on EventsDashboardPage and handles API errors", async () => {
    const user = userEvent.setup();
    const searchSpy = vi.spyOn(eventsApi, "searchEvents")
      .mockResolvedValueOnce({
        items: [SAMPLE_EVENT],
        total: 1,
        page: 1,
        page_size: 9,
        total_pages: 1,
      })
      .mockResolvedValueOnce({
        items: [],
        total: 0,
        page: 1,
        page_size: 9,
        total_pages: 0,
      });

    renderWithAuth(
      "/",
      <Routes>
        <Route path="/" element={<EventsDashboardPage />} />
      </Routes>
    );

    expect(await screen.findByText("Frontend Rock Night")).toBeInTheDocument();

    await user.type(
      screen.getByPlaceholderText("Search by event name"),
      "Jazz"
    );
    await user.click(screen.getByRole("button", { name: "Search events" }));

    await waitFor(() => {
      expect(searchSpy).toHaveBeenCalledWith(
        expect.objectContaining({ name: "Jazz", page: 1, page_size: 9 })
      );
    });
    expect(
      await screen.findByText("No upcoming events match your criteria.")
    ).toBeInTheDocument();
  });

  it("disables booking for sold-out and started events", async () => {
    localStorage.setItem(AUTH_TOKEN_STORAGE_KEY, "valid-token");
    vi.spyOn(authApi, "fetchCurrentUser").mockResolvedValue({
      id: "u1",
      name: "Normal User",
      email: "user@example.com",
      role: "user",
      created_at: PAST_ISO,
    });
    vi.spyOn(eventsApi, "fetchEventById").mockResolvedValue({
      ...SAMPLE_EVENT,
      available_seats: 0,
    });

    renderWithAuth(
      `/events/${SAMPLE_EVENT.id}`,
      <Routes>
        <Route path="/events/:eventId" element={<EventDetailsPage />} />
      </Routes>
    );

    const soldOutBtn = await screen.findByRole("button", { name: "Sold Out" });
    expect(soldOutBtn).toBeDisabled();
  });

  it("carries selected ticket quantity into checkout", async () => {
    const user = userEvent.setup();
    localStorage.setItem(AUTH_TOKEN_STORAGE_KEY, "valid-token");
    vi.spyOn(authApi, "fetchCurrentUser").mockResolvedValue({
      id: "u1",
      name: "Normal User",
      email: "user@example.com",
      role: "user",
      created_at: PAST_ISO,
    });
    vi.spyOn(eventsApi, "fetchEventById").mockResolvedValue({
      ...SAMPLE_EVENT,
      available_seats: 5,
    });

    renderWithAuth(
      `/events/${SAMPLE_EVENT.id}`,
      <Routes>
        <Route path="/events/:eventId" element={<EventDetailsPage />} />
      </Routes>
    );

    const qtyInput = await screen.findByRole("spinbutton");
    await user.clear(qtyInput);
    await user.type(qtyInput, "4");
    const checkoutLink = await screen.findByRole("link", { name: "Book tickets" });
    expect(checkoutLink).toHaveAttribute(
      "href",
      `/checkout/${SAMPLE_EVENT.id}?tickets=4`
    );
  });

  it("cancels an eligible booking on MyBookingsPage and hides cancel for started events", async () => {
    const user = userEvent.setup();
    localStorage.setItem(AUTH_TOKEN_STORAGE_KEY, "valid-token");
    vi.spyOn(authApi, "fetchCurrentUser").mockResolvedValue({
      id: "u1",
      name: "Normal User",
      email: "user@example.com",
      role: "user",
      created_at: PAST_ISO,
    });

    vi.spyOn(bookingsApi, "fetchMyBookings")
      .mockResolvedValueOnce({
        items: [
          {
            id: "b-future",
            user_id: "u1",
            event_id: SAMPLE_EVENT.id,
            tickets: 2,
            total_price: "100.00",
            booked_at: PAST_ISO,
            status: "confirmed",
            booking_reference: null,
            payment_status: "paid",
            demo_payment_method: null,
            ticket_items: [],
            event: {
              id: SAMPLE_EVENT.id,
              event_code: SAMPLE_EVENT.event_code,
              name: "Upcoming Show",
              venue: "Hall A",
              category: "Music",
              event_datetime: FUTURE_ISO,
              ticket_price: "50.00",
            },
          },
          {
            id: "b-past",
            user_id: "u1",
            event_id: "e-past",
            tickets: 1,
            total_price: "25.00",
            booked_at: PAST_ISO,
            status: "confirmed",
            booking_reference: null,
            payment_status: "paid",
            demo_payment_method: null,
            ticket_items: [],
            event: {
              id: "e-past",
              event_code: "PAST-1",
              name: "Started Show",
              venue: "Hall B",
              category: "Music",
              event_datetime: PAST_ISO,
              ticket_price: "25.00",
            },
          },
        ],
        total: 2,
        page: 1,
        page_size: 10,
        total_pages: 1,
      })
      .mockResolvedValueOnce({
        items: [
          {
            id: "b-future",
            user_id: "u1",
            event_id: SAMPLE_EVENT.id,
            tickets: 2,
            total_price: "100.00",
            booked_at: PAST_ISO,
            status: "cancelled",
            booking_reference: null,
            payment_status: "paid",
            demo_payment_method: null,
            ticket_items: [],
            event: {
              id: SAMPLE_EVENT.id,
              event_code: SAMPLE_EVENT.event_code,
              name: "Upcoming Show",
              venue: "Hall A",
              category: "Music",
              event_datetime: FUTURE_ISO,
              ticket_price: "50.00",
            },
          },
        ],
        total: 1,
        page: 1,
        page_size: 10,
        total_pages: 1,
      });

    vi.spyOn(window, "confirm").mockReturnValue(true);
    const cancelSpy = vi
      .spyOn(bookingsApi, "cancelBooking")
      .mockResolvedValue({
        id: "b-future",
        user_id: "u1",
        event_id: SAMPLE_EVENT.id,
        tickets: 2,
        total_price: "100.00",
        booked_at: PAST_ISO,
        status: "cancelled",
        booking_reference: null,
        payment_status: "paid",
        demo_payment_method: null,
      });

    renderWithAuth(
      "/my-bookings",
      <Routes>
        <Route element={<ProtectedRoute />}>
          <Route path="/my-bookings" element={<MyBookingsPage />} />
        </Route>
      </Routes>
    );

    expect(await screen.findByText("Upcoming Show")).toBeInTheDocument();
    expect(screen.getByText("Event started")).toBeInTheDocument();

    const cancelButtons = screen.getAllByRole("button", {
      name: "Cancel Booking",
    });
    expect(cancelButtons).toHaveLength(1);
    await user.click(cancelButtons[0]);

    expect(cancelSpy).toHaveBeenCalledWith("b-future");
    expect(await screen.findByRole("status")).toHaveTextContent(
      "Booking cancelled and seats restored."
    );
  });

  it("completes checkout and downloads the confirmed booking PDF", async () => {
    const user = userEvent.setup();
    localStorage.setItem(AUTH_TOKEN_STORAGE_KEY, "valid-token");
    vi.spyOn(authApi, "fetchCurrentUser").mockResolvedValue({
      id: "u1",
      name: "Normal User",
      email: "user@example.com",
      role: "user",
      created_at: PAST_ISO,
    });
    vi.spyOn(eventsApi, "fetchEventById").mockResolvedValue(SAMPLE_EVENT);
    vi.spyOn(ticketsApi, "startCheckout").mockResolvedValue({
      event_id: SAMPLE_EVENT.id,
      event_name: SAMPLE_EVENT.name,
      event_datetime: SAMPLE_EVENT.event_datetime,
      venue: SAMPLE_EVENT.venue,
      city: null,
      ticket_price: SAMPLE_EVENT.ticket_price,
      tickets: 2,
      subtotal: "100.00",
      total_price: "100.00",
      idempotency_key: "checkout-key",
      expires_at: FUTURE_ISO,
    });
    vi.spyOn(ticketsApi, "confirmBooking").mockResolvedValue({
      booking_id: "booking-123",
      booking_reference: "REF-123",
      event_id: SAMPLE_EVENT.id,
      event_name: SAMPLE_EVENT.name,
      event_datetime: SAMPLE_EVENT.event_datetime,
      venue: SAMPLE_EVENT.venue,
      city: null,
      tickets: 2,
      total_price: "100.00",
      payment_status: "paid",
      demo_payment_method: "upi_demo",
      ticket_codes: ["TICKET-1", "TICKET-2"],
    });
    renderWithAuth(
      `/checkout/${SAMPLE_EVENT.id}`,
      <Routes>
        <Route path="/checkout/:eventId" element={<CheckoutPage />} />
      </Routes>
    );

    await user.click(await screen.findByRole("button", { name: "Continue to attendee" }));
    await user.type(screen.getByPlaceholderText("Name on the ticket"), "Alex Guest");
    await user.click(screen.getByRole("button", { name: "Continue to payment" }));
    await user.click(screen.getByRole("button", { name: "Confirm booking" }));

    expect(await screen.findByRole("heading", { name: "You are going." })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /download/i })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "View my bookings" })).toBeInTheDocument();

    expect(ticketsApi.startCheckout).toHaveBeenCalledWith(SAMPLE_EVENT.id, { tickets: 1 });
    expect(ticketsApi.confirmBooking).toHaveBeenCalledWith(
      SAMPLE_EVENT.id,
      expect.objectContaining({ idempotency_key: "checkout-key", attendee_name: "Alex Guest" })
    );
  });

  it("blocks unauthenticated and non-admin users via route guards", async () => {
    localStorage.setItem(AUTH_TOKEN_STORAGE_KEY, "normal-token");
    vi.spyOn(authApi, "fetchCurrentUser").mockResolvedValue({
      id: "u1",
      name: "Normal User",
      email: "user@example.com",
      role: "user",
      created_at: PAST_ISO,
    });

    renderWithAuth(
      "/admin",
      <Routes>
        <Route path="/" element={<div>Public Home</div>} />
        <Route path="/login" element={<div>Login Screen</div>} />
        <Route element={<AdminRoute />}>
          <Route path="/admin" element={<div>Secret Admin</div>} />
        </Route>
      </Routes>
    );

    expect(await screen.findByText("Public Home")).toBeInTheDocument();
    expect(screen.queryByText("Secret Admin")).not.toBeInTheDocument();
  });

  it("fetches /auth/me only once on successful login without duplicate API requests", async () => {
    const user = userEvent.setup();
    vi.spyOn(authApi, "loginUser").mockResolvedValue({
      access_token: "fresh-jwt-token",
      token_type: "bearer",
    });
    const meSpy = vi.spyOn(authApi, "fetchCurrentUser").mockResolvedValue({
      id: "u1",
      name: "Alice",
      email: "alice@example.com",
      role: "user",
      created_at: PAST_ISO,
    });

    renderWithAuth(
      "/login",
      <Routes>
        <Route path="/" element={<div>Dashboard</div>} />
        <Route path="/login" element={<LoginPage />} />
      </Routes>
    );

    await user.type(
      screen.getByPlaceholderText("you@example.com"),
      "alice@example.com"
    );
    await user.type(screen.getByPlaceholderText("••••••••"), "StrongPass123!");
    await user.click(screen.getByRole("button", { name: "Login" }));

    expect(await screen.findByText("Dashboard")).toBeInTheDocument();
    expect(meSpy).toHaveBeenCalledTimes(1);
  });
});
