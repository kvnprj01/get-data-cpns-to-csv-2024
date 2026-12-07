#!/usr/bin/env python3
"""Export SSCASN formation data to CSV.

The SSCASN public API is versioned by selection year.  Use --year when the
current selection year is not the current calendar year.
"""

import argparse
import csv
import datetime as dt
import os
import time
from typing import Dict, Iterable, List, Optional
from urllib.parse import urlencode

import requests


DEFAULT_API_HOST = "https://api-sscasn.bkn.go.id"
DEFAULT_EDUCATION_CODE = "5191063"
DEFAULT_PROCUREMENT_CODE = "2"
PAGE_SIZE = 10
REQUEST_TIMEOUT = 30
MAX_RETRIES = 3


class SscasnError(RuntimeError):
    """Raised when SSCASN returns an unexpected response."""


def get_page(
    session: requests.Session,
    year: int,
    education_code: str,
    procurement_code: str,
    offset: int,
    api_host: str,
) -> Dict:
    """Fetch one page from the year-specific SSCASN endpoint."""
    url = f"{api_host.rstrip('/')}/{year}/portal/spf"
    params = {
        "kode_ref_pend": education_code,
        "pengadaan_kd": procurement_code,
        "offset": offset,
    }
    headers = {
        "Accept": "application/json",
        "Origin": "https://sscasn.bkn.go.id",
        "Referer": "https://sscasn.bkn.go.id/",
        "User-Agent": "get-data-cpns-to-csv/2026",
    }

    last_error: Optional[Exception] = None
    for attempt in range(MAX_RETRIES):
        try:
            response = session.get(
                url,
                params=params,
                headers=headers,
                timeout=REQUEST_TIMEOUT,
            )
            response.raise_for_status()
            payload = response.json()
            if not isinstance(payload, dict) or "data" not in payload:
                raise SscasnError(f"Format respons tidak dikenali: {url}")
            return payload
        except (requests.RequestException, ValueError, SscasnError) as error:
            last_error = error
            if attempt < MAX_RETRIES - 1:
                time.sleep(2 ** attempt)

    raise SscasnError(f"Gagal mengambil {url}: {last_error}") from last_error


def extract_items(payload: Dict) -> List[Dict]:
    data = payload.get("data") or {}
    items = data.get("data") or []
    if not isinstance(items, list):
        raise SscasnError("Field data.data bukan array")
    return [item for item in items if isinstance(item, dict)]


def extract_total(payload: Dict) -> Optional[int]:
    meta = (payload.get("data") or {}).get("meta") or {}
    try:
        return int(meta["total"])
    except (KeyError, TypeError, ValueError):
        return None


def iter_formations(
    session: requests.Session,
    year: int,
    education_codes: Iterable[str],
    procurement_code: str,
    api_host: str,
) -> Iterable[Dict]:
    """Yield formations while tolerating missing/changed total metadata."""
    seen = set()
    for education_code in education_codes:
        offset = 0
        total: Optional[int] = None
        while total is None or offset < total:
            payload = get_page(
                session, year, education_code, procurement_code, offset, api_host
            )
            items = extract_items(payload)
            if total is None:
                total = extract_total(payload)
            if not items:
                break

            for item in items:
                formasi_id = item.get("formasi_id")
                key = formasi_id or (
                    item.get("ins_nm"),
                    item.get("jabatan_nm"),
                    item.get("lokasi_nm"),
                )
                if key in seen:
                    continue
                seen.add(key)
                yield item

            offset += len(items)
            if len(items) < PAGE_SIZE:
                break


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Ekspor formasi CPNS/SSCASN ke CSV."
    )
    parser.add_argument(
        "--year",
        type=int,
        default=int(os.getenv("SSCASN_YEAR", dt.date.today().year)),
        help="Tahun endpoint SSCASN (default: tahun berjalan).",
    )
    parser.add_argument(
        "--education-code",
        action="append",
        dest="education_codes",
        help="Kode pendidikan; dapat diulang untuk beberapa kode.",
    )
    parser.add_argument(
        "--procurement-code",
        default=os.getenv("SSCASN_PROCUREMENT_CODE", DEFAULT_PROCUREMENT_CODE),
        help="Kode pengadaan (default CPNS: 2).",
    )
    parser.add_argument(
        "--api-host",
        default=os.getenv("SSCASN_API_HOST", DEFAULT_API_HOST),
        help="Host API SSCASN.",
    )
    parser.add_argument(
        "--output",
        help="Nama file CSV keluaran.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    education_codes = args.education_codes or [
        code.strip()
        for code in os.getenv(
            "SSCASN_EDUCATION_CODES", DEFAULT_EDUCATION_CODE
        ).split(",")
        if code.strip()
    ]
    if not education_codes:
        raise SystemExit("Minimal satu --education-code harus diberikan.")

    output = args.output or f"data-{args.year}-{int(time.time())}.csv"
    columns = [
        "Tahun Seleksi",
        "ID Formasi",
        "Nama Instansi",
        "Jenis Pengadaan",
        "Formasi",
        "Jabatan",
        "Unit Kerja",
        "Jumlah Kebutuhan",
        "Gaji Min",
        "Gaji Max",
        "Link",
    ]

    count = 0
    with requests.Session() as session, open(
        output, "w", newline="", encoding="utf-8-sig"
    ) as csv_file:
        writer = csv.writer(csv_file)
        writer.writerow(columns)
        for item in iter_formations(
            session,
            args.year,
            education_codes,
            args.procurement_code,
            args.api_host,
        ):
            formasi_id = item.get("formasi_id", "")
            writer.writerow(
                [
                    args.year,
                    formasi_id,
                    item.get("ins_nm", ""),
                    item.get("jp_nama", ""),
                    f"{item.get('formasi_nm', '')}".strip(),
                    item.get("jabatan_nm", ""),
                    item.get("lokasi_nm", ""),
                    item.get("jumlah_formasi", ""),
                    item.get("gaji_min", ""),
                    item.get("gaji_max", ""),
                    f"https://sscasn.bkn.go.id/detailformasi/{formasi_id}",
                ]
            )
            count += 1

    print(f"Selesai: {count} formasi ditulis ke {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
