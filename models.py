from datetime import datetime
from werkzeug.security import generate_password_hash

from database import get_db


def seed_sample_data():
    db = get_db()

    user_count = db.execute(
        "SELECT COUNT(*) AS count FROM users"
    ).fetchone()["count"]

    if user_count > 0:
        return

    admin_id = create_user(
        "Admin User",
        "admin@example.com",
        "admin123",
        "admin"
    )

    user_id = create_user(
        "John Doe",
        "user@example.com",
        "user123",
        "user"
    )

    create_sale(user_id, "Nike", 5000, "Pending")
    create_sale(user_id, "Adidas", 3000, "Approved")
    create_sale(user_id, "Puma", 2000, "Rejected")
    create_sale(user_id, "Reebok", 1800, "Pending")
    create_sale(user_id, "New Balance", 2600, "Approved")

    db.commit()

    return admin_id, user_id


def create_user(name, email, password, role="user"):
    db = get_db()

    password_hash = generate_password_hash(password)

    cursor = db.execute(
        """
        INSERT INTO users
        (name,email,password_hash,role)
        VALUES (?,?,?,?)
        """,
        (
            name,
            email,
            password_hash,
            role
        ),
    )

    db.commit()

    return cursor.lastrowid


def get_user_by_email(email):
    return get_db().execute(
        "SELECT * FROM users WHERE email=?",
        (email,)
    ).fetchone()


def get_user_by_id(user_id):
    return get_db().execute(
        "SELECT * FROM users WHERE id=?",
        (user_id,)
    ).fetchone()


def get_all_users():
    return get_db().execute(
        "SELECT * FROM users ORDER BY id"
    ).fetchall()


def create_sale(user_id, brand, earnings, status="Pending"):
    db = get_db()

    cursor = db.execute(
        """
        INSERT INTO sales
        (user_id,brand,earnings,status)
        VALUES (?,?,?,?)
        """,
        (
            int(user_id),
            brand.strip(),
            float(earnings),
            status
        ),
    )

    db.commit()

    return cursor.lastrowid

def get_sale_by_id(sale_id):
    return get_db().execute(
        "SELECT * FROM sales WHERE id = ?",
        (sale_id,)
    ).fetchone()


def update_sale(sale_id, brand, earnings, status):
    db = get_db()

    db.execute("""
        UPDATE sales
        SET
            brand = ?,
            earnings = ?,
            status = ?
        WHERE id = ?
    """, (
        brand,
        float(earnings),
        status,
        sale_id
    ))

    db.commit()

    return get_sale_by_id(sale_id)


def update_sale_status(sale_id, status):
    db = get_db()

    sale = get_sale_by_id(sale_id)

    if not sale:
        return None

    earnings = float(sale["earnings"])
    advance = float(sale["advance_amount"] or 0)

    final_amount = 0

    if status == "Approved":
        final_amount = earnings - advance

    elif status == "Rejected":
        final_amount = -advance

    db.execute("""
        UPDATE sales
        SET
            status = ?,
            final_amount = ?
        WHERE id = ?
    """, (
        status,
        final_amount,
        sale_id
    ))

    db.commit()

    return get_sale_by_id(sale_id)


def delete_sale(sale_id):
    db = get_db()

    db.execute(
        "DELETE FROM sales WHERE id = ?",
        (sale_id,)
    )

    db.commit()


def get_sales_for_user(user_id=None, role=None, search=None, status=None):
    db = get_db()

    sales = db.execute(
        "SELECT * FROM sales ORDER BY id DESC"
    ).fetchall()

    if role != "admin":
        sales = [
            sale for sale in sales
            if sale["user_id"] == user_id
        ]

    if search:
        text = search.lower()

        sales = [
            sale for sale in sales
            if text in sale["brand"].lower()
            or text in sale["status"].lower()
        ]

    if status:
        sales = [
            sale for sale in sales
            if sale["status"] == status
        ]

    return sales

def create_payout(sale_id, user_id, amount, payout_type, status="Completed"):
    db = get_db()

    cursor = db.execute("""
        INSERT INTO payouts
        (sale_id, user_id, amount, payout_type, status)
        VALUES (?, ?, ?, ?, ?)
    """, (
        sale_id,
        user_id,
        float(amount),
        payout_type,
        status
    ))

    db.commit()

    return cursor.lastrowid


def process_advance_payouts():
    db = get_db()

    pending_sales = db.execute("""
        SELECT *
        FROM sales
        WHERE status='Pending'
        AND advance_paid=0
    """).fetchall()

    count = 0

    for sale in pending_sales:

        advance = round(float(sale["earnings"]) * 0.10, 2)

        db.execute("""
            UPDATE sales
            SET
                advance_paid = 1,
                advance_amount = ?
            WHERE id = ?
        """, (
            advance,
            sale["id"]
        ))

        create_payout(
            sale["id"],
            sale["user_id"],
            advance,
            "Advance",
            "Completed"
        )

        count += 1

    db.commit()

    return count


def get_payouts_for_user(user_id=None, role=None):
    db = get_db()

    if role == "admin":
        return db.execute(
            "SELECT * FROM payouts ORDER BY id DESC"
        ).fetchall()

    if user_id is None:
        return []

    return db.execute(
        "SELECT * FROM payouts WHERE user_id=? ORDER BY id DESC",
        (user_id,)
    ).fetchall()


def get_payouts_for_sale(sale_id):
    return get_db().execute(
        "SELECT * FROM payouts WHERE sale_id=? ORDER BY id",
        (sale_id,)
    ).fetchall()


def get_payout_by_id(payout_id):
    return get_db().execute(
        "SELECT * FROM payouts WHERE id=?",
        (payout_id,)
    ).fetchone()


def get_failed_payouts():
    return get_db().execute("""
        SELECT *
        FROM payouts
        WHERE status IN ('Failed','Cancelled','Rejected')
        ORDER BY id DESC
    """).fetchall()


def update_payout_status(payout_id, status):
    db = get_db()

    db.execute("""
        UPDATE payouts
        SET
            status=?,
            updated_at=?
        WHERE id=?
    """, (
        status,
        datetime.utcnow().isoformat(),
        payout_id
    ))

    db.commit()

    return get_payout_by_id(payout_id)


def recover_failed_payout(payout_id):

    payout = get_payout_by_id(payout_id)

    if not payout:
        return

    if payout["status"] not in ["Failed", "Cancelled", "Rejected"]:
        return

    create_payout(
        payout["sale_id"],
        payout["user_id"],
        payout["amount"],
        "Recovery",
        "Completed"
    )

    update_payout_status(
        payout_id,
        "Recovered"
    )


def create_withdrawal(user_id, amount, status="Completed"):
    db = get_db()

    cursor = db.execute("""
        INSERT INTO withdrawals
        (user_id, amount, status, requested_at, processed_at)
        VALUES (?, ?, ?, ?, ?)
    """, (
        user_id,
        float(amount),
        status,
        datetime.utcnow().isoformat(),
        datetime.utcnow().isoformat()
    ))

    db.commit()

    return cursor.lastrowid

def get_withdrawals_for_user(user_id=None, role=None):
    db = get_db()

    if role == "admin":
        return db.execute(
            "SELECT * FROM withdrawals ORDER BY id DESC"
        ).fetchall()

    if user_id is None:
        return []

    return db.execute(
        "SELECT * FROM withdrawals WHERE user_id=? ORDER BY id DESC",
        (user_id,)
    ).fetchall()


def get_latest_withdrawal(user_id):
    return get_db().execute("""
        SELECT *
        FROM withdrawals
        WHERE user_id=?
        ORDER BY requested_at DESC
        LIMIT 1
    """, (user_id,)).fetchone()


def get_withdrawable_balance(user_id):
    db = get_db()

    payout_total = db.execute("""
        SELECT COALESCE(SUM(amount),0) AS total
        FROM payouts
        WHERE user_id=?
        AND status='Completed'
    """, (user_id,)).fetchone()["total"]

    withdrawal_total = db.execute("""
        SELECT COALESCE(SUM(amount),0) AS total
        FROM withdrawals
        WHERE user_id=?
        AND status='Completed'
    """, (user_id,)).fetchone()["total"]

    return round(
        float(payout_total or 0) -
        float(withdrawal_total or 0),
        2
    )


def get_dashboard_metrics(user_id, role):
    db = get_db()

    if role == "admin":
        sales = db.execute(
            "SELECT * FROM sales"
        ).fetchall()
    else:
        sales = db.execute(
            "SELECT * FROM sales WHERE user_id=?",
            (user_id,)
        ).fetchall()

    total_earnings = sum(float(s["earnings"]) for s in sales)

    pending_earnings = sum(
        float(s["earnings"])
        for s in sales
        if s["status"] == "Pending"
    )

    approved_earnings = sum(
        float(s["earnings"])
        for s in sales
        if s["status"] == "Approved"
    )

    rejected_earnings = sum(
        float(s["earnings"])
        for s in sales
        if s["status"] == "Rejected"
    )

    advance_paid = sum(
        float(s["advance_amount"] or 0)
        for s in sales
        if s["advance_paid"]
    )

    return {
        "total_earnings": round(total_earnings, 2),
        "pending_earnings": round(pending_earnings, 2),
        "approved_earnings": round(approved_earnings, 2),
        "rejected_earnings": round(rejected_earnings, 2),
        "advance_paid": round(advance_paid, 2),
        "withdrawable_balance": get_withdrawable_balance(user_id)
    }


def get_reports_summary():
    db = get_db()

    sales = db.execute("""
        SELECT status, earnings, created_at
        FROM sales
    """).fetchall()

    status_counts = {
        "Pending": 0,
        "Approved": 0,
        "Rejected": 0
    }

    monthly_totals = {}

    for sale in sales:

        status_counts[sale["status"]] += 1

        month = sale["created_at"][:7]

        monthly_totals[month] = (
            monthly_totals.get(month, 0)
            + float(sale["earnings"])
        )

    return {
        "status_breakdown": [
            {
                "label": k,
                "value": v
            }
            for k, v in status_counts.items()
        ],

        "monthly_totals": [
            {
                "month": k,
                "total": round(v, 2)
            }
            for k, v in sorted(monthly_totals.items())
        ]
    }


def log_event(
    event_type,
    message,
    user_id=None,
    sale_id=None,
    payout_id=None,
    withdrawal_id=None
):
    db = get_db()

    db.execute("""
        INSERT INTO audit_logs
        (
            event_type,
            message,
            user_id,
            sale_id,
            payout_id,
            withdrawal_id
        )
        VALUES (?, ?, ?, ?, ?, ?)
    """, (
        event_type,
        message,
        user_id,
        sale_id,
        payout_id,
        withdrawal_id
    ))

    db.commit()