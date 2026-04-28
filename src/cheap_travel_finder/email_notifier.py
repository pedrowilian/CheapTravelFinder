"""Email notifier for CheapTravelFinder.

Composes and sends HTML email reports via Gmail SMTP using Python's
built-in smtplib and email.mime modules. Requires a Gmail App Password
for authentication.
"""

from __future__ import annotations

import logging
import smtplib
from datetime import UTC, datetime
from decimal import Decimal
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from cheap_travel_finder.config import EnvConfig, RouteConfig
    from cheap_travel_finder.models import PriceRecord, RouteSummary

logger = logging.getLogger(__name__)

# Inline CSS constants (kept short for readability)
_GREEN = "#28a745"
_RED = "#dc3545"
_GRAY = "#6c757d"
_BLUE = "#1a73e8"
_BORDER = "1px solid #dee2e6"
_TD = f"padding: 10px 15px; border: {_BORDER}"
_TD_BOLD = f"{_TD}; font-weight: bold"
_TD_SM = f"padding: 8px 12px; border-bottom: {_BORDER}"


class EmailNotifier:
    """Sends HTML email reports via Gmail SMTP.

    Uses Python's built-in smtplib with STARTTLS on port 587.
    All email functionality is optional — if credentials are not configured,
    the notifier logs a warning and skips silently.
    """

    SMTP_HOST = "smtp.gmail.com"
    SMTP_PORT = 587

    def __init__(self, env: EnvConfig) -> None:
        """Initialize the email notifier from environment configuration.

        Args:
            env: The validated environment configuration containing
                 email settings.
        """
        self._sender = env.gmail_address
        self._password = env.gmail_app_password
        self._recipients = env.email_recipients

    @property
    def is_configured(self) -> bool:
        """Return True if all email credentials are present."""
        return bool(
            self._sender and self._password and self._recipients
        )

    def send_report(
        self,
        route_summaries: list[tuple[RouteConfig, RouteSummary]],
        top_flights: dict[str, list[PriceRecord]],
        day_over_day: (
            dict[str, tuple[Decimal, Decimal] | None] | None
        ) = None,
    ) -> None:
        """Compose and send the HTML email report.

        Args:
            route_summaries: List of (route, summary) tuples.
            top_flights: Dict mapping route label to top 5 cheapest
                         flights.
            day_over_day: Optional dict mapping route label to
                          (abs_change, pct_change) or None.

        Logs error and returns without crashing on any SMTP failure.
        """
        if not self.is_configured:
            logger.warning("Email not configured, skipping send")
            return

        sender = self._sender
        password = self._password
        recipients = self._recipients

        if sender is None or password is None or not recipients:
            logger.warning("Email not configured, skipping send")
            return

        if day_over_day is None:
            day_over_day = {}

        html = self._build_html(
            route_summaries, top_flights, day_over_day
        )
        cheapest = self._find_cheapest_price(route_summaries)
        subject = f"✈️ Flight Deals — Cheapest: ${cheapest}"

        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = sender
        msg["To"] = ", ".join(recipients)
        msg.attach(MIMEText(html, "html"))

        try:
            with smtplib.SMTP(
                self.SMTP_HOST, self.SMTP_PORT
            ) as server:
                server.starttls()
                server.login(sender, password)
                server.sendmail(
                    sender,
                    recipients,
                    msg.as_string(),
                )
            logger.info("Email report sent to %s", recipients)
        except smtplib.SMTPAuthenticationError as e:
            logger.error("Email authentication failed: %s", e)
        except smtplib.SMTPConnectError as e:
            logger.error("Email connection failed: %s", e)
        except Exception as e:
            logger.error("Failed to send email: %s", e)

    def _build_html(
        self,
        route_summaries: list[tuple[RouteConfig, RouteSummary]],
        top_flights: dict[str, list[PriceRecord]],
        day_over_day: dict[str, tuple[Decimal, Decimal] | None],
    ) -> str:
        """Build the HTML email body with inline CSS."""
        now = datetime.now(tz=UTC).strftime("%Y-%m-%d %H:%M UTC")

        sections = []
        for route, summary in route_summaries:
            route_label = f"{route.origin}->{route.destination}"
            dod = day_over_day.get(route_label)
            flights = top_flights.get(route_label, [])
            section = self._build_route_section(
                route, summary, flights, dod
            )
            sections.append(section)

        route_html = "\n".join(sections)
        return _wrap_email(now, route_html)

    def _build_route_section(
        self,
        route: RouteConfig,
        summary: RouteSummary,
        flights: list[PriceRecord],
        dod: tuple[Decimal, Decimal] | None,
    ) -> str:
        """Build HTML section for a single route."""
        route_label = f"{route.origin} → {route.destination}"
        dates = f"{route.outbound_date} → {route.return_date}"
        arrow, color = self._get_trend_display(summary.direction)
        dod_html = _format_dod(dod)

        # Cheapest flight info
        c_airline = c_stops = c_dur = "—"
        if flights:
            c = flights[0]
            c_airline = c.airline_name
            c_stops = str(c.stops) if c.stops is not None else "—"
            c_dur = c.duration or "—"

        price_str = f"${summary.min_price:.2f} {summary.currency}"
        minmax = (
            f"${summary.min_price:.2f} / "
            f"${summary.max_price:.2f} {summary.currency}"
        )
        trend_span = (
            f'<span style="color: {color}; font-weight: bold;">'
            f"{summary.direction} {arrow}</span>"
        )

        summary_rows = _table_rows([
            ("Cheapest Price", f'<span style="font-size: 18px; '
             f'font-weight: bold; color: {_BLUE};">'
             f'{price_str}</span>'),
            ("Airline", c_airline),
            ("Stops", c_stops),
            ("Duration", c_dur),
            ("Day-over-Day", dod_html),
            ("Trend", trend_span),
            ("Min / Max", minmax),
        ])

        flight_rows = self._build_flight_rows(flights[:5])

        return (
            f'<div style="margin-bottom: 30px;">'
            f'<h2 style="color: #333; font-size: 18px; '
            f'border-bottom: 2px solid {_BLUE}; '
            f'padding-bottom: 8px;">{route_label}</h2>'
            f'<p style="color: #666; margin: 5px 0 15px 0; '
            f'font-size: 14px;">Dates: {dates}</p>'
            f'<table style="width: 100%; border-collapse: collapse; '
            f'margin-bottom: 20px;">{summary_rows}</table>'
            f'<h3 style="color: #333; font-size: 16px; '
            f'margin-bottom: 10px;">Top 5 Cheapest Flights</h3>'
            f'<table style="width: 100%; border-collapse: collapse;">'
            f"<thead><tr style=\"background-color: {_BLUE}; "
            f'color: #fff;">'
            f'<th style="padding: 10px 12px; text-align: left;">'
            f"Airline</th>"
            f'<th style="padding: 10px 12px; text-align: right;">'
            f"Price</th>"
            f'<th style="padding: 10px 12px; text-align: center;">'
            f"Stops</th>"
            f'<th style="padding: 10px 12px; text-align: left;">'
            f"Duration</th>"
            f'<th style="padding: 10px 12px; text-align: left;">'
            f"Departure</th>"
            f'<th style="padding: 10px 12px; text-align: left;">'
            f"Arrival</th>"
            f"</tr></thead>"
            f"<tbody>{flight_rows}</tbody></table></div>"
        )

    def _build_flight_rows(
        self, flights: list[PriceRecord]
    ) -> str:
        """Build HTML table rows for the top flights."""
        if not flights:
            return (
                '<tr><td colspan="6" style="padding: 10px; '
                'text-align: center; color: #6c757d;">'
                "No flight data available</td></tr>"
            )

        rows = []
        for i, f in enumerate(flights):
            bg = ' style="background-color: #f8f9fa;"' if i % 2 == 0 else ""
            stops = str(f.stops) if f.stops is not None else "—"
            dur = f.duration or "—"
            dep = f.departure_time or "—"
            arr = f.arrival_time or "—"
            rows.append(
                f"<tr{bg}>"
                f'<td style="{_TD_SM}">{f.airline_name}</td>'
                f'<td style="{_TD_SM}; text-align: right; '
                f'font-weight: bold;">${f.price:.2f}</td>'
                f'<td style="{_TD_SM}; text-align: center;">'
                f"{stops}</td>"
                f'<td style="{_TD_SM}">{dur}</td>'
                f'<td style="{_TD_SM}">{dep}</td>'
                f'<td style="{_TD_SM}">{arr}</td>'
                f"</tr>"
            )
        return "".join(rows)

    @staticmethod
    def _get_trend_display(direction: str) -> tuple[str, str]:
        """Map trend direction to arrow symbol and color."""
        mapping: dict[str, tuple[str, str]] = {
            "rising": ("↑", _RED),
            "falling": ("↓", _GREEN),
            "stable": ("→", _GRAY),
            "insufficient_data": ("—", _GRAY),
        }
        return mapping.get(direction, ("—", _GRAY))

    @staticmethod
    def _get_change_display(
        abs_change: Decimal,
    ) -> tuple[str, str]:
        """Map absolute price change to arrow symbol and color."""
        if abs_change > 0:
            return ("↑", _RED)
        if abs_change < 0:
            return ("↓", _GREEN)
        return ("→", _GRAY)

    @staticmethod
    def _find_cheapest_price(
        route_summaries: list[tuple[RouteConfig, RouteSummary]],
    ) -> str:
        """Extract cheapest price across all routes for subject."""
        if not route_summaries:
            return "N/A"
        cheapest = min(
            summary.min_price for _, summary in route_summaries
        )
        return f"{cheapest:.2f}"


# ------------------------------------------------------------------
# Module-level helpers (keep class methods short)
# ------------------------------------------------------------------


def _format_dod(
    dod: tuple[Decimal, Decimal] | None,
) -> str:
    """Format day-over-day change as HTML."""
    if dod is None:
        return f'<span style="color: {_GRAY};">N/A</span>'
    abs_change, pct_change = dod
    if abs_change > 0:
        arrow, color = "↑", _RED
    elif abs_change < 0:
        arrow, color = "↓", _GREEN
    else:
        arrow, color = "→", _GRAY
    return (
        f'<span style="color: {color}; font-weight: bold;">'
        f"{arrow} ${abs_change:+.2f} ({pct_change:+.2f}%)</span>"
    )


def _table_rows(
    pairs: list[tuple[str, str]],
) -> str:
    """Build summary table rows from label/value pairs."""
    rows = []
    for i, (label, value) in enumerate(pairs):
        bg = ' style="background-color: #f8f9fa;"' if i % 2 == 0 else ""
        rows.append(
            f"<tr{bg}>"
            f'<td style="{_TD_BOLD}; width: 40%;">{label}</td>'
            f'<td style="{_TD}">{value}</td>'
            f"</tr>"
        )
    return "".join(rows)


def _wrap_email(timestamp: str, body: str) -> str:
    """Wrap route sections in the full email HTML shell."""
    container = (
        "max-width: 700px; margin: 0 auto; "
        "background-color: #fff; border-radius: 8px; "
        "overflow: hidden; "
        "box-shadow: 0 2px 4px rgba(0,0,0,0.1)"
    )
    header_style = (
        f"background-color: {_BLUE}; color: #fff; "
        "padding: 20px 30px"
    )
    footer_style = (
        "background-color: #f8f9fa; padding: 15px 30px; "
        f"text-align: center; font-size: 12px; color: {_GRAY}"
    )
    return (
        "<!DOCTYPE html><html><head>"
        '<meta charset="utf-8"></head>'
        '<body style="font-family: Arial, sans-serif; '
        'background-color: #f4f4f4; margin: 0; padding: 20px;">'
        f'<div style="{container}">'
        f'<div style="{header_style}">'
        '<h1 style="margin: 0; font-size: 22px;">'
        "✈️ CheapTravelFinder — Daily Price Report</h1>"
        '<p style="margin: 5px 0 0 0; font-size: 14px; '
        f'opacity: 0.9;">Scraped at: {timestamp}</p></div>'
        f'<div style="padding: 20px 30px;">{body}</div>'
        f'<div style="{footer_style}">'
        "CheapTravelFinder v0.2.0 — Automated flight price tracking"
        "</div></div></body></html>"
    )
