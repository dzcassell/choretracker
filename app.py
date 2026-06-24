"""ChoreTracker — a simple web app for tracking one person's chores to earn money.

The "boss" unlocks boss mode with a password (default: dickbulger) via the gear tab.
In boss mode the boss can configure the pay rate and the tracked person's name,
add chores, mark chores complete/open, and grade completed work (1-5 stars).

Payout for a completed, graded chore = pay_rate * estimated_hours * (stars / 5).
"""

import os
import sqlite3
from functools import wraps

from flask import (
    Flask,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

# Store the DB on a path that can be backed by a Docker volume.
DB_PATH = os.environ.get("CHORETRACKER_DB", "/data/choretracker.db")
DEFAULT_BOSS_PASSWORD = "dickbulger"

app = Flask(__name__)
# Session signing key. Override in production via the SECRET_KEY env var.
app.secret_key = os.environ.get("SECRET_KEY", "change-me-in-production")


# --------------------------------------------------------------------------- #
# Database helpers
# --------------------------------------------------------------------------- #
def get_db():
    if "db" not in g:
        os.makedirs(os.path.dirname(DB_PATH) or ".", exist_ok=True)
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(exception):  # noqa: ARG001
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = get_db()
    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS settings (
            id            INTEGER PRIMARY KEY CHECK (id = 1),
            pay_rate      REAL    NOT NULL DEFAULT 10.0,
            person_name   TEXT    NOT NULL DEFAULT 'The Kid',
            boss_password TEXT    NOT NULL
        );

        CREATE TABLE IF NOT EXISTS chores (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            title       TEXT    NOT NULL,
            description TEXT    NOT NULL DEFAULT '',
            est_hours   REAL    NOT NULL DEFAULT 0,
            stars       INTEGER,                         -- 1-5, NULL until graded
            status      TEXT    NOT NULL DEFAULT 'open'  -- 'open' | 'complete'
        );
        """
    )
    # Seed the single settings row if it does not exist yet.
    row = db.execute("SELECT id FROM settings WHERE id = 1").fetchone()
    if row is None:
        db.execute(
            "INSERT INTO settings (id, pay_rate, person_name, boss_password) "
            "VALUES (1, ?, ?, ?)",
            (10.0, "The Kid", DEFAULT_BOSS_PASSWORD),
        )
    db.commit()


def get_settings():
    return get_db().execute("SELECT * FROM settings WHERE id = 1").fetchone()


# --------------------------------------------------------------------------- #
# Business logic
# --------------------------------------------------------------------------- #
def chore_payout(chore, pay_rate):
    """Dollars earned for a chore: 0 unless completed and graded."""
    if chore["status"] != "complete" or chore["stars"] is None:
        return 0.0
    return pay_rate * chore["est_hours"] * (chore["stars"] / 5.0)


def boss_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("boss"):
            flash("Boss mode required for that action.", "error")
            return redirect(url_for("index"))
        return view(*args, **kwargs)

    return wrapped


# --------------------------------------------------------------------------- #
# Routes
# --------------------------------------------------------------------------- #
@app.route("/")
def index():
    settings = get_settings()
    chores = get_db().execute(
        "SELECT * FROM chores ORDER BY status DESC, id DESC"
    ).fetchall()

    pay_rate = settings["pay_rate"]
    enriched = []
    total_earned = 0.0
    open_count = 0
    for c in chores:
        payout = chore_payout(c, pay_rate)
        total_earned += payout
        if c["status"] == "open":
            open_count += 1
        enriched.append({**dict(c), "payout": payout})

    return render_template(
        "index.html",
        settings=settings,
        chores=enriched,
        total_earned=total_earned,
        open_count=open_count,
        is_boss=session.get("boss", False),
    )


@app.route("/login", methods=["POST"])
def login():
    password = request.form.get("password", "")
    if password == get_settings()["boss_password"]:
        session["boss"] = True
        flash("Boss mode unlocked.", "success")
    else:
        flash("Wrong password.", "error")
    return redirect(url_for("index"))


@app.route("/logout", methods=["POST"])
def logout():
    session.pop("boss", None)
    flash("Boss mode locked.", "success")
    return redirect(url_for("index"))


@app.route("/settings", methods=["POST"])
@boss_required
def update_settings():
    db = get_db()
    try:
        pay_rate = float(request.form.get("pay_rate", "0"))
    except ValueError:
        flash("Pay rate must be a number.", "error")
        return redirect(url_for("index"))

    person_name = request.form.get("person_name", "").strip() or "The Kid"
    new_password = request.form.get("new_password", "").strip()

    if new_password:
        db.execute(
            "UPDATE settings SET pay_rate = ?, person_name = ?, boss_password = ? "
            "WHERE id = 1",
            (pay_rate, person_name, new_password),
        )
    else:
        db.execute(
            "UPDATE settings SET pay_rate = ?, person_name = ? WHERE id = 1",
            (pay_rate, person_name),
        )
    db.commit()
    flash("Settings saved.", "success")
    return redirect(url_for("index"))


@app.route("/chores/add", methods=["POST"])
@boss_required
def add_chore():
    title = request.form.get("title", "").strip()
    if not title:
        flash("A chore needs a title.", "error")
        return redirect(url_for("index"))

    description = request.form.get("description", "").strip()
    try:
        est_hours = float(request.form.get("est_hours", "0") or 0)
    except ValueError:
        est_hours = 0.0

    get_db().execute(
        "INSERT INTO chores (title, description, est_hours) VALUES (?, ?, ?)",
        (title, description, est_hours),
    )
    get_db().commit()
    flash("Chore added.", "success")
    return redirect(url_for("index"))


@app.route("/chores/<int:chore_id>/complete", methods=["POST"])
@boss_required
def complete_chore(chore_id):
    stars_raw = request.form.get("stars", "")
    stars = None
    if stars_raw:
        try:
            stars = max(1, min(5, int(stars_raw)))
        except ValueError:
            stars = None

    get_db().execute(
        "UPDATE chores SET status = 'complete', stars = ? WHERE id = ?",
        (stars, chore_id),
    )
    get_db().commit()
    flash("Chore marked complete.", "success")
    return redirect(url_for("index"))


@app.route("/chores/<int:chore_id>/grade", methods=["POST"])
@boss_required
def grade_chore(chore_id):
    try:
        stars = max(1, min(5, int(request.form.get("stars", "0"))))
    except ValueError:
        flash("Pick a star rating from 1 to 5.", "error")
        return redirect(url_for("index"))

    get_db().execute("UPDATE chores SET stars = ? WHERE id = ?", (stars, chore_id))
    get_db().commit()
    flash("Grade saved.", "success")
    return redirect(url_for("index"))


@app.route("/chores/<int:chore_id>/reopen", methods=["POST"])
@boss_required
def reopen_chore(chore_id):
    get_db().execute(
        "UPDATE chores SET status = 'open', stars = NULL WHERE id = ?", (chore_id,)
    )
    get_db().commit()
    flash("Chore reopened.", "success")
    return redirect(url_for("index"))


@app.route("/chores/<int:chore_id>/delete", methods=["POST"])
@boss_required
def delete_chore(chore_id):
    get_db().execute("DELETE FROM chores WHERE id = ?", (chore_id,))
    get_db().commit()
    flash("Chore deleted.", "success")
    return redirect(url_for("index"))


# Initialise the database at import time so it works under gunicorn too.
with app.app_context():
    init_db()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
