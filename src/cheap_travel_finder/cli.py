"""CLI entry point for CheapTravelFinder.

Provides Click commands for running the scheduler, executing immediate
scraping cycles, generating trend reports, and validating configuration.
"""

from __future__ import annotations

import asyncio
import logging
import sys
from pathlib import Path

import click

logger = logging.getLogger(__name__)


@click.group()
def cli() -> None:
    """CheapTravelFinder — Track flight prices automatically."""


@cli.command()
def run() -> None:
    """Start the scheduler for daily price scraping."""
    from cheap_travel_finder.config import load_config, load_env
    from cheap_travel_finder.logging_config import setup_logging
    from cheap_travel_finder.scheduler import ScrapingScheduler
    from cheap_travel_finder.scrapers import get_default_registry
    from cheap_travel_finder.store import PriceStore

    env = load_env()
    setup_logging(env)
    config = load_config()
    registry = get_default_registry()
    store = PriceStore(data_dir=Path(env.data_dir))
    scheduler = ScrapingScheduler(config=config, env=env, registry=registry, store=store)

    click.echo(
        f"Starting scheduler — scraping {len(config.routes)} route(s) "
        f"daily at {env.schedule_hour:02d}:{env.schedule_minute:02d} UTC"
    )
    logger.info("CLI 'run' command invoked")
    scheduler.start()


@cli.command()
def scrape_now() -> None:
    """Run a single scraping cycle immediately."""
    from cheap_travel_finder.config import load_config, load_env
    from cheap_travel_finder.logging_config import setup_logging
    from cheap_travel_finder.scheduler import ScrapingScheduler
    from cheap_travel_finder.scrapers import get_default_registry
    from cheap_travel_finder.store import PriceStore

    env = load_env()
    setup_logging(env)
    config = load_config()
    registry = get_default_registry()
    store = PriceStore(data_dir=Path(env.data_dir))
    scheduler = ScrapingScheduler(config=config, env=env, registry=registry, store=store)

    click.echo(f"Running immediate scraping cycle for {len(config.routes)} route(s)...")
    logger.info("CLI 'scrape-now' command invoked")
    asyncio.run(scheduler.run_scraping_cycle())
    click.echo("Scraping cycle complete.")


@cli.command()
@click.option(
    "--route",
    default=None,
    help="Route in ORIGIN-DEST format, e.g. GRU-SJO. Shows all routes if omitted.",
)
def report(route: str | None) -> None:
    """Show price trend report for tracked routes."""
    from cheap_travel_finder.config import load_config, load_env
    from cheap_travel_finder.logging_config import setup_logging
    from cheap_travel_finder.reporter import TrendReporter
    from cheap_travel_finder.store import PriceStore

    env = load_env()
    setup_logging(env)
    config = load_config()
    store = PriceStore(data_dir=Path(env.data_dir))
    reporter = TrendReporter(store=store)

    logger.info("CLI 'report' command invoked (route=%s)", route)

    # Determine which routes to report on
    if route is not None:
        parts = route.upper().split("-")
        if len(parts) != 2 or not all(len(p) == 3 and p.isalpha() for p in parts):
            click.echo(f"Error: Invalid route format '{route}'. Use ORIGIN-DEST, e.g. GRU-SJO.")
            sys.exit(1)
        origin, destination = parts
        routes_to_report = [
            r for r in config.routes if r.origin == origin and r.destination == destination
        ]
        if not routes_to_report:
            click.echo(f"No configured routes match {origin}-{destination}.")
            return
    else:
        routes_to_report = config.routes

    for route_config in routes_to_report:
        summary = reporter.summary(route_config)
        route_label = f"{route_config.origin} → {route_config.destination}"

        click.echo("")
        click.echo(f"{'=' * 50}")
        click.echo(f"  Route: {route_label}")
        click.echo(
            f"  Dates: {route_config.outbound_date} → {route_config.return_date}"
        )
        click.echo(f"{'=' * 50}")

        if summary is None:
            click.echo("  No price data available for this route.")
            click.echo("")
            continue

        direction_symbol = {
            "rising": "↑",
            "falling": "↓",
            "stable": "→",
            "insufficient_data": "?",
        }
        symbol = direction_symbol.get(summary.direction, "?")

        click.echo(f"  Current price : {summary.current_price} {summary.currency}")
        click.echo(f"  Min price     : {summary.min_price} {summary.currency}")
        click.echo(f"  Max price     : {summary.max_price} {summary.currency}")
        click.echo(f"  Trend         : {summary.direction} {symbol}")
        click.echo(f"  Data points   : {summary.record_count}")
        click.echo(f"  First seen    : {summary.first_seen.strftime('%Y-%m-%d %H:%M UTC')}")
        click.echo(f"  Last seen     : {summary.last_seen.strftime('%Y-%m-%d %H:%M UTC')}")
        click.echo("")


@cli.command()
def validate_config() -> None:
    """Validate the configuration file and environment."""
    logger.info("CLI 'validate-config' command invoked")

    # Validate environment variables
    click.echo("Validating environment (.env)...")
    try:
        from cheap_travel_finder.config import load_env

        env = load_env()
        click.echo(f"  ✓ Environment OK (log_level={env.log_level}, data_dir={env.data_dir})")
    except SystemExit as e:
        click.echo(f"  ✗ Environment error: {e}")
        sys.exit(1)

    # Validate config.yaml
    click.echo("Validating configuration (config.yaml)...")
    try:
        from cheap_travel_finder.config import load_config

        config = load_config()
        click.echo(f"  ✓ Configuration OK ({len(config.routes)} route(s) defined)")
        for route_config in config.routes:
            airlines = ", ".join(route_config.airlines)
            click.echo(
                f"    - {route_config.origin} → {route_config.destination} "
                f"({route_config.outbound_date} → {route_config.return_date}) "
                f"[{airlines}]"
            )
    except SystemExit as e:
        click.echo(f"  ✗ Configuration error: {e}")
        sys.exit(1)

    click.echo("")
    click.echo("All validations passed.")
