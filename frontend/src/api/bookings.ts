import type {
  BookTicketsPayload,
  Booking,
  PaginatedBookingsResponse,
} from "../types/api";
import { apiClient } from "./client";

export async function bookEventTickets(
  eventId: string,
  payload: BookTicketsPayload
): Promise<Booking> {
  const response = await apiClient.post<Booking>(
    `/events/${eventId}/book`,
    payload
  );
  return response.data;
}

export async function fetchMyBookings(
  page = 1,
  pageSize = 20
): Promise<PaginatedBookingsResponse> {
  const response = await apiClient.get<PaginatedBookingsResponse>(
    "/bookings/my",
    { params: { page, page_size: pageSize } }
  );
  return response.data;
}

export async function cancelBooking(bookingId: string): Promise<Booking> {
  const response = await apiClient.post<Booking>(
    `/bookings/${bookingId}/cancel`
  );
  return response.data;
}
