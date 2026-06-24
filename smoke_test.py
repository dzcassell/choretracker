"""Quick end-to-end smoke test of ChoreTracker using Flask's test client."""
import os
import tempfile

os.environ["CHORETRACKER_DB"] = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["SECRET_KEY"] = "test"

import app as application  # noqa: E402

app = application.app
app.testing = True
c = app.test_client()

# 1. Anonymous landing page works.
r = c.get("/")
assert r.status_code == 200, r.status_code
assert b"ChoreTracker" in r.data
assert b"Configuration" not in r.data, "config should be hidden when not boss"
print("OK  anonymous index")

# 2. Boss action blocked without login.
r = c.post("/chores/add", data={"title": "X"}, follow_redirects=True)
assert b"Boss mode required" in r.data
print("OK  boss action blocked when locked")

# 3. Wrong then right password.
r = c.post("/login", data={"password": "nope"}, follow_redirects=True)
assert b"Wrong password" in r.data
r = c.post("/login", data={"password": "dickbulger"}, follow_redirects=True)
assert b"Boss mode unlocked" in r.data
print("OK  login")

# 4. Configure settings.
r = c.post("/settings", data={"person_name": "Timmy", "pay_rate": "20"},
           follow_redirects=True)
assert b"Settings saved" in r.data
assert b"Timmy" in r.data and b"20.00/hr" in r.data
print("OK  settings")

# 5. Add a 2-hour chore.
r = c.post("/chores/add", data={"title": "Mow lawn", "description": "Front + back",
                                "est_hours": "2"}, follow_redirects=True)
assert b"Mow lawn" in r.data
print("OK  add chore")

# 6. Complete with 4 stars -> 20 * 2 * 0.8 = $32.00
r = c.post("/chores/1/complete", data={"stars": "4"}, follow_redirects=True)
assert b"earned $32.00" in r.data, r.data.decode(errors="ignore")[:200]
assert b"$32.00" in r.data  # total earned
print("OK  payout math (4 stars, 2h, $20/hr = $32.00)")

# 7. Reopen clears grade and zeroes earnings.
r = c.post("/chores/1/reopen", data={}, follow_redirects=True)
assert b"reopened" in r.data
assert b"$0.00" in r.data
print("OK  reopen")

# 8. Complete ungraded -> earns $0 until graded, then grade -> 20*2*1.0=$40
c.post("/chores/1/complete", data={"stars": ""}, follow_redirects=True)
r = c.get("/")
assert b"Not graded yet" in r.data
r = c.post("/chores/1/grade", data={"stars": "5"}, follow_redirects=True)
assert b"earned $40.00" in r.data
print("OK  grade-later then grade (5 stars = $40.00)")

# 9. Delete + logout.
r = c.post("/chores/1/delete", data={}, follow_redirects=True)
assert b"Mow lawn" not in r.data
r = c.post("/logout", data={}, follow_redirects=True)
assert b"Boss mode locked" in r.data
print("OK  delete + logout")

print("\nALL SMOKE TESTS PASSED")
