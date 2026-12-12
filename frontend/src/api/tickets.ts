import type {
  ConfirmBookingPayload,
  ConfirmBookingResponse,
  CheckoutStartPayload,
  CheckoutStartResponse,
  TicketVerifyResponse,
} from "../types/api";
import { apiClient } from "./client";

export async function startCheckout(
  eventId: string,
  payload: CheckoutStartPayload
): Promise<CheckoutStartResponse> {
  const response = await apiClient.post<CheckoutStartResponse>(
    `/events/${eventId}/checkout`,
    payload
  );
  return response.data;
}

export async function confirmBooking(
  eventId: string,
  payload: ConfirmBookingPayload
): Promise<ConfirmBookingResponse> {
  const response = await apiClient.post<ConfirmBookingResponse>(
    `/events/${eventId}/checkout/confirm`,
    payload
  );
  return response.data;
}

export async function verifyTicket(
  token: string
): Promise<TicketVerifyResponse> {
  const response = await apiClient.get<TicketVerifyResponse>(
    `/tickets/verify/${token}`
  );
  return response.data;
}