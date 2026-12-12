export type UserRole = "admin" | "user";

export interface User {
  id: string;
  name: string;
  email: string;
  role: UserRole;
  created_at: string;
}

export interface RegisterPayload {
  name: string;
  email: string;
  password: string;
}

export interface LoginPayload {
  email: string;
  password: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: "bearer";
}

export interface EventItem {
  id: string;
  event_code: string;
  name: string;
  description?: string;
  venue: string;
  city?: string;
  category: string;
  event_datetime: string;
  ticket_price: string;
  total_capacity?: number;
  available_seats: number;
}

export interface EventPayload {
  event_code: string;
  name: string;
  description?: string;
  venue: string;
  city?: string;
  category: string;
  event_datetime: string;
  ticket_price: string | number;
  total_capacity?: number;
  available_seats: number;
}

export interface PaginatedEventsResponse {
  items: EventItem[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface EventSearchParams {
  name?: string;
  venue?: string;
  category?: string;
  start_date?: string;
  end_date?: string;
  min_price?: string;
  max_price?: string;
  include_past?: boolean;
  page?: number;
  page_size?: number;
}

export type BookingStatus = "confirmed" | "cancelled";

export interface Booking {
  id: string;
  user_id: string;
  event_id: string;
  tickets: number;
  total_price: string;
  booked_at: string;
  status: BookingStatus;
  booking_reference: string | null;
  payment_status: string;
  demo_payment_method: string | null;
}

export interface BookingEventSummary {
  id: string;
  event_code: string;
  name: string;
  venue: string;
  category: string;
  event_datetime: string;
  ticket_price: string;
}

export interface TicketItem {
  id: string;
  ticket_code: string;
  booking_id: string;
  attendee_name: string | null;
  status: string;
  created_at: string;
}

export interface BookingDetail extends Booking {
  event: BookingEventSummary;
  ticket_items: TicketItem[];
}

export interface PaginatedBookingsResponse {
  items: BookingDetail[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface BookTicketsPayload {
  tickets: number;
}

export interface AddSeatsPayload {
  seats: number;
}

// Checkout types
export interface CheckoutStartPayload {
  tickets: number;
}

export interface CheckoutStartResponse {
  event_id: string;
  event_name: string;
  event_datetime: string;
  venue: string;
  city: string | null;
  ticket_price: string;
  tickets: number;
  subtotal: string;
  total_price: string;
  idempotency_key: string;
  expires_at: string;
}

export interface ConfirmBookingPayload {
  idempotency_key: string;
  demo_payment_method: string;
  tickets: number;
  attendee_name?: string;
  attendee_email?: string;
  attendee_phone?: string;
}

export interface ConfirmBookingResponse {
  booking_id: string;
  booking_reference: string;
  event_id: string;
  event_name: string;
  event_datetime: string;
  venue: string;
  city: string | null;
  tickets: number;
  total_price: string;
  payment_status: string;
  demo_payment_method: string | null;
  ticket_codes: string[];
}

export type DemoPaymentMethod = "upi_demo" | "card_demo" | "netbanking_demo";

export interface TicketVerifyResponse {
  ticket_code: string;
  status: string;
  event_name: string;
  event_datetime: string;
  venue: string;
  attendee_name: string | null;
}
