"""One-off repair: monthly totals left behind by the 2026-12-12 deploy.

Per the incident investigation, revision
26f1d7e2c82ce2abff8f9b6424dc226f4f37fed2, deployed at 2026-12-12T11:38:52Z,
recorded purchases without moving the account's `total_this_month_cents`.

This script has NOT been run. A person has to run it against the shop's account
data, read the dry-run report first, and only then run it with --apply.

Input: JSON lines, one account per line, shaped as
    {"shopper_id": ..., "total_cents": ..., "total_this_month_cents": ...,
     "purchases": [{"price_cents": ..., "in_current_month": ...,
                    "recorded_at": "<ISO-8601 or null>", ...}, ...]}
Output (with --apply): the same shape, with the repaired accounts' month total
set to the sum of their purchases flagged in_current_month. Getting the accounts
out of the shop's store into this form, and the output back into it, is for
whoever runs this.

Only accounts that fit this fault are rewritten: a positive reported gap whose
oldest affected purchase is at or after the deploy. Every other disagreement is
printed and left unchanged for a person to look at.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, fields, replace
from datetime import UTC, datetime

from io_shop.accounts import Account, Purchase
from io_shop.spend_reconciliation import reconcile_monthly_totals

DEPLOYED_AT = datetime(2026, 12, 12, 11, 38, 52, tzinfo=UTC)

_PURCHASE_FIELDS = {field.name for field in fields(Purchase)}


def _purchase_from(raw: dict) -> Purchase:
    values = {key: value for key, value in raw.items() if key in _PURCHASE_FIELDS}
    recorded_at = values.get("recorded_at")
    if isinstance(recorded_at, str):
        values["recorded_at"] = datetime.fromisoformat(recorded_at)
    return Purchase(**values)


def _account_from(raw: dict) -> Account:
    return Account(
        shopper_id=raw["shopper_id"],
        purchases=tuple(_purchase_from(purchase) for purchase in raw["purchases"]),
        total_cents=raw["total_cents"],
        total_this_month_cents=raw["total_this_month_cents"],
    )


def _account_to(account: Account) -> dict:
    raw = asdict(account)
    for purchase in raw["purchases"]:
        if purchase["recorded_at"] is not None:
            purchase["recorded_at"] = purchase["recorded_at"].isoformat()
    return raw


def _bought_this_month(account: Account) -> int:
    return sum(
        purchase.price_cents
        for purchase in account.purchases
        if purchase.in_current_month
    )


def plan_repairs(accounts: list[Account]) -> tuple[list[Account], list[str]]:
    """The accounts as they should be stored, and what was left for a person."""
    finding = reconcile_monthly_totals(accounts)
    repairable: set[str] = set()
    left_alone: list[str] = []

    for disagreeing in finding.accounts_that_disagree:
        began = disagreeing.oldest_affected_purchase_at
        if (
            disagreeing.gap_cents > 0
            and began is not None
            and began >= DEPLOYED_AT
        ):
            repairable.add(disagreeing.shopper_id)
        else:
            left_alone.append(
                f"{disagreeing.shopper_id}: gap {disagreeing.gap_cents} cents, "
                f"began {began.isoformat() if began else 'undated'} - not repaired"
            )

    repaired = [
        replace(account, total_this_month_cents=_bought_this_month(account))
        if account.shopper_id in repairable
        else account
        for account in accounts
    ]

    print(
        f"checked {finding.accounts_checked}, disagreeing "
        f"{len(finding.accounts_that_disagree)}, repairable {len(repairable)}, "
        f"left for a person {len(left_alone)}",
        file=sys.stderr,
    )
    for shopper_id in sorted(repairable):
        print(f"would repair {shopper_id}", file=sys.stderr)
    for line in left_alone:
        print(line, file=sys.stderr)

    return repaired, left_alone


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("accounts", help="JSON lines file of accounts to check")
    parser.add_argument("--output", help="where to write repaired accounts")
    parser.add_argument(
        "--apply",
        action="store_true",
        help="write the repaired accounts; without this, only report",
    )
    arguments = parser.parse_args()

    with open(arguments.accounts, encoding="utf-8") as source:
        accounts = [_account_from(json.loads(line)) for line in source if line.strip()]

    repaired, _ = plan_repairs(accounts)

    if not arguments.apply:
        print("dry run: nothing written", file=sys.stderr)
        return 0

    if not arguments.output:
        parser.error("--apply needs --output")

    with open(arguments.output, "w", encoding="utf-8") as target:
        for account in repaired:
            target.write(json.dumps(_account_to(account)) + "\n")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
