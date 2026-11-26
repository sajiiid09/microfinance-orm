"""Check production settings and the externally supplied release attestations."""

import argparse
import json
import os
from datetime import date
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from dotenv import load_dotenv

REQUIRED = {
    "legacy_finance",
    "regulatory_formats",
    "live_integrations",
    "hosted_restore",
    "access_review",
    "cutover_and_obligations",
    "institution_approval",
}


def verify(document, environment):
    failures = []
    issuer = urlsplit(environment.get("MF_ORM_AUTH_ISSUER", ""))
    database = urlsplit(environment.get("MF_ORM_DATABASE_URL", ""))
    local = {"localhost", "127.0.0.1", "::1", None}
    if issuer.scheme != "https" or issuer.hostname in local or issuer.path.rstrip("/") != "/auth/v1":
        failures.append("Hosted HTTPS Auth issuer ending in /auth/v1 is required.")
    if (database.scheme not in {"postgres", "postgresql"} or database.hostname in local
            or parse_qs(database.query).get("sslmode") != ["verify-full"]):
        failures.append("Hosted Postgres with sslmode=verify-full is required.")
    if environment.get("MF_ORM_LOCAL_JWT_SECRET") or environment.get("MF_ORM_SIMULATION_ENABLED") not in {None, "", "0"}:
        failures.append("Disable local signing and simulations for production.")
    entries = document.get("checks") if isinstance(document, dict) else None
    if not isinstance(entries, dict):
        entries = {}
    for key in sorted(REQUIRED):
        item = entries.get(key)
        if not isinstance(item, dict) or item.get("status") != "approved" or not all(
            isinstance(item.get(field), str) and item[field].strip() for field in ("reviewer", "evidence", "date")
        ):
            failures.append(f"{key}: approval, reviewer, date and evidence reference required.")
            continue
        try:
            if date.fromisoformat(item["date"]) > date.today():
                raise ValueError()
        except ValueError:
            failures.append(f"{key}: provide a valid approval date through today.")
    return failures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--env-file", type=Path)
    args = parser.parse_args()
    if args.env_file:
        load_dotenv(args.env_file, override=True)
    try:
        document = json.loads(args.evidence.read_text())
    except (OSError, ValueError):
        raise SystemExit("Release blocked. Supply a readable production evidence JSON file.") from None
    failures = verify(document, os.environ)
    if failures:
        raise SystemExit("Release blocked.\n" + "\n".join(f"- {failure}" for failure in failures))
    print("Production release checklist and environment shape passed. Validate the supplied attestations before deployment.")


if __name__ == "__main__":
    main()
