# User Payout Management System

A Flask-based web application for managing user sales, payouts, withdrawals, and reports with role-based authentication.

---

## Features

- User & Admin Login Authentication
- Role-Based Dashboard
- Sales Management (CRUD)
- Search & Filter Sales
- Automatic 10% Advance Payout
- Final Payout Reconciliation
- Failed Payout Retry
- Recovery Payout Creation
- Withdrawal Management
- 24-Hour Withdrawal Limit
- Reports Dashboard
- REST API Endpoints
- Audit Log Tracking
- Bootstrap 5 Responsive UI
- SQLite Database

---

## Technology Stack

- Python 3
- Flask
- SQLite
- HTML5
- CSS3
- Bootstrap 5
- Jinja2

---

## Project Structure

```
User-Payout-Management-System/
│
├── app.py
├── database.py
├── models.py
├── routes.py
├── services.py
├── requirements.txt
├── README.md
│
├── static/
│   ├── style.css
│
└── templates/
    ├── layout.html
    ├── login.html
    ├── register.html
    ├── dashboard.html
    ├── sales.html
    ├── payouts.html
    ├── withdrawals.html
    ├── reports.html
```

---

## Installation

### Clone Repository

```bash
git clone https://github.com/yourusername/User-Payout-Management-System.git

cd User-Payout-Management-System
```

### Create Virtual Environment

```bash
python -m venv venv
```

Windows

```bash
venv\Scripts\activate
```

Linux / Mac

```bash
source venv/bin/activate
```

---

## Install Requirements

```bash
pip install -r requirements.txt
```

---

## Run Project

```bash
python app.py
```

Application will start at

```
http://127.0.0.1:5000
```

---

## Demo Login

### Admin

```
Email:
admin@example.com

Password:
admin123
```

### User

```
Email:
user@example.com

Password:
user123
```

---

## REST APIs

### Dashboard

```
GET /api/dashboard
```

### Sales

```
GET /api/sales
```

### Reports

```
GET /api/reports
```

### Advance Payout

```
POST /advance-payout
```

### Retry Failed Payout

```
POST /retry-payout
```

### Withdraw

```
POST /withdraw
```

---

## Business Rules

- Advance payout is only 10%.
- Advance payout is generated once.
- Approved sales create final payout.
- Rejected sales recover advance payout.
- One withdrawal allowed every 24 hours.
- Failed payouts can be retried.
- Audit logs are maintained for important events.

---

## Database Tables

- users
- sales
- payouts
- withdrawals
- audit_logs

---

## Screens

- Login
- Dashboard
- Sales Management
- Payout History
- Withdrawal History
- Reports

---

## Future Improvements

- Email Notifications
- PDF Reports
- CSV Export
- JWT Authentication
- Docker Support
- PostgreSQL Support

---

## Author

Angirekula Indhu

2025 Graduate

Full Stack Developer