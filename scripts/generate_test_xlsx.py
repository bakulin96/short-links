# scripts/generate_test_xlsx.py
from __future__ import annotations

import argparse
import json
import random
import string
from io import BytesIO
from pathlib import Path
from typing import Any

from openpyxl import Workbook


URL_HOSTS = [
    "example.com",
    "google.com",
    "github.com",
    "docs.python.org",
    "djangoproject.com",
]


def _rand_code(n: int = 8) -> str:
    alphabet = string.ascii_lowercase + string.digits
    return "".join(random.choice(alphabet) for _ in range(n))


def _make_url(i: int) -> str:
    host = random.choice(URL_HOSTS)
    return f"https://{host}/test/{i}-{_rand_code(6)}"


def _make_payload(i: int) -> dict[str, Any]:
    return {
        "client_id": str(1000 + (i % 50)),
        "campaign": f"cmp_{i % 7}",
        "source": "generated",
    }


def build_xlsx(
    rows: int,
    with_header: bool,
    with_payload: bool,
    invalid_rate: float,
) -> bytes:
    # write_only быстрее на больших файлах
    wb = Workbook(write_only=True)
    ws = wb.create_sheet("urls")

    if with_header:
        if with_payload:
            ws.append(["url", "payload"])
        else:
            ws.append(["url"])

    for i in range(1, rows + 1):
        is_invalid = random.random() < invalid_rate

        if is_invalid:
            # Несколько вариантов "битых" строк
            bad_kind = random.choice(["empty", "not_url", "broken_json"])
            if bad_kind == "empty":
                url = ""
                payload = "{}"
            elif bad_kind == "not_url":
                url = f"not-a-url-{_rand_code(5)}"
                payload = "{}"
            else:  # broken_json
                url = _make_url(i)
                payload = '{"oops":'  # намеренно сломанный JSON
        else:
            url = _make_url(i)
            payload = json.dumps(_make_payload(i), ensure_ascii=False)

        if with_payload:
            ws.append([url, payload])
        else:
            ws.append([url])

    bio = BytesIO()
    wb.save(bio)
    return bio.getvalue()


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate .xlsx for ImportBatch testing")
    parser.add_argument("--rows", type=int, default=100, help="Number of data rows")
    parser.add_argument("--out", type=str, default="test.xlsx", help="Output xlsx path")
    parser.add_argument("--no-header", action="store_true", help="Do not write header row")
    parser.add_argument("--with-payload", action="store_true", help="Add payload column with JSON")
    parser.add_argument(
        "--invalid-rate",
        type=float,
        default=0.0,
        help="Share of invalid rows (0..1), e.g. 0.02 = 2%",
    )
    args = parser.parse_args()

    data = build_xlsx(
        rows=args.rows,
        with_header=not args.no_header,
        with_payload=args.with_payload,
        invalid_rate=max(0.0, min(1.0, args.invalid_rate)),
    )

    out_path = Path(args.out).resolve()
    out_path.write_bytes(data)
    print(f"Saved: {out_path} ({len(data)} bytes)")


if __name__ == "__main__":
    main()
