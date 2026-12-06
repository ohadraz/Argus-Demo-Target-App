"""One-off repair: put stored monthly totals back in line with their purchases.

While `monthly-spend-feature` was on, purchases written through
`record_purchase_deriving_the_month` did not move `total_this_month_cents`, so
the stored monthly totals of shoppers in that cohort fell behind their
purchases. The write path is fixed; this script repairs what was already
written.

NOT RUN AUTOMATICALLY. A person has to run it, deliberately, against an export
of the accounts, and load the output back into the store themselves.

What it does:
  * reads accounts from a JSON-lines export (one account per line, with
    `shopper_id`, `total_cents`, `total_this_month_cents` and `purchases`, each
    purchase carrying at least `price_cents` and `in_current_month`);
  * passes them to `reconcile_monthly_totals` to select the disagreeing ones;
  * sets `total_this_month_cents` on those accounts - and only those - to the
    sum of `price_cents` over purchases with `in_current_month` true.
    Purchases and `total_cents` are not touched.

It is a dry run unless `--write` is given, and it prints every change it would
make. The correction is made against the purchases' current
`in_current_month` values, so run it before the month rolls over again.

Usage:
    python scripts/repair_monthly_totals.py accounts.jsonl
    python scripts/repair_monthly_totals.py accounts.jsonl --write repaired.jsonl
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Iterable
from dataclasses import replace
from datetime import datetime

from io_shop.accounts import Account, Purchase
from io_shop.spend_reconciliation import reconcile_monthly_totals


def what_the_month_comes_to(account: Account) -> int:
    return sum(
        purchase.price_cents
        for purchase in account.purchases
        if purchase.in_current_month
    )


def repaired(accounts: Iterable[Account]) -> tuple[list[Account], list[tuple[str, int, int]]]:
    """Every account, with disagreeing monthly totals corrected, and the changes."""
    accounts = list(accounts)
    disagreeing = {
        found.shopper_id
        for found in reconcile_monthly_totals(accounts).accounts_that_disagree
    }
    out: list[Account] = []
    changes: list[tuple[str, int, int]] = []

    for account in accounts:
        if account.shopper_id in disagreeing:
            corrected = what_the_month_comes_to(account)
            changes.append(
                (account.shopper_id, account.total_this_month_cents, corrected)
            )
            account = replace(account, total_this_month_cents=corrected)

        out.append(account)

    return out, changes


def _purchase_from(raw: dict) -> Purchase:
    recorded_at = raw.get("recorded_at")

    return Purchase(
        price_cents=int(raw["price_cents"]),
        in_current_month=bool(raw["in_current_month"]),
        category=raw.get("category", "General"),
        refunded_cents=int(raw.get("refunded_cents", 0)),
        delivery_cents=int(raw.get("delivery_cents", 0)),
        discount_cents=int(raw.get("discount_cents", 0)),
        instalments_remaining=int(raw.get("instalments_remaining", 0)),
        recorded_at=datetime.fromisoformat(recorded_at) if recorded_at else None,
    )


def _account_from(raw: dict) -> Account:
    return Account(
        shopper_id=raw["shopper_id"],
        purchases=tuple(_purchase_from(p) for p in raw["purchases"]),
        total_cents=int(raw["total_cents"]),
        total_this_month_cents=int(raw["total_this_month_cents"]),
    )


def _purchase_to(purchase: Purchase) -> dict:
    return {
        "price_cents": purchase.price_cents,
        "in_current_month": purchase.in_current_month,
        "category": purchase.category,
        "refunded_cents": purchase.refunded_cents,
        "delivery_cents": purchase.delivery_cents,
        "discount_cents": purchase.discount_cents,
        "instalments_remaining": purchase.instalments_remaining,
        "recorded_at": (
            purchase.recorded_at.isoformat() if purchase.recorded_at else None
        ),
    }


def _account_to(account: Account) -> dict:
    return {
        "shopper_id": account.shopper_id,
        "total_cents": account.total_cents,
        "total_this_month_cents": account.total_this_month_cents,
        "purchases": [_purchase_to(p) for p in account.purchases],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("accounts", help="JSON-lines export of accounts")
    parser.add_argument(
        "--write",
        metavar="OUTPUT",
        help="write the corrected accounts here; without it, nothing is written",
    )
    args = parser.parse_args(argv)

    with open(args.accounts, encoding="utf-8") as source:
        accounts = [_account_from(json.loads(line)) for line in source if line.strip()]

    corrected, changes = repaired(accounts)

    for shopper_id, was, now in changes:
        print(f"{shopper_id}: total_this_month_cents {was} -> {now}")

    print(f"{len(changes)} of {len(accounts)} accounts need their monthly total corrected")

    if args.write:
        with open(args.write, "w", encoding="utf-8") as target:
            for account in corrected:
                target.write(json.dumps(_account_to(account)) + "\n")
        print(f"corrected accounts written to {args.write}")
    else:
        print("dry run: nothing written (pass --write OUTPUT to write)")

    return 0


if __name__ == "__main__":
    sys.exit(main())
