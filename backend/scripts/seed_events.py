"""Idempotent demo event seeder for the Event Ticket Booking System."""

from __future__ import annotations

import logging
import sys
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.core.database import SessionLocal, engine
from app.models import Event

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("scripts.seed_events")

DEMO_EVENTS: list[dict] = [
    # ===================== Music Concerts =====================
    {
        "event_code": "DEMO-MUM-001",
        "name": "Bollywood Live: Arijit Singh Concert",
        "description": "An unforgettable evening with Arijit Singh performing his greatest hits.",
        "venue": "DY Patil Stadium",
        "city": "Mumbai",
        "category": "Music",
        "days_ahead": 45,
        "ticket_price": "2500.00",
        "total_capacity": 50000,
        "available_seats": 48200,
    },
    {
        "event_code": "DEMO-BLR-002",
        "name": "Indie Rock Night at The Humming Tree",
        "description": "Bangalore's best indie bands take the stage.",
        "venue": "The Humming Tree",
        "city": "Bengaluru",
        "category": "Music",
        "days_ahead": 12,
        "ticket_price": "800.00",
        "total_capacity": 400,
        "available_seats": 312,
    },
    {
        "event_code": "DEMO-DEL-003",
        "name": "Sufi Soul Evening",
        "description": "Traditional Sufi music and qawwali performance under the stars.",
        "venue": "Lodhi Gardens Amphitheatre",
        "city": "Delhi",
        "category": "Music",
        "days_ahead": 8,
        "ticket_price": "600.00",
        "total_capacity": 1200,
        "available_seats": 45,
    },
    # ===================== Technology Conferences =====================
    {
        "event_code": "DEMO-BLR-004",
        "name": "India Tech Summit 2026",
        "description": "Asia's leading technology conference featuring AI, cloud, and blockchain.",
        "venue": "Bangalore International Exhibition Centre",
        "city": "Bengaluru",
        "category": "Conference",
        "days_ahead": 30,
        "ticket_price": "15000.00",
        "total_capacity": 3000,
        "available_seats": 2150,
    },
    {
        "event_code": "DEMO-HYD-005",
        "name": "CyberSec India Conference",
        "description": "Cybersecurity professionals discuss threats and digital security.",
        "venue": "HITEX Exhibition Centre",
        "city": "Hyderabad",
        "category": "Conference",
        "days_ahead": 22,
        "ticket_price": "12000.00",
        "total_capacity": 1500,
        "available_seats": 890,
    },
    # ===================== Startup Events =====================
    {
        "event_code": "DEMO-MUM-006",
        "name": "Mumbai Startup Pitch Day",
        "description": "Early-stage startups pitch to investors in Mumbai's startup ecosystem.",
        "venue": "Jio World Convention Centre",
        "city": "Mumbai",
        "category": "Startup",
        "days_ahead": 18,
        "ticket_price": "3000.00",
        "total_capacity": 800,
        "available_seats": 670,
    },
    {
        "event_code": "DEMO-BLR-007",
        "name": "Founders Circle Bengaluru",
        "description": "Startup founders share lessons from scaling to Series B and beyond.",
        "venue": "The Leela Palace",
        "city": "Bengaluru",
        "category": "Startup",
        "days_ahead": 10,
        "ticket_price": "5000.00",
        "total_capacity": 150,
        "available_seats": 23,
    },
    # ===================== Comedy Shows =====================
    {
        "event_code": "DEMO-DEL-008",
        "name": "Stand-Up Comedy Night: Laugh Riot",
        "description": "India's top stand-up comedians deliver an evening of laughter.",
        "venue": "Talkatora Stadium",
        "city": "Delhi",
        "category": "Comedy",
        "days_ahead": 15,
        "ticket_price": "1200.00",
        "total_capacity": 3000,
        "available_seats": 2840,
    },
    {
        "event_code": "DEMO-MUM-009",
        "name": "Comedy Store Open Mic",
        "description": "Emerging comedians test new material in Mumbai's comedy club.",
        "venue": "The Comedy Store",
        "city": "Mumbai",
        "category": "Comedy",
        "days_ahead": 5,
        "ticket_price": "500.00",
        "total_capacity": 200,
        "available_seats": 8,
    },
    # ===================== Sports Events =====================
    {
        "event_code": "DEMO-MUM-010",
        "name": "IPL Cricket: Mumbai Indians vs CSK",
        "description": "Blockbuster IPL match: Mumbai Indians vs Chennai Super Kings.",
        "venue": "Wankhede Stadium",
        "city": "Mumbai",
        "category": "Sports",
        "days_ahead": 60,
        "ticket_price": "3500.00",
        "total_capacity": 33000,
        "available_seats": 0,
    },
    {
        "event_code": "DEMO-KOL-011",
        "name": "Kolkata Derby: East Bengal vs Mohun Bagan",
        "description": "The fiercest rivalry in Indian football at Salt Lake Stadium.",
        "venue": "Salt Lake Stadium",
        "city": "Kolkata",
        "category": "Sports",
        "days_ahead": 25,
        "ticket_price": "1500.00",
        "total_capacity": 68000,
        "available_seats": 52000,
    },
    # ===================== Food Festivals =====================
    {
        "event_code": "DEMO-PUN-012",
        "name": "Pune Food & Wine Festival",
        "description": "Maharashtra's culinary heritage with stalls from the city's best restaurants.",
        "venue": "Pune University Grounds",
        "city": "Pune",
        "category": "Food",
        "days_ahead": 14,
        "ticket_price": "1800.00",
        "total_capacity": 5000,
        "available_seats": 4100,
    },
    {
        "event_code": "DEMO-CHE-013",
        "name": "Chennai Street Food Crawl",
        "description": "Guided tour through Chennai's best street food stalls.",
        "venue": "Marina Beach",
        "city": "Chennai",
        "category": "Food",
        "days_ahead": 6,
        "ticket_price": "900.00",
        "total_capacity": 300,
        "available_seats": 300,
    },
    # ===================== Cultural Events =====================
    {
        "event_code": "DEMO-CHE-014",
        "name": "Chennai Classical Dance Festival",
        "description": "Bharatanatyam and Carnatic music by award-winning artists from South India.",
        "venue": "Narada Gana Sabha",
        "city": "Chennai",
        "category": "Cultural",
        "days_ahead": 20,
        "ticket_price": "2000.00",
        "total_capacity": 800,
        "available_seats": 150,
    },
    {
        "event_code": "DEMO-AHM-015",
        "name": "Navratri Garba Nights Ahmedabad",
        "description": "Nine nights of traditional Garba and Raas dance celebrating Navratri.",
        "venue": "GMDC Ground",
        "city": "Ahmedabad",
        "category": "Cultural",
        "days_ahead": 50,
        "ticket_price": "2500.00",
        "total_capacity": 20000,
        "available_seats": 18500,
    },
    # ===================== Edge Case Events =====================
    {
        "event_code": "DEMO-MUM-016",
        "name": "Last Week's Poetry Slam",
        "description": "Past event retained for historical reference.",
        "venue": "Prithvi Theatre",
        "city": "Mumbai",
        "category": "Cultural",
        "days_ahead": -10,
        "ticket_price": "400.00",
        "total_capacity": 250,
        "available_seats": 0,
    },
    {
        "event_code": "DEMO-DEL-017",
        "name": "Startup Expo Delhi - Starting Soon",
        "description": "Delhi's largest startup exhibition opens in just 2 hours.",
        "venue": "Pragati Maidan",
        "city": "Delhi",
        "category": "Startup",
        "days_ahead": 0.0833,
        "ticket_price": "2000.00",
        "total_capacity": 5000,
        "available_seats": 3,
    },
    {
        "event_code": "DEMO-HYD-018",
        "name": "Hyderabad Literature Festival",
        "description": "Authors, poets, and readers celebrate Urdu and Telugu literature.",
        "venue": "Salar Jung Museum Lawns",
        "city": "Hyderabad",
        "category": "Cultural",
        "days_ahead": 35,
        "ticket_price": "1000.00",
        "total_capacity": 1200,
        "available_seats": 1150,
    },
]


def _event_datetime(days_ahead: float) -> datetime:
    """Generate a timezone-aware UTC datetime relative to now."""
    return datetime.now(UTC) + timedelta(days=days_ahead)


def seed_events() -> dict[str, int]:
    """Insert demo events idempotently.

    Returns a dict with counts: created, skipped, errors.
    """
    stats = {"created": 0, "skipped": 0, "errors": 0}

    with SessionLocal() as db:
        try:
            existing_codes = {
                row[0]
                for row in db.execute(select(Event.event_code)).fetchall()
            }

            for event_data in DEMO_EVENTS:
                code = event_data["event_code"]

                if code in existing_codes:
                    logger.info("Skipping %s (already exists)", code)
                    stats["skipped"] += 1
                    continue

                event = Event(
                    event_code=code,
                    name=event_data["name"],
                    description=event_data.get("description"),
                    venue=event_data["venue"],
                    city=event_data.get("city"),
                    category=event_data["category"],
                    event_datetime=_event_datetime(event_data["days_ahead"]),
                    ticket_price=Decimal(event_data["ticket_price"]),
                    total_capacity=event_data.get("total_capacity"),
                    available_seats=event_data["available_seats"],
                )
                db.add(event)
                logger.info(
                    "Created %s: %s (%s)",
                    code,
                    event_data["name"],
                    event_data["city"],
                )
                stats["created"] += 1

            db.commit()
            logger.info(
                "Seeding complete: %d created, %d skipped, %d errors",
                stats["created"],
                stats["skipped"],
                stats["errors"],
            )

        except SQLAlchemyError as exc:
            db.rollback()
            logger.error("Database error during seeding: %s", exc)
            stats["errors"] += 1
            raise
        except Exception as exc:
            db.rollback()
            logger.error("Unexpected error during seeding: %s", exc)
            stats["errors"] += 1
            raise

    return stats


def main() -> None:
    """Entry point for `python -m scripts.seed_events`."""
    logger.info("Starting demo event seeding...")
    logger.info("Database: %s", engine.url)

    try:
        stats = seed_events()
        if stats["errors"] > 0:
            logger.warning("Seeding completed with errors")
            sys.exit(1)
        logger.info("Seeding completed successfully")
    except Exception as exc:
        logger.error("Seeding failed: %s", exc)
        sys.exit(1)


if __name__ == "__main__":
    main()