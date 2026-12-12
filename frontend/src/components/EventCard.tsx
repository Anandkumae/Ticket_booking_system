import { Link } from "react-router-dom";

import { EventBadge } from "./EventBadge";
import { EventPoster } from "./EventPoster";
import { PriceTag } from "./PriceTag";
import type { EventItem } from "../types/api";
import { formatDateTime, isEventStarted } from "../utils/format";
import { getEventPosterUrl } from "../utils/eventPoster";

interface EventCardProps {
  event: EventItem;
}

export function EventCard({ event }: EventCardProps) {
  const started = isEventStarted(event.event_datetime);
  const soldOut = event.available_seats <= 0;

  return (
    <article className="group overflow-hidden rounded-lg border border-slate-200 bg-white transition hover:border-red-200 hover:shadow-md">
      <Link to={`/events/${event.id}`} className="block">
        <EventPoster imageUrl={getEventPosterUrl(event.category)} alt={`${event.category} event`} height="190px" tag={<EventBadge variant="category">{event.category}</EventBadge>}>
          <span className="px-4 text-center text-lg font-bold text-slate-700">{event.name}</span>
        </EventPoster>
        <div className="space-y-3 p-4">
          <div className="flex items-start justify-between gap-3">
            <h2 className="line-clamp-2 text-lg font-bold text-slate-900 group-hover:text-red-700">{event.name}</h2>
            <span className="shrink-0 font-mono text-[10px] text-slate-500">{event.event_code}</span>
          </div>
          <p className="text-sm text-slate-600">{event.venue}{event.city ? `, ${event.city}` : ""}</p>
          <p className="text-sm text-slate-500">{formatDateTime(event.event_datetime)}</p>
          <div className="flex items-end justify-between border-t border-slate-100 pt-3">
            <div className="space-y-1">
              <PriceTag amount={event.ticket_price} />
              <div><EventBadge variant={started ? "past" : soldOut ? "sold-out" : "available"}>{started ? "Event started" : soldOut ? "Sold out" : `${event.available_seats} seats left`}</EventBadge></div>
            </div>
            <span className="text-sm font-semibold text-red-700">Details <span aria-hidden="true">&rarr;</span></span>
          </div>
        </div>
      </Link>
    </article>
  );
}
