import { useEffect, useState } from "react";

import { extractApiErrorMessage } from "../api/client";
import { searchEvents } from "../api/events";
import { AlertBanner } from "../components/AlertBanner";
import { Button } from "../components/Button";
import { EventBadge } from "../components/EventBadge";
import { EventCard } from "../components/EventCard";
import { Skeleton } from "../components/Skeleton";
import type { EventItem, EventSearchParams } from "../types/api";

interface FilterDraft {
  name: string;
  venue: string;
  category: string;
  startDate: string;
  endDate: string;
  minPrice: string;
  maxPrice: string;
}

const EMPTY_FILTERS: FilterDraft = {
  name: "",
  venue: "",
  category: "",
  startDate: "",
  endDate: "",
  minPrice: "",
  maxPrice: "",
};

const CATEGORY_CHIPS = ["Music", "Conference", "Comedy", "Sports", "Food", "Cultural", "Startup"];

function hasActiveFilters(filters: FilterDraft): boolean {
  return Object.values(filters).some((value) => value.trim() !== "");
}

export function EventsDashboardPage() {
  const [draft, setDraft] = useState<FilterDraft>(EMPTY_FILTERS);
  const [appliedFilters, setAppliedFilters] = useState<FilterDraft>(EMPTY_FILTERS);
  const [page, setPage] = useState(1);
  const [events, setEvents] = useState<EventItem[]>([]);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [activeCategory, setActiveCategory] = useState<string | null>(null);
  const pageSize = 9;

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);

    const params: EventSearchParams = {
      page,
      page_size: pageSize,
      name: appliedFilters.name.trim() || undefined,
      venue: appliedFilters.venue.trim() || undefined,
      category: appliedFilters.category.trim() || activeCategory || undefined,
      start_date: appliedFilters.startDate
        ? new Date(appliedFilters.startDate).toISOString()
        : undefined,
      end_date: appliedFilters.endDate
        ? new Date(`${appliedFilters.endDate}T23:59:59`).toISOString()
        : undefined,
      min_price: appliedFilters.minPrice || undefined,
      max_price: appliedFilters.maxPrice || undefined,
    };

    searchEvents(params)
      .then((response) => {
        if (!active) return;
        setEvents(response.items);
        setTotal(response.total);
        setTotalPages(response.total_pages);
      })
      .catch((cause) => {
        if (active) setError(extractApiErrorMessage(cause, "Unable to load events."));
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [activeCategory, appliedFilters, page]);

  function handleFilterChange(key: keyof FilterDraft, value: string) {
    setDraft((current) => ({ ...current, [key]: value }));
  }

  function handleSearchSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPage(1);
    setAppliedFilters({ ...draft });
    setActiveCategory(null);
  }

  function handleReset() {
    setDraft(EMPTY_FILTERS);
    setAppliedFilters(EMPTY_FILTERS);
    setActiveCategory(null);
    setPage(1);
  }

  if (loading && events.length === 0) {
    return (
      <section className="space-y-6">
        <DiscoveryHero />
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {Array.from({ length: 6 }, (_, index) => <EventCardSkeleton key={index} />)}
        </div>
      </section>
    );
  }

  return (
    <section className="space-y-8">
      <DiscoveryHero />
      <section aria-label="Search events" className="space-y-4">
        <form onSubmit={handleSearchSubmit} className="grid gap-3 rounded-lg border border-slate-200 bg-white p-4 shadow-sm sm:grid-cols-2 lg:grid-cols-4">
          <label className="field sm:col-span-2 lg:col-span-2">
            <span className="label">Event name</span>
            <input className="input" placeholder="Search by event name" value={draft.name} onChange={(event) => handleFilterChange("name", event.target.value)} />
          </label>
          <label className="field">
            <span className="label">Venue</span>
            <input className="input" placeholder="City or venue" value={draft.venue} onChange={(event) => handleFilterChange("venue", event.target.value)} />
          </label>
          <label className="field">
            <span className="label">Category</span>
            <input className="input" placeholder="Any category" value={draft.category} onChange={(event) => handleFilterChange("category", event.target.value)} />
          </label>
          <label className="field">
            <span className="label">From</span>
            <input className="input" type="date" value={draft.startDate} onChange={(event) => handleFilterChange("startDate", event.target.value)} />
          </label>
          <label className="field">
            <span className="label">To</span>
            <input className="input" type="date" value={draft.endDate} onChange={(event) => handleFilterChange("endDate", event.target.value)} />
          </label>
          <label className="field">
            <span className="label">Minimum price</span>
            <input className="input" type="number" min="0" step="0.01" placeholder="INR 0" value={draft.minPrice} onChange={(event) => handleFilterChange("minPrice", event.target.value)} />
          </label>
          <label className="field">
            <span className="label">Maximum price</span>
            <input className="input" type="number" min="0" step="0.01" placeholder="No limit" value={draft.maxPrice} onChange={(event) => handleFilterChange("maxPrice", event.target.value)} />
          </label>
          <div className="flex items-end gap-2 sm:col-span-2 lg:col-span-4">
            <Button type="submit" variant="primary" loading={loading}>Search events</Button>
            <Button type="button" variant="outline" onClick={handleReset}>Reset</Button>
          </div>
        </form>

        <div className="flex flex-wrap gap-2" aria-label="Popular categories">
          {CATEGORY_CHIPS.map((category) => (
            <Button
              key={category}
              type="button"
              variant={activeCategory === category ? "secondary" : "ghost"}
              size="sm"
              aria-pressed={activeCategory === category}
              onClick={() => {
                setPage(1);
                setActiveCategory(activeCategory === category ? null : category);
              }}
            >
              {category}
            </Button>
          ))}
        </div>
      </section>

      {error ? <AlertBanner variant="error" message={error} /> : null}
      <div className="flex items-end justify-between gap-4 border-b border-slate-200 pb-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Upcoming events</h2>
          <p className="mt-1 text-sm text-slate-600">{total} {total === 1 ? "event" : "events"} found</p>
        </div>
        {hasActiveFilters(appliedFilters) || activeCategory ? <EventBadge variant="category">Filtered</EventBadge> : null}
      </div>

      {loading ? (
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {Array.from({ length: 3 }, (_, index) => <EventCardSkeleton key={index} />)}
        </div>
      ) : events.length === 0 ? (
        <div className="rounded-lg border border-dashed border-slate-300 bg-white px-6 py-12 text-center">
          <p className="font-semibold text-slate-900">No upcoming events match your criteria.</p>
          <p className="mt-1 text-sm text-slate-600">Try changing your search or clearing the filters.</p>
        </div>
      ) : (
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {events.map((event) => <EventCard key={event.id} event={event} />)}
        </div>
      )}

      {totalPages > 1 ? (
        <nav className="flex items-center justify-center gap-3" aria-label="Event pages">
          <Button variant="outline" size="sm" disabled={page <= 1 || loading} onClick={() => setPage((current) => Math.max(1, current - 1))}>Previous</Button>
          <span className="text-sm text-slate-600">Page {page} of {totalPages}</span>
          <Button variant="outline" size="sm" disabled={page >= totalPages || loading} onClick={() => setPage((current) => Math.min(totalPages, current + 1))}>Next</Button>
        </nav>
      ) : null}
    </section>
  );
}

function DiscoveryHero() {
  return (
    <div className="overflow-hidden rounded-lg bg-slate-900 px-6 py-10 text-white sm:px-10 sm:py-14">
      <p className="text-xs font-semibold uppercase tracking-widest text-red-300">Find your next moment</p>
      <h1 className="mt-3 max-w-2xl text-3xl font-bold sm:text-4xl">Live events, worth showing up for.</h1>
      <p className="mt-3 max-w-xl text-sm text-slate-300">Discover concerts, comedy, sport, and more in your city.</p>
    </div>
  );
}

function EventCardSkeleton() {
  return (
    <div className="overflow-hidden rounded-lg border border-slate-200 bg-white">
      <Skeleton className="h-48 rounded-none" />
      <div className="space-y-3 p-4">
        <Skeleton variant="text" className="w-2/3" />
        <Skeleton variant="text" />
        <Skeleton variant="text" className="w-1/2" />
      </div>
    </div>
  );
}
