"""CLI entry point for CheapTravelFinder.

Provides Click commands for running the scheduler, executing immediate
scraping cycles, generating trend reports, sending email reports,
setting up Windows Task Scheduler, and validating configuration.
Uses the rich library for colored tables, progress bars, and formatted output.
"""

from __future__ import annotations

import asyncio
import logging
import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING

import click
from rich.console import Console

if TYPE_CHECKING:
    from cheap_travel_finder.config import RouteConfig
    from cheap_travel_finder.reporter import TrendReporter
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table

logger = logging.getLogger(__name__)
console = Console()


@click.group()
def cli() -> None:
    """CheapTravelFinder — Track flight prices automatically."""


@cli.command()
def run() -> None:
    """Start the scheduler for daily price scraping."""
    from cheap_travel_finder.config import load_config, load_env
    from cheap_travel_finder.email_notifier import EmailNotifier
    from cheap_travel_finder.logging_config import setup_logging
    from cheap_travel_finder.scheduler import ScrapingScheduler
    from cheap_travel_finder.scrapers import get_default_registry
    from cheap_travel_finder.store import PriceStore

    env = load_env()
    setup_logging(env)
    config = load_config()
    registry = get_default_registry()
    store = PriceStore(data_dir=Path(env.data_dir))
    notifier = EmailNotifier(env)
    scheduler = ScrapingScheduler(
        config=config, env=env, registry=registry, store=store, email_notifier=notifier
    )

    console.print(
        f"[bold blue]Starting scheduler[/bold blue] — scraping {len(config.routes)} route(s) "
        f"daily at {env.schedule_hour:02d}:{env.schedule_minute:02d} UTC"
    )
    logger.info("CLI 'run' command invoked")
    scheduler.start()


@cli.command()
def scrape_now() -> None:
    """Run a single scraping cycle immediately."""
    from cheap_travel_finder.config import load_config, load_env
    from cheap_travel_finder.logging_config import setup_logging
    from cheap_travel_finder.reporter import TrendReporter
    from cheap_travel_finder.scheduler import ScrapingScheduler
    from cheap_travel_finder.scrapers import get_default_registry
    from cheap_travel_finder.store import PriceStore

    env = load_env()
    setup_logging(env)
    config = load_config()
    registry = get_default_registry()
    store = PriceStore(data_dir=Path(env.data_dir))
    scheduler = ScrapingScheduler(config=config, env=env, registry=registry, store=store)

    logger.info("CLI 'scrape-now' command invoked")

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        task = progress.add_task(
            f"Scraping {len(config.routes)} route(s)...", total=None
        )
        asyncio.run(scheduler.run_scraping_cycle())
        progress.update(task, description="[green]Scraping complete!")

    # Display summary table
    reporter = TrendReporter(store=store)
    _display_summary_table(config.routes, reporter)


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
            console.print(
                f"[red]Error:[/red] Invalid route format '{route}'. Use ORIGIN-DEST, e.g. GRU-SJO."
            )
            sys.exit(1)
        origin, destination = parts
        routes_to_report = [
            r for r in config.routes if r.origin == origin and r.destination == destination
        ]
        if not routes_to_report:
            console.print(f"No configured routes match {origin}-{destination}.")
            return
    else:
        routes_to_report = config.routes

    _display_summary_table(routes_to_report, reporter)


@cli.command()
def email_report() -> None:
    """Run a scraping cycle and send the email report immediately."""
    from cheap_travel_finder.config import load_config, load_env
    from cheap_travel_finder.email_notifier import EmailNotifier
    from cheap_travel_finder.logging_config import setup_logging
    from cheap_travel_finder.scheduler import ScrapingScheduler
    from cheap_travel_finder.scrapers import get_default_registry
    from cheap_travel_finder.store import PriceStore

    env = load_env()
    setup_logging(env)
    config = load_config()
    registry = get_default_registry()
    store = PriceStore(data_dir=Path(env.data_dir))
    notifier = EmailNotifier(env)
    scheduler = ScrapingScheduler(
        config=config, env=env, registry=registry, store=store, email_notifier=notifier
    )

    logger.info("CLI 'email-report' command invoked")

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        task = progress.add_task("Scraping and sending email report...", total=None)
        asyncio.run(scheduler.run_scraping_cycle(send_email=True))
        progress.update(task, description="[green]Email report complete!")

    console.print("[green]✓[/green] Scraping cycle and email report finished.")


@cli.command()
@click.option(
    "--time",
    "schedule_time",
    default="08:00",
    help="Daily execution time in HH:MM format (default: 08:00).",
)
def setup_scheduler(schedule_time: str) -> None:
    """Register a Windows Task Scheduler task for daily execution."""
    logger.info("CLI 'setup-scheduler' command invoked (time=%s)", schedule_time)

    script_path = Path("setup_scheduler.ps1")
    if not script_path.exists():
        console.print("[red]Error:[/red] setup_scheduler.ps1 not found in project root.")
        sys.exit(1)

    try:
        result = subprocess.run(  # noqa: S603
            [
                "powershell",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(script_path),
                "-Time",
                schedule_time,
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode == 0:
            console.print(
                f"[green]✓[/green] Scheduled task registered "
                f"for daily execution at {schedule_time}."
            )
            if result.stdout.strip():
                console.print(result.stdout.strip())
        else:
            console.print("[red]Error:[/red] Failed to register scheduled task.")
            if result.stderr.strip():
                console.print(f"[red]{result.stderr.strip()}[/red]")
    except FileNotFoundError:
        console.print(
            "[red]Error:[/red] PowerShell not found. "
            "This command requires Windows with PowerShell."
        )
        sys.exit(1)


@cli.command()
def validate_config() -> None:
    """Validate the configuration file and environment."""
    logger.info("CLI 'validate-config' command invoked")

    # Validate environment variables
    console.print("Validating environment (.env)...")
    try:
        from cheap_travel_finder.config import load_env

        env = load_env()
        console.print(
            f"  [green]✓[/green] Environment OK "
            f"(log_level={env.log_level}, data_dir={env.data_dir})"
        )
        if env.gmail_address:
            console.print(f"  [green]✓[/green] Email configured (sender={env.gmail_address})")
        else:
            console.print("  [yellow]![/yellow] Email not configured (optional)")
    except SystemExit as e:
        console.print(f"  [red]✗[/red] Environment error: {e}")
        sys.exit(1)

    # Validate config.yaml
    console.print("Validating configuration (config.yaml)...")
    try:
        from cheap_travel_finder.config import load_config

        config = load_config()
        console.print(
            f"  [green]✓[/green] Configuration OK ({len(config.routes)} route(s) defined)"
        )
        for route_config in config.routes:
            airlines = ", ".join(route_config.airlines)
            console.print(
                f"    - {route_config.origin} → {route_config.destination} "
                f"({route_config.outbound_date} → {route_config.return_date}) "
                f"[{airlines}]"
            )
    except SystemExit as e:
        console.print(f"  [red]✗[/red] Configuration error: {e}")
        sys.exit(1)

    console.print("")
    console.print("[green]All validations passed.[/green]")


# ---------------------------------------------------------------------------
# Helper functions
# ---------------------------------------------------------------------------


def _display_summary_table(
    routes: list[RouteConfig],
    reporter: TrendReporter,
) -> None:
    """Display a rich summary table for the given routes.

    Args:
        routes: List of RouteConfig objects.
        reporter: TrendReporter instance.
    """

    table = Table(title="Flight Price Summary", show_header=True, header_style="bold blue")
    table.add_column("Route", style="bold")
    table.add_column("Dates")
    table.add_column("Cheapest", justify="right")
    table.add_column("Min", justify="right")
    table.add_column("Max", justify="right")
    table.add_column("Trend")
    table.add_column("Records", justify="right")

    for route_config in routes:
        summary = reporter.summary(route_config)
        route_label = f"{route_config.origin} → {route_config.destination}"
        dates_label = f"{route_config.outbound_date} → {route_config.return_date}"

        if summary is None:
            table.add_row(route_label, dates_label, "—", "—", "—", "—", "0")
            continue

        # Color-coded trend
        direction_display = _format_trend(summary.direction)

        table.add_row(
            route_label,
            dates_label,
            f"${summary.current_price:.2f}",
            f"${summary.min_price:.2f}",
            f"${summary.max_price:.2f}",
            direction_display,
            str(summary.record_count),
        )

    console.print()
    console.print(table)
    console.print()


def _format_trend(direction: str) -> str:
    """Format trend direction with color and arrow for rich output.

    Args:
        direction: One of 'rising', 'falling', 'stable', 'insufficient_data'.

    Returns:
        A rich-formatted string with color and arrow symbol.
    """
    mapping = {
        "rising": "[red]↑ rising[/red]",
        "falling": "[green]↓ falling[/green]",
        "stable": "[dim]→ stable[/dim]",
        "insufficient_data": "[dim]? insufficient data[/dim]",
    }
    return mapping.get(direction, f"[dim]{direction}[/dim]")
