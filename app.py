# ======================================================
# Flask Authentication App (AWS Lambda Compatible)
# COMPLETE VERSION – NO ROUTES MISSING
# ======================================================

# -------------------- Standard Library --------------------
import os
import time
import random
import re
import hashlib
import secrets

# -------------------- Third-Party --------------------
import requests
from flask import (
    Flask, render_template, request,
    redirect, url_for, session, flash,
    make_response, get_flashed_messages
)
from flask_wtf import CSRFProtect
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from werkzeug.security import generate_password_hash, check_password_hash

# -------------------- AWS / Serverless --------------------
import boto3
from botocore.exceptions import ClientError
from mangum import Mangum
from sendgrid import SendGridAPIClient
from sendgrid.helpers.mail import Mail

# ======================================================
# CONFIGURATION
# ======================================================

SESSION_IDLE_TIMEOUT = 300
SESSION_WARNING_TIME = 10

OTP_EXPIRY = 60
RESEND_COOLDOWN = 90
OTP_MAX_RETRIES = 3

MAX_LOGIN_ATTEMPTS = 5
ACCOUNT_LOCK_STAGES = [300, 900, 1800]

SENDGRID_API_KEY = os.getenv("SENDGRID_API_KEY")
SENDER_EMAIL = os.getenv("SENDER_EMAIL")

USERS_TABLE_NAME = os.getenv("USERS_TABLE", "users")

USE_LOCAL_DYNAMODB = os.getenv("USE_LOCAL_DYNAMODB", "true").lower() == "true"

# ======================================================
# APP INITIALIZATION
# ======================================================

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "dev-secret-key")
app.config["SESSION_PERMANENT"] = False

# ======================================================
# SECURITY MIDDLEWARE
# ======================================================

csrf = CSRFProtect(app)

limiter = Limiter(
    get_remote_address,
    app=app,
    default_limits=["200 per day", "50 per hour"]
)

# ======================================================
# HELPER FUNCTIONS
# ======================================================

def generate_captcha():
    a, b = random.randint(1, 9), random.randint(1, 9)
    session["captcha_answer"] = str(a + b)
    return f"{a} + {b}"

def generate_otp():
    return str(random.randint(100000, 999999))

def is_strong_password(p):
    return (
        len(p) >= 8 and
        re.search(r"[a-z]", p) and
        re.search(r"[A-Z]", p) and
        re.search(r"[0-9]", p) and
        re.search(r"[!@#$%^&*()_+\-=\[\]{};':\"\\|,.<>/?]", p)
    )

def is_pwned_password(password):
    sha1 = hashlib.sha1(password.encode()).hexdigest().upper()
    prefix, suffix = sha1[:5], sha1[5:]
    try:
        r = requests.get(
            f"https://api.pwnedpasswords.com/range/{prefix}",
            timeout=5
        )
        return suffix in r.text if r.status_code == 200 else False
    except Exception:
        return False

def send_email(subject, recipient, body):
    if not SENDGRID_API_KEY:
        return
    try:
        sg = SendGridAPIClient(SENDGRID_API_KEY)
        sg.send(Mail(
            from_email=SENDER_EMAIL,
            to_emails=recipient,
            subject=subject,
            plain_text_content=body
        ))
    except Exception:
        pass

def generate_one_time_token():
    return secrets.token_urlsafe(32)

# ======================================================
# DYNAMODB
# ======================================================

if USE_LOCAL_DYNAMODB:
    dynamodb = boto3.resource(
        "dynamodb",
        region_name="us-east-1",          # dummy
        endpoint_url="http://localhost:8000",
        aws_access_key_id="dummy",
        aws_secret_access_key="dummy"
    )
else:
    dynamodb = boto3.resource(
        "dynamodb",
        region_name=os.getenv("AWS_DEFAULT_REGION", "ap-south-1")
    )

users_table = dynamodb.Table(USERS_TABLE_NAME)

def get_user(email):
    try:
        return users_table.get_item(Key={"email": email}).get("Item")
    except ClientError:
        return None

def create_user(item):
    users_table.put_item(Item=item)

def update_user_fields(email, fields):
    expr, values, names = [], {}, {}
    for k, v in fields.items():
        expr.append(f"#{k} = :{k}")
        values[f":{k}"] = v
        names[f"#{k}"] = k

    users_table.update_item(
        Key={"email": email},
        UpdateExpression="SET " + ", ".join(expr),
        ExpressionAttributeValues=values,
        ExpressionAttributeNames=names
    )

def increment_field(email, field, amount=1):
    users_table.update_item(
        Key={"email": email},
        UpdateExpression="SET #f = if_not_exists(#f, :z) + :i",
        ExpressionAttributeNames={"#f": field},
        ExpressionAttributeValues={":i": amount, ":z": 0}
    )

def clear_otp_fields(email):
    update_user_fields(email, {
        "otp": None,
        "otp_time": None,
        "otp_attempts": 0
    })

# ======================================================
# ROUTES
# ======================================================

@app.route("/")
def home():
    return redirect(url_for("login"))

# ---------------- LOGIN ----------------

@app.route("/login", methods=["GET", "POST"])
@limiter.limit("5 per 30 seconds", methods=["POST"])
@limiter.limit("5 per 5 minutes", methods=["POST"])
def login():
    # ✅ If already logged in, go straight to dashboard (NOT animation)
    if "user" in session:
        return redirect(url_for("dashboard"))

    if request.method == "GET":
        get_flashed_messages()
        captcha_q = generate_captcha()
    else:
        captcha_q = None

    if request.method == "POST":
        email = request.form.get("email", "").lower()
        password = request.form.get("password", "")
        captcha = request.form.get("captcha", "")
        now = int(time.time())

        user = get_user(email)

        if user and user.get("lock_until") and now < user["lock_until"]:
            flash("Account temporarily locked.", "error")
            return redirect(url_for("login"))

        if captcha != session.get("captcha_answer"):
            flash("Invalid captcha.", "error")
            return redirect(url_for("login"))

        if not user or not check_password_hash(user["password"], password):
            if user:
                increment_field(email, "login_attempts")
                user = get_user(email)
                if user["login_attempts"] >= MAX_LOGIN_ATTEMPTS:
                    stage = min(user.get("lock_count", 0), len(ACCOUNT_LOCK_STAGES) - 1)
                    lock = ACCOUNT_LOCK_STAGES[stage]
                    update_user_fields(email, {
                        "login_attempts": 0,
                        "lock_until": now + lock
                    })
                    increment_field(email, "lock_count")

            flash("Invalid credentials.", "error")
            return redirect(url_for("login"))

        if user["verified"] == 0:
            flash("Please verify your email.", "error")
            return redirect(url_for("login"))

        update_user_fields(email, {
            "login_attempts": 0,
            "lock_until": None,
            "lock_count": 0
        })

        # ✅ SESSION CREATED BEFORE ANIMATION
        session["user"] = email
        session["last_activity"] = now
        session.pop("captcha_answer", None)

        # ✅ THIS IS THE KEY CHANGE
        return redirect(url_for("access_granted"))

    response = make_response(render_template("login.html", captcha=captcha_q))
    response.headers["Cache-Control"] = "no-store"
    return response

#---------------Access Granted ------------

@app.route("/access-granted")
def access_granted():
    if "user" not in session:
        return redirect(url_for("login"))
    return render_template("access_granted.html")

# ---------------- REGISTER ----------------

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        email = request.form.get("email", "").lower()
        password = request.form.get("password", "")

        if not is_strong_password(password):
            flash("Weak password.", "error")
            return redirect(url_for("register"))

        if is_pwned_password(password):
            flash("Password found in breach.", "error")
            return redirect(url_for("register"))

        user = get_user(email)

        otp = generate_otp()
        now = int(time.time())

        if user:
            if user["verified"] == 1:
                flash("Email already registered.", "error")
                return redirect(url_for("login"))

            update_user_fields(email, {
                "otp": otp,
                "otp_time": now,
                "otp_attempts": 0
            })
        else:
            create_user({
                "email": email,
                "password": generate_password_hash(password),
                "verified": 0,
                "otp": otp,
                "otp_time": now,
                "otp_attempts": 0,
                "login_attempts": 0,
                "lock_until": None,
                "lock_count": 0
            })

        send_email("Verify Account", email, f"OTP: {otp}")
        session["verify_email"] = email
        return redirect(url_for("verify_otp"))

    return render_template("register.html")

# ---------------- VERIFY OTP (REGISTRATION) ----------------

@app.route("/verify-otp", methods=["GET", "POST"])
def verify_otp():
    email = session.get("verify_email")
    if not email:
        return redirect(url_for("login"))

    user = get_user(email)
    if not user:
        return redirect(url_for("login"))

    # 🔐 Defensive defaults (PREVENT Undefined errors)
    otp_time = user.get("otp_time")
    if not otp_time:
        flash("OTP expired. Please resend OTP.", "error")
        return redirect(url_for("resend_verification"))

    now = int(time.time())
    otp_remaining = max(0, OTP_EXPIRY - (now - otp_time))
    resend_remaining = max(0, RESEND_COOLDOWN - (now - otp_time))

    if request.method == "POST":
        if otp_remaining <= 0:
            flash("OTP expired.", "error")
            return redirect(url_for("verify_otp"))

        entered = request.form.get("otp", "")
        if entered != user.get("otp"):
            increment_field(email, "otp_attempts")
            if get_user(email)["otp_attempts"] >= OTP_MAX_RETRIES:
                clear_otp_fields(email)
            flash("Invalid OTP.", "error")
            return redirect(url_for("verify_otp"))

        update_user_fields(email, {
            "verified": 1,
            "otp": None,
            "otp_time": None
        })

        session.pop("verify_email", None)
        flash("Verified successfully.", "success")
        return redirect(url_for("login"))

    return render_template(
        "verify_otp.html",
        otp_remaining=otp_remaining,
        resend_remaining=resend_remaining
    )

# ---------------- RESEND REGISTRATION OTP ----------------

@app.route("/resend-verification")
@limiter.limit("3 per minute")
def resend_verification():
    email = session.get("verify_email")
    if not email:
        flash("Session expired. Please register again.", "error")
        return redirect(url_for("register"))

    user = get_user(email)
    if not user or user.get("verified") == 1:
        flash("Invalid request.", "error")
        return redirect(url_for("login"))

    otp = generate_otp()
    now = int(time.time())

    update_user_fields(email, {
        "otp": otp,
        "otp_time": now,
        "otp_attempts": 0
    })

    send_email(
        "Verify Account",
        email,
        f"Your new verification OTP is {otp}"
    )

    flash("A new OTP has been sent.", "success")
    return redirect(url_for("verify_otp"))

# ---------------- DASHBOARD ----------------

@app.route("/dashboard")
def dashboard():
    if "user" not in session:
        return redirect(url_for("login"))
    return render_template(
        "dashboard.html",
        user=session["user"],
        session_timeout=SESSION_IDLE_TIMEOUT,
        warning_time=SESSION_WARNING_TIME
    )

# ---------------- FORGOT PASSWORD ----------------

@app.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()

        # Generic response (prevent email enumeration)
        flash(
            "If the email exists, password reset instructions have been sent.",
            "success"
        )

        user = get_user(email)
        if user:
            otp = generate_otp()
            now = int(time.time())

            update_user_fields(email, {
                "otp": otp,
                "otp_time": now,
                "otp_attempts": 0
            })

            send_email(
                "Password Reset OTP",
                email,
                f"Your password reset OTP is {otp}"
            )

            session["reset_email"] = email

        # ✅ ALWAYS go to verify-reset
        return redirect(url_for("verify_reset"))

    return render_template("forgot_password.html")

# ---------------- VERIFY RESET OTP ----------------

@app.route("/verify-reset", methods=["GET", "POST"])
def verify_reset():
    email = session.get("reset_email")
    if not email:
        flash("Session expired. Please restart password reset.", "error")
        return redirect(url_for("forgot_password"))

    user = get_user(email)

    now = int(time.time())

    # 🔑 ALWAYS compute timers safely (NO redirect loops)
    if not user or not user.get("otp") or not user.get("otp_time"):
        remaining = 0
        resend_remaining = 0
    else:
        remaining = max(0, OTP_EXPIRY - (now - user["otp_time"]))
        resend_remaining = max(0, RESEND_COOLDOWN - (now - user["otp_time"]))

    # ================= POST (VERIFY OTP) =================
    if request.method == "POST":

        if remaining <= 0:
            flash("OTP expired. Please resend OTP.", "error")
            return redirect(url_for("verify_reset"))

        if user.get("otp_attempts", 0) >= OTP_MAX_RETRIES:
            flash("OTP locked. Please resend OTP.", "error")
            return redirect(url_for("verify_reset"))

        entered_otp = request.form.get("otp", "").strip()

        if entered_otp != user.get("otp"):
            increment_field(email, "otp_attempts")
            flash("Invalid OTP.", "error")
            return redirect(url_for("verify_reset"))

        # 🔐 ATOMIC OTP CONSUMPTION (SECURE)
        try:
            users_table.update_item(
                Key={"email": email},
                UpdateExpression="REMOVE #o, #ot SET #oa = :z",
                ConditionExpression="#o = :otp AND #ot = :ot",
                ExpressionAttributeNames={
                    "#o": "otp",
                    "#ot": "otp_time",
                    "#oa": "otp_attempts"
                },
                ExpressionAttributeValues={
                    ":otp": user["otp"],
                    ":ot": user["otp_time"],
                    ":z": 0
                }
            )
        except ClientError:
            flash("OTP already used or expired.", "error")
            return redirect(url_for("verify_reset"))

        session["reset_verified"] = True
        return redirect(url_for("reset_password"))

    # ================= GET (RENDER PAGE) =================
    response = make_response(
        render_template(
            "verify_reset.html",
            otp_remaining=remaining,
            resend_remaining=resend_remaining
        )
    )

    # 🔒 HARD CACHE DISABLE (CRITICAL FOR OTP)
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"

    return response

# ---------------- RESEND RESET OTP ----------------

@app.route("/resend-reset-otp")
@limiter.limit("3 per minute")
def resend_reset_otp():
    email = session.get("reset_email")
    if not email:
        flash("Session expired. Please restart password reset.", "error")
        return redirect(url_for("forgot_password"))

    otp = generate_otp()
    now = int(time.time())

    update_user_fields(email, {
        "otp": otp,
        "otp_time": now,
        "otp_attempts": 0
    })

    send_email(
        "Password Reset OTP",
        email,
        f"Your new password reset OTP is {otp}"
    )

    flash("A new OTP has been sent to your email.", "success")
    return redirect(url_for("verify_reset"))


# ---------------- RESET PASSWORD ----------------

@app.route("/reset-password", methods=["GET", "POST"])
def reset_password():
    if not session.get("reset_verified"):
        flash("Unauthorized access.", "error")
        return redirect(url_for("login"))

    if request.method == "POST":
        new_password = request.form.get("password", "")
        email = session.get("reset_email")

        if not email:
            flash("Session expired. Please restart password reset.", "error")
            return redirect(url_for("forgot_password"))

        if not is_strong_password(new_password):
            flash("Password does not meet all requirements.", "error")
            return redirect(url_for("reset_password"))

        if is_pwned_password(new_password):
            flash("This password has appeared in a data breach.", "error")
            return redirect(url_for("reset_password"))

        token = generate_one_time_token()
        expiry = int(time.time()) + 600  # 10 minutes

        try:
            users_table.update_item(
                Key={"email": email},
                UpdateExpression="""
                    SET #p = :p,
                        #st = :t,
                        #ste = :e
                """,
                ConditionExpression="attribute_exists(#p)",
                ExpressionAttributeNames={
                    "#p": "password",
                    "#st": "security_token",
                    "#ste": "security_token_expiry"
                },
                ExpressionAttributeValues={
                    ":p": generate_password_hash(new_password),
                    ":t": token,
                    ":e": expiry
                }
            )
        except ClientError:
            flash("Password reset failed. Please retry.", "error")
            return redirect(url_for("reset_password"))

        lock_link = (
            f"http://127.0.0.1:5000/lock-account"
            f"?email={email}&token={token}"
        )

        send_email(
            "Security Alert: Password Changed",
            email,
            f"""
Your account password was changed successfully.

If this was NOT you, lock your account immediately:
{lock_link}
"""
        )

        session.pop("reset_verified", None)
        session.pop("reset_email", None)

        flash("Password updated successfully. Please log in.", "success")
        return redirect(url_for("login"))

    return render_template("reset_password.html")


# ---------------- LOCK ACCOUNT ----------------

@app.route("/lock-account")
def lock_account():
    email = request.args.get("email")
    token = request.args.get("token")
    now = int(time.time())

    if not email or not token:
        flash("Invalid security request.", "error")
        return redirect(url_for("login"))

    try:
        users_table.update_item(
            Key={"email": email},
            UpdateExpression="""
                SET #lu = :l, #v = :z
                REMOVE #st, #ste
            """,
            ConditionExpression="#st = :t AND #ste >= :n",
            ExpressionAttributeNames={
                "#lu": "lock_until",
                "#v": "verified",
                "#st": "security_token",
                "#ste": "security_token_expiry"
            },
            ExpressionAttributeValues={
                ":l": now + 3600,
                ":z": 0,
                ":t": token,
                ":n": now
            }
        )
    except ClientError:
        flash("Security link expired or already used.", "error")
        return redirect(url_for("login"))

    session.clear()
    flash(
        "Your account has been locked for security reasons. Please reset your password.",
        "error"
    )
    return redirect(url_for("forgot_password"))

#---------------LOGOUT-----------------#

@app.route("/logout")
def logout():
    session.clear()
    flash("Logged out.", "success")
    return redirect(url_for("login"))

# ======================================================
# SESSION + CACHE
# ======================================================

@app.before_request
def session_timeout():
    if "user" in session:
        now = int(time.time())
        if now - session.get("last_activity", now) > SESSION_IDLE_TIMEOUT:
            session.clear()
            flash("Session expired.", "error")
            return redirect(url_for("login"))
        session["last_activity"] = now

@app.after_request
def no_cache(resp):
    resp.headers["Cache-Control"] = "no-store"
    return resp

# ======================================================
# LOCAL / LAMBDA
# ======================================================

if __name__ == "__main__":
    app.run(debug=True)

handler = Mangum(app)
