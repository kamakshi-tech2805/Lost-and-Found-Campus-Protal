# =====================================================================
#  LOST AND FOUND CAMPUS PORTAL
#  A small web application built with Python (Flask) and SQLite.
#
#  What the project does:
#    1. Students register and log in.
#    2. Students post LOST or FOUND items.
#    3. Anyone can search and filter the items.
#    4. A student can CLAIM a found item by describing a SECRET DETAIL
#       (something only the real owner would know).
#    5. The admin checks the claim and approves or rejects it.
#    6. Every item has a STATUS: Lost, Found, Under Review, Claimed, Returned.
#    7. The system suggests POSSIBLE MATCHES between lost and found items.
#    8. A user who gets 3 claims rejected is FLAGGED and cannot claim again.
#
#  How to run:   python app.py      then open  http://127.0.0.1:5000
#  Admin login:  admin@campus.edu  /  admin123
# =====================================================================

import os
import sqlite3
from datetime import datetime
from functools import wraps

from flask import (Flask, g, request, redirect, url_for, session,
                   flash, render_template, abort)
from werkzeug.security import generate_password_hash, check_password_hash


# ---------------------------------------------------------------------
# SECTION 1: SETTINGS
# ---------------------------------------------------------------------
MAX_REJECTIONS = 3    # a user is flagged after this many rejected claims
MATCH_DAYS = 7        # lost and found dates must be within this many days
CATEGORIES = ["ID Card", "Electronics", "Books", "Bottle", "Wallet", "Keys", "Other"]

app = Flask(__name__)                       # create the web application
app.config["SECRET_KEY"] = "my-secret-key"  # needed by Flask to keep users logged in
# the database is a single file stored next to this program
app.config["DATABASE"] = os.path.join(os.path.dirname(os.path.abspath(__file__)), "portal.db")


# ---------------------------------------------------------------------
# SECTION 2: DATABASE HELPER FUNCTIONS
# ---------------------------------------------------------------------
def get_db():
    """Open the database connection (only once per request)."""
    if "db" not in g:
        g.db = sqlite3.connect(app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row   # lets us read columns by name, e.g. row["title"]
    return g.db


@app.teardown_appcontext
def close_db(error):
    """Close the database connection when the request is finished."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def fetch_all(sql, values=()):
    """Run a SELECT query and return ALL matching rows."""
    return get_db().execute(sql, values).fetchall()


def fetch_one(sql, values=()):
    """Run a SELECT query and return only the FIRST row (or None if nothing found)."""
    rows = get_db().execute(sql, values).fetchall()
    if len(rows) > 0:
        return rows[0]
    return None


def run_update(sql, values=()):
    """Run an INSERT / UPDATE / DELETE query and save the change.
    Returns the id of the newly inserted row (useful after INSERT)."""
    db = get_db()
    cursor = db.execute(sql, values)
    db.commit()
    return cursor.lastrowid


def init_db():
    """Create the 3 tables (users, items, claims) and the default admin account."""
    db = sqlite3.connect(app.config["DATABASE"])

    # Table 1: users  (both students and the admin)
    db.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id             INTEGER PRIMARY KEY AUTOINCREMENT,
            name           TEXT NOT NULL,
            email          TEXT NOT NULL UNIQUE,
            password_hash  TEXT NOT NULL,
            role           TEXT NOT NULL DEFAULT 'student',   -- 'student' or 'admin'
            rejected_count INTEGER NOT NULL DEFAULT 0,        -- how many claims were rejected
            flagged        INTEGER NOT NULL DEFAULT 0         -- 1 = user is flagged
        )""")

    # Table 2: items  (lost and found posts)
    db.execute("""
        CREATE TABLE IF NOT EXISTS items (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            type          TEXT NOT NULL,      -- 'Lost' or 'Found'
            title         TEXT NOT NULL,
            category      TEXT NOT NULL,
            location      TEXT NOT NULL,
            item_date     TEXT NOT NULL,      -- format YYYY-MM-DD
            description   TEXT,
            secret_detail TEXT,               -- only filled for Found items
            status        TEXT NOT NULL,      -- Lost / Found / Under Review / Claimed / Returned
            poster_id     INTEGER NOT NULL REFERENCES users(id)
        )""")

    # Table 3: claims  (a student's request to get a found item)
    db.execute("""
        CREATE TABLE IF NOT EXISTS claims (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            item_id      INTEGER NOT NULL REFERENCES items(id),
            claimant_id  INTEGER NOT NULL REFERENCES users(id),
            answer       TEXT NOT NULL,       -- what the claimant typed as the secret detail
            status       TEXT NOT NULL DEFAULT 'Pending',   -- Pending / Approved / Rejected
            created_at   TEXT NOT NULL
        )""")

    # Create the admin account only if it does not exist yet
    admin = db.execute("SELECT id FROM users WHERE role = 'admin'").fetchone()
    if admin is None:
        db.execute(
            "INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, 'admin')",
            ("Admin", "admin@campus.edu", generate_password_hash("admin123")))

    db.commit()
    db.close()


# ---------------------------------------------------------------------
# SECTION 3: LOGIN HELPERS
# ---------------------------------------------------------------------
def get_logged_in_user():
    """Return the user who is currently logged in, or None if nobody is."""
    user_id = session.get("user_id")     # the session remembers the id after login
    if user_id is None:
        return None
    return fetch_one("SELECT * FROM users WHERE id = ?", (user_id,))


@app.context_processor
def make_user_available_in_pages():
    """Makes 'user' and 'categories' available in every HTML page automatically."""
    return {"user": get_logged_in_user(), "categories": CATEGORIES}


def login_required(page_function):
    """A decorator: runs BEFORE a page. If the user is not logged in,
    send them to the login page instead of showing the page."""
    @wraps(page_function)
    def check(*args, **kwargs):
        if get_logged_in_user() is None:
            flash("Please log in first.", "error")
            return redirect(url_for("login"))
        return page_function(*args, **kwargs)
    return check


def admin_required(page_function):
    """A decorator: only the admin may open the page. Others get a 403 error."""
    @wraps(page_function)
    def check(*args, **kwargs):
        user = get_logged_in_user()
        if user is None:
            return redirect(url_for("login"))
        if user["role"] != "admin":
            abort(403)      # 403 = "Forbidden"
        return page_function(*args, **kwargs)
    return check


def is_valid_date(text):
    """Return True if the text is a real date in the form YYYY-MM-DD."""
    try:
        datetime.strptime(text, "%Y-%m-%d")
        return True
    except (ValueError, TypeError):
        return False


# ---------------------------------------------------------------------
# SECTION 4: MAIN LOGIC (matching and flagging)
# ---------------------------------------------------------------------
def find_matches(item):
    """Find POSSIBLE MATCHES for an item.
    Two items match when ALL of these are true:
        1. one is Lost and the other is Found (opposite types)
        2. they have the same category
        3. they have the same location
        4. their dates are within 7 days of each other
    Only items that are still open (status Lost or Found) are considered."""

    # if this item is Lost we look for Found items, and the other way round
    if item["type"] == "Lost":
        opposite_type = "Found"
    else:
        opposite_type = "Lost"

    sql = """SELECT * FROM items
             WHERE type = ?
               AND status IN ('Lost', 'Found')
               AND category = ?
               AND LOWER(location) = LOWER(?)
               AND id != ?
               AND ABS(julianday(item_date) - julianday(?)) <= ?"""
    values = (opposite_type, item["category"], item["location"],
              item["id"], item["item_date"], MATCH_DAYS)
    return fetch_all(sql, values)


def add_rejection(user_id):
    """Called when a claim is rejected: add 1 to the user's rejected count.
    If the count reaches the limit (3), flag the user."""
    run_update("UPDATE users SET rejected_count = rejected_count + 1 WHERE id = ?", (user_id,))

    user = fetch_one("SELECT rejected_count FROM users WHERE id = ?", (user_id,))
    if user["rejected_count"] >= MAX_REJECTIONS:
        run_update("UPDATE users SET flagged = 1 WHERE id = ?", (user_id,))


# ---------------------------------------------------------------------
# SECTION 5: PAGES FOR EVERYONE (browse, register, login, logout)
# ---------------------------------------------------------------------
@app.route("/")
def index():
    """Home page: shows all items. Search and filter boxes are optional."""
    # read what the user typed in the search form (empty string if nothing)
    keyword = request.args.get("q", "").strip()
    category = request.args.get("category", "")
    location = request.args.get("location", "").strip()
    date = request.args.get("date", "")
    item_type = request.args.get("type", "")

    # start with a query that returns everything, then add a condition
    # for every filter the user filled in
    sql = "SELECT * FROM items WHERE 1 = 1"
    values = []
    if keyword != "":
        sql += " AND (title LIKE ? OR description LIKE ?)"
        values.append("%" + keyword + "%")
        values.append("%" + keyword + "%")
    if category != "":
        sql += " AND category = ?"
        values.append(category)
    if location != "":
        sql += " AND location LIKE ?"
        values.append("%" + location + "%")
    if date != "" and is_valid_date(date):
        sql += " AND item_date = ?"
        values.append(date)
    if item_type == "Lost" or item_type == "Found":
        sql += " AND type = ?"
        values.append(item_type)

    sql += " ORDER BY id DESC"          # newest posts first
    items = fetch_all(sql, values)
    return render_template("index.html", items=items)


@app.route("/register", methods=["GET", "POST"])
def register():
    """Create a new student account."""
    if request.method == "POST":        # the form was submitted
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        # validate the input before saving
        if name == "" or email == "" or "@" not in email or len(password) < 6:
            flash("Enter name, a valid email and a password of at least 6 characters.", "error")
        elif fetch_one("SELECT id FROM users WHERE email = ?", (email,)) is not None:
            flash("Email already registered.", "error")
        else:
            # save the user; the password is stored as a hash, never as plain text
            run_update("INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                       (name, email, generate_password_hash(password)))
            flash("Registration successful. Please log in.", "ok")
            return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    """Log a user in."""
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        user = fetch_one("SELECT * FROM users WHERE email = ?", (email,))
        # check that the user exists AND the password matches the stored hash
        if user is not None and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["id"]      # remember the user
            if user["role"] == "admin":
                return redirect(url_for("admin"))
            return redirect(url_for("index"))

        flash("Invalid email or password.", "error")

    return render_template("login.html")


@app.route("/logout")
def logout():
    """Log the user out by clearing the session."""
    session.clear()
    return redirect(url_for("index"))


# ---------------------------------------------------------------------
# SECTION 6: STUDENT PAGES (post item, view item, claim, my activity)
# ---------------------------------------------------------------------
@app.route("/post", methods=["GET", "POST"])
@login_required
def post_item():
    """Post a new Lost or Found item."""
    if request.method == "POST":
        form = request.form
        item_type = form.get("type", "")
        title = form.get("title", "").strip()
        category = form.get("category", "")
        location = form.get("location", "").strip()
        item_date = form.get("item_date", "")
        description = form.get("description", "").strip()
        secret = form.get("secret_detail", "").strip()

        # check every field and stop at the first problem found
        error = None
        if item_type != "Lost" and item_type != "Found":
            error = "Choose Lost or Found."
        elif title == "" or location == "" or category not in CATEGORIES:
            error = "Title, category and location are required."
        elif not is_valid_date(item_date):
            error = "Enter a valid date (YYYY-MM-DD)."
        elif item_type == "Found" and secret == "":
            error = "A secret detail is required for found items."

        if error is not None:
            flash(error, "error")
            return render_template("post.html", form=form)   # show the form again

        # the secret detail is stored only for Found items
        if item_type != "Found":
            secret = None

        # the starting status is the same as the type: "Lost" or "Found"
        new_id = run_update(
            """INSERT INTO items (type, title, category, location, item_date,
                                  description, secret_detail, status, poster_id)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (item_type, title, category, location, item_date,
             description, secret, item_type, get_logged_in_user()["id"]))

        flash("Item posted.", "ok")
        return redirect(url_for("item_detail", item_id=new_id))

    return render_template("post.html", form={})


@app.route("/item/<int:item_id>")
def item_detail(item_id):
    """Show one item, its status, the claim form and its possible matches."""
    item = fetch_one("SELECT * FROM items WHERE id = ?", (item_id,))
    if item is None:
        abort(404)                       # 404 = "Not found"

    matches = find_matches(item)         # list of possible matches
    return render_template("item.html", item=item, matches=matches,
                           max_rej=MAX_REJECTIONS, match_days=MATCH_DAYS)


@app.route("/item/<int:item_id>/claim", methods=["POST"])
@login_required
def claim(item_id):
    """A student claims a found item by typing the secret detail."""
    user = get_logged_in_user()
    item = fetch_one("SELECT * FROM items WHERE id = ?", (item_id,))
    if item is None:
        abort(404)

    answer = request.form.get("answer", "").strip()

    # check all the rules before accepting the claim
    if user["flagged"] == 1:
        flash("Your account is flagged. Contact the admin before claiming.", "error")
    elif item["type"] != "Found" or item["status"] != "Found":
        flash("This item cannot be claimed right now.", "error")
    elif item["poster_id"] == user["id"]:
        flash("You cannot claim an item you posted.", "error")
    elif answer == "":
        flash("Please describe the secret detail.", "error")
    else:
        # save the claim and move the item to "Under Review"
        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        run_update("INSERT INTO claims (item_id, claimant_id, answer, created_at) VALUES (?, ?, ?, ?)",
                   (item_id, user["id"], answer, now))
        run_update("UPDATE items SET status = 'Under Review' WHERE id = ?", (item_id,))
        flash("Claim submitted. The admin will review it.", "ok")

    return redirect(url_for("item_detail", item_id=item_id))


@app.route("/my")
@login_required
def my_activity():
    """Show the logged-in student's own posts and claims."""
    user = get_logged_in_user()
    items = fetch_all("SELECT * FROM items WHERE poster_id = ? ORDER BY id DESC", (user["id"],))
    claims = fetch_all("""SELECT claims.*, items.title
                          FROM claims JOIN items ON items.id = claims.item_id
                          WHERE claims.claimant_id = ?
                          ORDER BY claims.id DESC""", (user["id"],))
    return render_template("my.html", items=items, claims=claims)


# ---------------------------------------------------------------------
# SECTION 7: ADMIN PAGES (review claims, return items, delete, unflag)
# ---------------------------------------------------------------------
@app.route("/admin")
@admin_required
def admin():
    """Admin dashboard: pending claims, flagged users and all posts."""
    pending = fetch_all("""SELECT claims.*, items.title, items.secret_detail,
                                  users.name AS claimant, users.email
                           FROM claims
                           JOIN items ON items.id = claims.item_id
                           JOIN users ON users.id = claims.claimant_id
                           WHERE claims.status = 'Pending'
                           ORDER BY claims.id""")
    flagged = fetch_all("SELECT * FROM users WHERE flagged = 1")
    items = fetch_all("SELECT * FROM items ORDER BY id DESC")
    return render_template("admin.html", pending=pending, flagged=flagged, items=items)


@app.route("/admin/claim/<int:claim_id>/<decision>", methods=["POST"])
@admin_required
def decide_claim(claim_id, decision):
    """Admin approves or rejects a pending claim."""
    claim_row = fetch_one("SELECT * FROM claims WHERE id = ? AND status = 'Pending'", (claim_id,))
    if claim_row is None or (decision != "approve" and decision != "reject"):
        abort(404)

    if decision == "approve":
        # claim approved -> item becomes "Claimed"
        run_update("UPDATE claims SET status = 'Approved' WHERE id = ?", (claim_id,))
        run_update("UPDATE items SET status = 'Claimed' WHERE id = ?", (claim_row["item_id"],))
        flash("Claim approved. Item status: Claimed.", "ok")
    else:
        # claim rejected -> item goes back to "Found" and the user gets a strike
        run_update("UPDATE claims SET status = 'Rejected' WHERE id = ?", (claim_id,))
        run_update("UPDATE items SET status = 'Found' WHERE id = ?", (claim_row["item_id"],))
        add_rejection(claim_row["claimant_id"])
        flash("Claim rejected. Item is open for claims again.", "ok")

    return redirect(url_for("admin"))


@app.route("/admin/item/<int:item_id>/returned", methods=["POST"])
@admin_required
def mark_returned(item_id):
    """Admin marks an item as Returned (handed back to its owner)."""
    item = fetch_one("SELECT * FROM items WHERE id = ?", (item_id,))
    if item is None:
        abort(404)

    # only a Claimed item (or a Lost item that was recovered) can be Returned
    if item["status"] == "Claimed" or item["status"] == "Lost":
        run_update("UPDATE items SET status = 'Returned' WHERE id = ?", (item_id,))
        flash("Item marked as Returned.", "ok")
    else:
        flash("Only Claimed or Lost items can be marked Returned.", "error")

    return redirect(url_for("admin"))


@app.route("/admin/item/<int:item_id>/delete", methods=["POST"])
@admin_required
def delete_item(item_id):
    """Admin deletes a post (and the claims made on it)."""
    run_update("DELETE FROM claims WHERE item_id = ?", (item_id,))
    run_update("DELETE FROM items WHERE id = ?", (item_id,))
    flash("Post deleted.", "ok")
    return redirect(url_for("admin"))


@app.route("/admin/user/<int:user_id>/unflag", methods=["POST"])
@admin_required
def unflag(user_id):
    """Admin reviews a flagged user and allows them to claim again."""
    run_update("UPDATE users SET flagged = 0, rejected_count = 0 WHERE id = ?", (user_id,))
    flash("User unflagged.", "ok")
    return redirect(url_for("admin"))


# ---------------------------------------------------------------------
# SECTION 8: START THE PROGRAM
# ---------------------------------------------------------------------
if __name__ == "__main__":
    init_db()                  # create tables the first time
    app.run(debug=True)        # start the web server
