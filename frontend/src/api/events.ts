import type {
  AddSeatsPayload,
  EventItem,
  EventPayload,
  EventSearchParams,
  PaginatedEventsResponse,
} from "../types/api";
import { apiClient } from "./client";

export async function fetchUpcomingEvents(
  page = 1,
  pageSize = 9
): Promise<PaginatedEventsResponse> {
  const response = await apiClient.get<PaginatedEventsResponse>("/events", {
    params: { page, page_size: pageSize },
  });
  return response.data;
}

export async function searchEvents(
  params: EventSearchParams
): Promise<PaginatedEventsResponse> {
  const cleanedParams = Object.fromEntries(
    Object.entries(params).filter(
      ([, value]) => value !== undefined && value !== ""
    )
  );
  const response = await apiClient.get<PaginatedEventsResponse>(
    "/events/search",
    { params: cleanedParams }
  );
  return response.data;
}

export async function fetchEventById(eventId: string): Promise<EventItem> {
  const response = await apiClient.get<EventItem>(`/events/${eventId}`);
  return response.data;
}

export async function createEvent(payload: EventPayload): Promise<EventItem> {
  const response = await apiClient.post<EventItem>("/events", payload);
  return response.data;
}

export async function updateEvent(
  eventId: string,
  payload: EventPayload
): Promise<EventItem> {
  const response = await apiClient.put<EventItem>(
    `/events/${eventId}`,
    payload
  );
  return response.data;
}

export async function deleteEvent(eventId: string): Promise<void> {
  await apiClient.delete(`/events/${eventId}`);
}

export async function addEventSeats(
  eventId: string,
  payload: AddSeatsPayload
): Promise<EventItem> {
  const response = await apiClient.post<EventItem>(
    `/events/${eventId}/add-seats`,
    payload
  );
  return response.data;
}
