import logging
from datetime import datetime, timedelta

from database import get_db
from models import (
    create_payout,
    create_withdrawal,
    get_latest_withdrawal,
    get_payout_by_id,
    get_sale_by_id,
    get_withdrawable_balance,
    log_event,
    update_payout_status,
)


logger = logging.getLogger(__name__)
VALID_STATUSES = {"Pending", "Approved", "Rejected"}


def process_advance_payouts():
    # Advance payout is only processed once per pending sale to prevent duplicates.
    db = get_db()
    pending_sales = db.execute(
        "SELECT * FROM sales WHERE status = 'Pending' AND advance_paid = 0"
    ).fetchall()

    created = 0
    for sale in pending_sales:
        existing = db.execute(
            "SELECT id FROM payouts WHERE sale_id = ? AND payout_type = 'advance'",
            (sale["id"],),
        ).fetchone()
        if existing:
            continue

        advance_amount = round(float(sale["earnings"]) * 0.10, 2)
        payout_id = create_payout(sale["id"], sale["user_id"], advance_amount, "advance")
        db.execute(
            "UPDATE sales SET advance_paid = 1, advance_amount = ? WHERE id = ?",
            (advance_amount, sale["id"]),
        )
        created += 1
        logger.info("Advance payout created for sale %s", sale["id"])
        log_event("advance_payout", f"Advance payout {payout_id} created", user_id=sale["user_id"], sale_id=sale["id"], payout_id=payout_id)

    db.commit()
    return created


def reconcile_sale(sale_id, new_status):
    sale = get_sale_by_id(sale_id)
    if not sale:
        raise ValueError("Sale not found")
    if new_status not in VALID_STATUSES:
        raise ValueError("Invalid status")

    if sale["status"] == new_status:
        return sale

    advance_amount = float(sale["advance_amount"] or 0)
    db = get_db()
    payout_amount = 0.0

    if new_status == "Approved":
        payout_amount = round(float(sale["earnings"]) - advance_amount, 2)
    elif new_status == "Rejected":
        payout_amount = round(-advance_amount, 2)

    existing_payout = db.execute(
        "SELECT id FROM payouts WHERE sale_id = ? AND payout_type = 'final'",
        (sale_id,),
    ).fetchone()
    if not existing_payout:
        payout_id = create_payout(sale_id, sale["user_id"], payout_amount, "final")
        log_event("sale_reconciled", f"Final payout {payout_id} created", user_id=sale["user_id"], sale_id=sale_id, payout_id=payout_id)

    db.execute("UPDATE sales SET status = ?, final_amount = ? WHERE id = ?", (new_status, payout_amount, sale_id))
    db.commit()
    return get_sale_by_id(sale_id)


def handle_withdrawal(user_id, amount):
    balance = get_withdrawable_balance(user_id)
    if amount <= 0:
        raise ValueError("Amount must be positive")
    if amount > balance:
        raise ValueError("Insufficient balance")

    latest = get_latest_withdrawal(user_id)
    if latest:
        requested_at = datetime.fromisoformat(latest["requested_at"])
        if requested_at + timedelta(hours=24) > datetime.utcnow():
            raise ValueError("You can only make one withdrawal every 24 hours")

    withdrawal_id = create_withdrawal(user_id, amount, "Completed")
    logger.info("Withdrawal processed for user %s", user_id)
    log_event("withdrawal", f"Withdrawal {withdrawal_id} processed", user_id=user_id, withdrawal_id=withdrawal_id)
    return amount


def retry_failed_payout(payout_id):
    payout = get_payout_by_id(payout_id)

    if not payout:
        raise ValueError("Payout not found")

    if payout["status"] not in ["Failed", "Cancelled", "Rejected"]:
        raise ValueError("Only failed payouts can be retried")

    db = get_db()

    db.execute("""
        UPDATE payouts
        SET status = ?,
            retry_count = retry_count + 1,
            updated_at = ?
        WHERE id = ?
    """, (
        "Completed",
        datetime.utcnow().isoformat(),
        payout_id,
    ))

    db.commit()

    log_event(
        "PAYOUT_RETRY",
        f"Payout {payout_id} retried successfully",
        user_id=payout["user_id"],
        payout_id=payout_id,
    )

    return payout_id


def mark_payout_failed(payout_id, new_status="Failed"):

    payout = get_payout_by_id(payout_id)

    if not payout:
        raise ValueError("Payout not found")

    db = get_db()

    db.execute("""
        UPDATE payouts
        SET status = ?,
            failure_reason = ?,
            updated_at = ?
        WHERE id = ?
    """, (
        new_status,
        "Payment Gateway Error",
        datetime.utcnow().isoformat(),
        payout_id,
    ))

    db.commit()

    create_payout(
        payout["sale_id"],
        payout["user_id"],
        abs(float(payout["amount"])),
        "Recovery",
        "Completed",
    )

    log_event(
        "PAYOUT_FAILED",
        f"Payout marked as {new_status}",
        user_id=payout["user_id"],
        sale_id=payout["sale_id"],
        payout_id=payout_id,
    )

    return payout_id
