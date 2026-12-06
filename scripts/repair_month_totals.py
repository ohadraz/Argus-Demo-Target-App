"""One-off repair: put back the monthly totals that stopped keeping up.

NOT RUN. A person has to run this, deliberately, against an export of the
accounts - it rewrites stored totals, which is irreversible.

After revision 26f1d7e2c82ce2abff8f9b6424dc226f4f37fed2 was deployed
(2026-11-29T09:45:52Z), purchases were written without `total_this_month_cents`
being moved, so the stored figure fell behind what the purchases add up to.
This reads accounts, finds those that disagree using
`io_shop.spend_reconciliation.reconcile_monthly_totals`, and for those whose
total is *low* - the direction this fault produces - sets it to the sum of this
month's purchases.

A total that is *high* is not this fault and is not touched: such accounts are
listed for a person to look at.

It must be run before the month rolls over: `in_current_month` is relative to
the month being counted, so a run after the rollover would rebuild a different
month's figure.

Input: JSON lines, one account per line, shaped like `io_shop.accounts.Account`
(`shopper_id`, `purchases`, `total_cents`, `total_this_month_cents`), each
purchase shaped like `Purchase` with `recorded_at` as an ISO-8601 string or null.

Usage:
    python scripts/repair_month_totals.py accounts.jsonl            # report only
    python scripts/repair_month_totals.py accounts.jsonl --write out.jsonl

The output holds every input account, corrected where corrected; loading it back
into the shop's store is a separate, deliberate step.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, replace
from datetime import datetime

from io_shop.accounts import Account, Purchase
from io_shop.spend_reconciliation import reconcile_monthly_totals


def _purchase_from(raw: dict) -> Purchase:
    raw = dict(raw)
    recorded_at = raw.get("recorded_at")
    raw["recorded_at"] = (
        datetime.fromisoformat(recorded_at) if recorded_at is not None else None
    )
    return Purchase(**raw)


def _account_from(raw: dict) -> Account:
    return Account(
        shopper_id=raw["shopper_id"],
        purchases=tuple(_purchase_from(p) for p in raw["purchases"]),
        total_cents=raw["total_cents"],
        total_this_month_cents=raw["total_this_month_cents"],
    )


def _account_to(account: Account) -> dict:
    raw = asdict(account)
    raw["purchases"] = [
        {
            **purchase,
            "recorded_at": (
                purchase["recorded_at"].isoformat()
                if purchase["recorded_at"] is not None
                else None
            ),
        }
        for purchase in raw["purchases"]
    ]
    return raw


def _bought_this_month(account: Account) -> int:
    return sum(p.price_cents for p in account.purchases if p.in_current_month)


def plan_repairs(accounts: list[Account]) -> tuple[dict[str, Account], list[str]]:
    """Corrected accounts by shopper, and shoppers left alone for a person."""
    finding = reconcile_monthly_totals(accounts)
    by_shopper = {account.shopper_id: account for account in accounts}

    repaired: dict[str, Account] = {}
    left_alone: list[str] = []

    for disagreeing in finding.accounts_that_disagree:
        account = by_shopper[disagreeing.shopper_id]
        if disagreeing.gap_cents > 0:
            repaired[account.shopper_id] = replace(
                account, total_this_month_cents=_bought_this_month(account)
            )
        else:
            left_alone.append(account.shopper_id)

    return repaired, left_alone


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("accounts", help="JSON-lines export of accounts")
    parser.add_argument("--write", metavar="OUTPUT",
                        help="write corrected accounts here; omit for a dry run")
    args = parser.parse_args(argv)

    with open(args.accounts, encoding="utf-8") as handle:
        accounts = [_account_from(json.loads(line)) for line in handle if line.strip()]

    repaired, left_alone = plan_repairs(accounts)

    for shopper_id, account in repaired.items():
        before = next(a for a in accounts if a.shopper_id == shopper_id)
        print(f"repair {shopper_id}: total_this_month_cents "
              f"{before.total_this_month_cents} -> {account.total_this_month_cents}")
    for shopper_id in left_alone:
        print(f"left alone {shopper_id}: stored month total is higher than its "
              f"purchases - not this fault, needs a person", file=sys.stderr)

    print(f"{len(accounts)} checked, {len(repaired)} to repair, "
          f"{len(left_alone)} left alone")

    if args.write:
        with open(args.write, "w", encoding="utf-8") as out:
            for account in accounts:
                fixed = repaired.get(account.shopper_id, account)
                out.write(json.dumps(_account_to(fixed)) + "\n")
        print(f"wrote {args.write}")
    else:
        print("dry run: nothing written")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
