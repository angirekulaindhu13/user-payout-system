from functools import wraps
from flask import abort, flash, jsonify, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

from database import close_db
from models import (
    create_sale,
    create_user,
    delete_sale,
    get_all_users,
    get_dashboard_metrics,
    get_payouts_for_user,
    get_reports_summary,
    get_sale_by_id,
    get_sales_for_user,
    get_user_by_email,
    get_withdrawals_for_user,
    seed_sample_data,
    update_sale,
    update_sale_status,
)
from services import handle_withdrawal, mark_payout_failed, process_advance_payouts, reconcile_sale, retry_failed_payout


PER_PAGE = 10


def register_routes(app):
    @app.teardown_appcontext
    def teardown_db(exc):
        close_db(exc)

    @app.context_processor
    def inject_context():
        return {
            "current_user": session.get("user"),
            "is_admin": bool(session.get("user") and session.get("user", {}).get("role") == "admin"),
        }

    @app.errorhandler(404)
    def not_found(_):
        return render_template("404.html"), 404

    @app.errorhandler(500)
    def server_error(error):
        return render_template("500.html", error=error), 500

    def login_required(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if not session.get("user"):
                flash("Please log in to continue.", "warning")
                return redirect(url_for("login"))
            return view(*args, **kwargs)

        return wrapped

    def admin_required(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            user = session.get("user")
            if not user or user.get("role") != "admin":
                abort(403)
            return view(*args, **kwargs)

        return wrapped

    def paginate(items, page, per_page=PER_PAGE):
        total = len(items)
        pages = max((total + per_page - 1) // per_page, 1) if total else 1
        page = max(1, min(page, pages))
        start = (page - 1) * per_page
        end = start + per_page
        return items[start:end], page, pages, total

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")
            user = get_user_by_email(email)
            if user and check_password_hash(user["password_hash"], password):
                session["user"] = {"id": user["id"], "name": user["name"], "email": user["email"], "role": user["role"]}
                flash("Logged in successfully.", "success")
                return redirect(url_for("dashboard"))
            flash("Invalid credentials. Please try again.", "danger")
            return render_template("login.html")
        return render_template("login.html")

    @app.route("/logout")
    def logout():
        session.clear()
        flash("You have been logged out.", "info")
        return redirect(url_for("login"))

    @app.route("/")
    def home():
        return render_template("index.html", title="Home")

    @app.route("/dashboard")
    @login_required
    def dashboard():
        user = session["user"]
        metrics = get_dashboard_metrics(user["id"], user["role"])
        sales = get_sales_for_user(user["id"], user["role"])[:5]
        users = get_all_users() if user["role"] == "admin" else []
        return render_template("dashboard.html", metrics=metrics, sales=sales, users=users, title="Dashboard")

    @app.route("/sales", methods=["GET", "POST"])
    @login_required
    def sales():
        user = session["user"]
        search = request.args.get("search", "").strip()
        status_filter = request.args.get("status", "")
        page = request.args.get("page", 1, type=int)
        edit_sale = None
        edit_id = request.args.get("edit_id", type=int)
        if edit_id:
            edit_sale = get_sale_by_id(edit_id)

        if request.method == "POST":
            brand = request.form.get("brand", "").strip()
            earnings = request.form.get("earnings", "")
            if not brand or not earnings:
                flash("Brand and earnings are required.", "danger")
                return redirect(url_for("sales"))
            try:
                earnings_value = float(earnings)
            except ValueError:
                flash("Earnings must be a numeric value.", "danger")
                return redirect(url_for("sales"))

            sale_id = request.form.get("sale_id")
            if sale_id:
                update_sale(int(sale_id), brand, earnings_value, request.form.get("status", "Pending"))
                flash("Sale updated successfully.", "success")
            else:
                create_sale(user["id"], brand, earnings_value, "Pending")
                flash("Sale created successfully.", "success")
            return redirect(url_for("sales"))

        sales_list = get_sales_for_user(user["id"], user["role"], search=search, status=status_filter)
        paged_sales, current_page, pages, total = paginate(sales_list, page)
        return render_template(
            "sales.html",
            sales=paged_sales,
            edit_sale=edit_sale,
            search=search,
            status_filter=status_filter,
            current_page=current_page,
            pages=pages,
            total=total,
            title="Sales",
        )

    @app.route("/sales/<int:sale_id>/delete", methods=["POST"])
    @login_required
    def delete_sale_route(sale_id):
        sale = get_sale_by_id(sale_id)
        if not sale:
            flash("Sale not found.", "danger")
            return redirect(url_for("sales"))
        if session["user"]["role"] != "admin" and sale["user_id"] != session["user"]["id"]:
            abort(403)
        delete_sale(sale_id)
        flash("Sale removed successfully.", "success")
        return redirect(url_for("sales"))

    @app.route("/sales/<int:sale_id>/status", methods=["POST"])
    @admin_required
    def update_sale_status_route(sale_id):
        status = request.form.get("status", "").strip()
        if not status:
            flash("Status is required.", "danger")
            return redirect(url_for("sales"))
        try:
            reconcile_sale(sale_id, status)
        except ValueError as exc:
            flash(str(exc), "danger")
            return redirect(url_for("sales"))
        flash("Sale status updated.", "success")
        return redirect(url_for("sales"))

    @app.route("/advance-payout", methods=["POST"])
    @admin_required
    def advance_payout():
     try:
        created = process_advance_payouts()
        flash(f"{created} advance payout(s) processed successfully.", "success")
     except Exception as e:
        flash(str(e), "danger")

     return redirect(url_for("dashboard"))

    @app.route("/withdraw", methods=["POST"])
    @login_required
    def withdraw():

     try:

        amount = float(request.form["amount"])

        handle_withdrawal(
            session["user"]["id"],
            amount
        )

        flash("Withdrawal successful.", "success")

     except Exception as e:

        flash(str(e), "danger")

     return redirect(url_for("dashboard"))

    @app.route("/retry-payout", methods=["POST"])
    @admin_required
    def retry_payout():

     payout_id = request.form.get("payout_id")

     if not payout_id:
        flash("Payout ID is required.", "danger")
        return redirect(url_for("dashboard"))

     try:
        retry_failed_payout(int(payout_id))
        flash("Failed payout retried successfully.", "success")

     except Exception as e:
        flash(str(e), "danger")

     return redirect(url_for("dashboard"))

    @app.route("/payout-history")
    @login_required
    def payout_history():
        user = session["user"]
        page = request.args.get("page", 1, type=int)
        payouts = get_payouts_for_user(user["id"], user["role"])
        paged_payouts, current_page, pages, total = paginate(payouts, page)
        return render_template("payouts.html", payouts=paged_payouts, current_page=current_page, pages=pages, total=total, title="Payout History")

    @app.route("/withdrawals-history")
    @login_required
    def withdrawals_history():
        user = session["user"]
        page = request.args.get("page", 1, type=int)
        withdrawals = get_withdrawals_for_user(user["id"], user["role"])
        paged_withdrawals, current_page, pages, total = paginate(withdrawals, page)
        return render_template("withdrawals.html", withdrawals=paged_withdrawals, current_page=current_page, pages=pages, total=total, title="Withdrawal History")

    @app.route("/reports")
    @login_required
    def reports():
        report_data = get_reports_summary()
        return render_template("reports.html", report_data=report_data, title="Reports")

    @app.route("/payouts/<int:payout_id>/fail", methods=["POST"])
    @admin_required
    def fail_payout(payout_id):
        try:
            mark_payout_failed(payout_id)
        except ValueError as exc:
            flash(str(exc), "danger")
            return redirect(url_for("payout_history"))
        flash("Payout marked failed and recovery credit created.", "warning")
        return redirect(url_for("payout_history"))

    @app.route("/api/dashboard")
    @login_required
    def api_dashboard():
     user = session["user"]
     return jsonify(get_dashboard_metrics(user["id"], user["role"]))
   
    @app.route("/api/sales")
    @login_required
    def api_sales():
     user = session["user"]
     sales = get_sales_for_user(user["id"], user["role"])
     return jsonify([dict(sale) for sale in sales])
    
    @app.route("/api/reports")
    @login_required
    def api_reports():
     return jsonify(get_reports_summary())

    @app.route("/seed")
    def seed():
        seed_sample_data()
        flash("Sample data loaded.", "success")
        return redirect(url_for("login"))
