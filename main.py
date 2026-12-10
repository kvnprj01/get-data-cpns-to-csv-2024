#!/usr/bin/env python3
"""Export current SSCASN formation data to CSV."""

import argparse
import csv
import datetime as dt
import os
import time
from typing import Any, Dict, Iterable, List, Optional

import requests


DEFAULT_API_HOST = "https://api-rekrutmen.bkn.go.id/portal/api"
DEFAULT_YEAR = dt.date.today().year
REQUEST_TIMEOUT = 180
MAX_RETRIES = 3
USER_AGENT = "get-data-cpns-to-csv/2026"


class SscasnError(RuntimeError):
    """Raised when SSCASN returns an unexpected response."""


def request_json(
    session: requests.Session,
    url: str,
    api_host: str,
) -> Dict[str, Any]:
    """Request JSON using the same browser-origin headers as the SSCASN portal."""
    headers = {
        "Accept": "application/json, text/plain, */*",
        "Origin": "https://sscasn.bkn.go.id",
        "Referer": "https://sscasn.bkn.go.id/daftar-formasi/",
        "User-Agent": USER_AGENT,
    }
    last_error: Optional[Exception] = None
    for attempt in range(MAX_RETRIES):
        try:
            response = session.get(
                url,
                headers=headers,
                timeout=REQUEST_TIMEOUT,
            )
            response.raise_for_status()
            payload = response.json()
            if not isinstance(payload, dict) or payload.get("error") is not False:
                message = payload.get("message", "Respons API tidak berhasil")
                raise SscasnError(f"{message}: {url}")
            return payload
        except (requests.RequestException, ValueError, SscasnError) as error:
            last_error = error
            if attempt < MAX_RETRIES - 1:
                time.sleep(2 ** attempt)
    raise SscasnError(f"Gagal mengambil {url}: {last_error}") from last_error


def fetch_events(session: requests.Session, api_host: str) -> List[Dict[str, Any]]:
    payload = request_json(session, f"{api_host.rstrip('/')}/event", api_host)
    events = payload.get("data") or []
    if not isinstance(events, list):
        raise SscasnError("Field data pada endpoint event bukan array")
    return [event for event in events if isinstance(event, dict)]


def select_event(
    events: Iterable[Dict[str, Any]],
    year: int,
    event_id: Optional[str],
    event_name: Optional[str],
) -> Dict[str, Any]:
    events = list(events)
    if event_id:
        selected = next((event for event in events if event.get("event_id") == event_id), None)
    elif event_name:
        selected = next((event for event in events if event.get("nama_event") == event_name), None)
    else:
        expected = f"{year}"
        selected = next(
            (
                event
                for event in events
                if expected in str(event.get("nama_event", ""))
                and "nasional" in str(event.get("nama_event", "")).lower()
            ),
            None,
        )
        if selected is None:
            selected = next(
                (event for event in events if expected in str(event.get("nama_event", ""))),
                None,
            )

    if selected is None:
        available = ", ".join(str(event.get("nama_event", "")) for event in events)
        raise SscasnError(
            "Event tidak ditemukan. Gunakan --event-id atau --event-name. "
            f"Event tersedia: {available}"
        )
    return selected


def fetch_formations(
    session: requests.Session,
    event_id: str,
    api_host: str,
) -> List[Dict[str, Any]]:
    payload = request_json(
        session,
        f"{api_host.rstrip('/')}/spf/{event_id}",
        api_host,
    )
    rows = payload.get("data") or []
    if not isinstance(rows, list):
        raise SscasnError("Field data pada endpoint spf bukan array")
    return [row for row in rows if isinstance(row, dict)]


def filter_formations(
    rows: Iterable[Dict[str, Any]],
    jenis_pengadaan: Optional[str],
    pendidikan: Optional[List[str]],
    lokasi: Optional[str],
) -> Iterable[Dict[str, Any]]:
    seen = set()
    for row in rows:
        formasi_id = row.get("id")
        if formasi_id and formasi_id in seen:
            continue
        if formasi_id:
            seen.add(formasi_id)

        if jenis_pengadaan and str(row.get("jenis_pengadaan", "")).casefold() != jenis_pengadaan.casefold():
            continue
        if pendidikan:
            education_text = str(row.get("nama_pendidikan", "")).casefold()
            if not any(value.casefold() in education_text for value in pendidikan):
                continue
        if lokasi and lokasi.casefold() not in str(row.get("lokasi_formasi", "")).casefold():
            continue
        yield row


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Ekspor formasi SSCASN terbaru ke CSV."
    )
    parser.add_argument(
        "--year",
        type=int,
        default=int(os.getenv("SSCASN_YEAR", DEFAULT_YEAR)),
        help="Tahun event yang dicari (default: tahun berjalan).",
    )
    parser.add_argument("--event-id", help="ID event SSCASN tertentu.")
    parser.add_argument("--event-name", help="Nama event SSCASN yang dicari secara persis.")
    parser.add_argument(
        "--list-events",
        action="store_true",
        help="Tampilkan event yang tersedia lalu berhenti.",
    )
    parser.add_argument(
        "--jenis-pengadaan",
        default=os.getenv("SSCASN_JENIS_PENGADAAN", "CPNS"),
        help="Filter jenis pengadaan; default CPNS. Kosongkan untuk semua.",
    )
    parser.add_argument(
        "--pendidikan",
        action="append",
        help="Filter teks pendidikan; dapat diulang.",
    )
    parser.add_argument("--lokasi", help="Filter teks lokasi formasi.")
    parser.add_argument(
        "--api-host",
        default=os.getenv("SSCASN_API_HOST", DEFAULT_API_HOST),
        help="Base URL API SSCASN.",
    )
    parser.add_argument("--output", help="Nama file CSV keluaran.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    with requests.Session() as session:
        events = fetch_events(session, args.api_host)
        if args.list_events:
            for event in events:
                print(f"{event.get('event_id')}\t{event.get('nama_event')}")
            return 0

        event = select_event(events, args.year, args.event_id, args.event_name)
        event_id = event.get("event_id")
        if not event_id:
            raise SscasnError("Event terpilih tidak memiliki event_id.")

        rows = filter_formations(
            fetch_formations(session, event_id, args.api_host),
            args.jenis_pengadaan or None,
            args.pendidikan,
            args.lokasi,
        )

        output = args.output or f"data-{args.year}-{int(time.time())}.csv"
        columns = [
            "Tahun Seleksi",
            "Event",
            "ID Formasi",
            "ID Rekrutmen",
            "Nama Instansi",
            "Jenis Pengadaan",
            "Jenis Formasi",
            "Kode Jabatan",
            "Jabatan",
            "Kelompok Pendidikan",
            "Nama Pendidikan",
            "Lokasi Formasi",
            "Jumlah Kebutuhan",
            "Usia Min",
            "Usia Max",
            "Penghasilan Min",
            "Penghasilan Max",
            "Link",
        ]

        count = 0
        with open(output, "w", newline="", encoding="utf-8-sig") as csv_file:
            writer = csv.DictWriter(csv_file, fieldnames=columns)
            writer.writeheader()
            for row in rows:
                formasi_id = row.get("id", "")
                writer.writerow(
                    {
                        "Tahun Seleksi": args.year,
                        "Event": event.get("nama_event", ""),
                        "ID Formasi": formasi_id,
                        "ID Rekrutmen": row.get("rekrutmen_id", ""),
                        "Nama Instansi": row.get("instansi", ""),
                        "Jenis Pengadaan": row.get("jenis_pengadaan", ""),
                        "Jenis Formasi": row.get("jenis_formasi", ""),
                        "Kode Jabatan": row.get("jabatan_kode", ""),
                        "Jabatan": row.get("nama_jabatan", ""),
                        "Kelompok Pendidikan": row.get("group_pendidikan", ""),
                        "Nama Pendidikan": row.get("nama_pendidikan", ""),
                        "Lokasi Formasi": row.get("lokasi_formasi", ""),
                        "Jumlah Kebutuhan": row.get("jumlah", ""),
                        "Usia Min": row.get("usia_min", ""),
                        "Usia Max": row.get("usia_max", ""),
                        "Penghasilan Min": row.get("penghasilan_min", ""),
                        "Penghasilan Max": row.get("penghasilan_max", ""),
                        "Link": f"https://sscasn.bkn.go.id/detailformasi/{formasi_id}",
                    }
                )
                count += 1

    print(f"Event: {event.get('nama_event')}")
    print(f"Selesai: {count} formasi ditulis ke {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
