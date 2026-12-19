"""One-off repair: put back the monthly totals the derive-the-month write path
left behind.

NOT RUN AUTOMATICALLY. A person runs this once, deliberately, after the fix to
`io_shop.purchase_ledger` is deployed - otherwise new writes reopen the gap.

What it does: reads a JSON export of accounts, picks out the ones
`reconcile_monthly_totals` reports as disagreeing, and for exactly those sets
`total_this_month_cents` to the sum of the account's `in_current_month`
purchase prices. No other field is touched, and an account not reported is
written back unchanged.

The export must be taken in the same calendar month its `in_current_month`
flags describe; a month that has rolled over makes those flags, and therefore
the corrected figure, describe a different month.

By default it is a dry run and only prints what it would change. Pass
`--write OUT` to write the corrected export to OUT; loading that back into the
shop's store is a separate, manual step.

Input format: a JSON list of objects with `shopper_id`, `total_cents`,
`total_this_month_cents` and `purchases`, each purchase carrying at least
`price_cents` and `in_current_month` (other Purchase fields are passed through;
`recorded_at` as an ISO-8601 string or null).

Usage:
    python scripts/repair_monthly_totals.py accounts.json
    python scripts/repair_monthly_totals.py accounts.json --write repaired.json
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, replace
from datetime import datetime
from typing import Any

from io_shop.accounts import Account, Purchase
from io_shop.spend_reconciliation import reconcile_monthly_totals


def _purchase_from(raw: dict[str, Any]) -> Purchase:
    fields = dict(raw)
    recorded_at = fields.get("recorded_at")
    fields["recorded_at"] = (
        datetime.fromisoformat(recorded_at) if recorded_at else None
    )
    return Purchase(**fields)


def _account_from(raw: dict[str, Any]) -> Account:
    return Account(
        shopper_id=raw["shopper_id"],
        purchases=tuple(_purchase_from(p) for p in raw["purchases"]),
        total_cents=raw["total_cents"],
        total_this_month_cents=raw["total_this_month_cents"],
    )


def _account_to(account: Account) -> dict[str, Any]:
    raw = asdict(account)
    for purchase in raw["purchases"]:
        if purchase["recorded_at"] is not None:
            purchase["recorded_at"] = purchase["recorded_at"].isoformat()
    return raw


def _bought_this_month(account: Account) -> int:
    return sum(p.price_cents for p in account.purchases if p.in_current_month)


def repaired(accounts: list[Account]) -> tuple[list[Account], list[tuple[str, int, int]]]:
    """The accounts with every disagreeing monthly total corrected, and what
    changed as (shopper_id, stored, corrected)."""
    finding = reconcile_monthly_totals(accounts)
    wrong = {d.shopper_id for d in finding.accounts_that_disagree}
    changes: list[tuple[str, int, int]] = []
    out: list[Account] = []

    for account in accounts:
        if account.shopper_id in wrong:
            corrected = _bought_this_month(account)
            changes.append(
                (account.shopper_id, account.total_this_month_cents, corrected)
            )
            account = replace(account, total_this_month_cents=corrected)
        out.append(account)

    return out, changes


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("export", help="JSON export of accounts to read")
    parser.add_argument("--write", metavar="OUT",
                        help="write corrected accounts here (omit for a dry run)")
    args = parser.parse_args(argv)

    with open(args.export, encoding="utf-8") as handle:
        accounts = [_account_from(raw) for raw in json.load(handle)]

    fixed, changes = repaired(accounts)

    for shopper_id, stored, corrected in changes:
        print(f"{shopper_id}: stored {stored} -> corrected {corrected}")
    print(f"{len(changes)} of {len(accounts)} accounts need repair")

    if args.write:
        with open(args.write, "w", encoding="utf-8") as handle:
            json.dump([_account_to(a) for a in fixed], handle, indent=2)
        print(f"corrected export written to {args.write}")
    else:
        print("dry run: nothing written (pass --write OUT to write)")

    if not reconcile_monthly_totals(fixed).anything_disagrees:
        return 0

    print("some accounts still disagree after repair", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
