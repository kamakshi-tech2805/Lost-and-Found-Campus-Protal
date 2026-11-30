"""TEST CASES for the Lost and Found Campus Portal.

Each test pretends to be a user (using Flask's test client), performs
some actions and then checks that the result is what we expect.
A temporary database is created for every test, so tests never affect
the real portal.db file.

Run:  python test_app.py -v
"""
import os
import tempfile
import unittest

import app as portal


class PortalTests(unittest.TestCase):
    def setUp(self):
        """Runs before EVERY test: create a fresh empty temporary database."""
        fd, self.path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        portal.app.config["DATABASE"] = self.path
        portal.app.config["TESTING"] = True
        portal.init_db()
        self.c = portal.app.test_client()

    def tearDown(self):
        """Runs after EVERY test: delete the temporary database."""
        os.remove(self.path)

    # ---- helper functions used by the tests ----
    def register(self, name, email, pw="secret1"):
        return self.c.post("/register", data=dict(name=name, email=email, password=pw),
                           follow_redirects=True)

    def login(self, email, pw="secret1"):
        return self.c.post("/login", data=dict(email=email, password=pw), follow_redirects=True)

    def logout(self):
        self.c.get("/logout")

    def post(self, typ, title="Black Wallet", cat="Wallet", loc="Library",
             date="2026-11-10", secret="", desc="d"):
        return self.c.post("/post", data=dict(type=typ, title=title, category=cat, location=loc,
                           item_date=date, description=desc, secret_detail=secret),
                           follow_redirects=True)

    def db(self, sql, args=()):
        """Read rows directly from the database to check what was saved."""
        import sqlite3
        con = sqlite3.connect(self.path)
        con.row_factory = sqlite3.Row
        r = con.execute(sql, args).fetchall()
        con.close()
        return r

    def setup_found_item(self):
        """A finder registers and posts a Found item (secret: 'Red keychain'). Returns the item id."""
        self.register("Finder", "f@x.com"); self.login("f@x.com")
        self.post("Found", secret="Red keychain")
        self.logout()
        return self.db("SELECT id FROM items")[0]["id"]

    # ---- TC1-TC3: accounts ----
    def test_01_register_success(self):
        """TC1: a new user can register -> success message shown."""
        r = self.register("Asha", "asha@x.com")
        self.assertIn(b"Registration successful", r.data)

    def test_02_duplicate_email_rejected(self):
        """TC2: registering the same email twice is not allowed."""
        self.register("Asha", "asha@x.com")
        r = self.register("Asha2", "asha@x.com")
        self.assertIn(b"already registered", r.data)

    def test_03_wrong_password_login_fails(self):
        """TC3: login with a wrong password shows an error."""
        self.register("Asha", "asha@x.com")
        r = self.login("asha@x.com", "wrongpass")
        self.assertIn(b"Invalid email or password", r.data)

    # ---- TC4-TC5: posting validation ----
    def test_04_post_with_empty_title_rejected(self):
        """TC4: posting an item with an empty title is rejected and nothing is saved."""
        self.register("Asha", "asha@x.com"); self.login("asha@x.com")
        r = self.post("Lost", title="")
        self.assertIn(b"required", r.data)
        self.assertEqual(len(self.db("SELECT * FROM items")), 0)

    def test_05_found_item_requires_secret_detail(self):
        """TC5: a Found item cannot be posted without a secret detail."""
        self.register("Asha", "asha@x.com"); self.login("asha@x.com")
        r = self.post("Found", secret="")
        self.assertIn(b"secret detail is required", r.data)

    # ---- TC6-TC7: search ----
    def test_06_search_by_category_returns_item(self):
        """TC6: filtering by category shows the matching item."""
        self.register("Asha", "asha@x.com"); self.login("asha@x.com")
        self.post("Lost", title="Blue Bottle", cat="Bottle")
        r = self.c.get("/?category=Bottle")
        self.assertIn(b"Blue Bottle", r.data)

    def test_07_search_with_no_result(self):
        """TC7: searching for something that does not exist shows 'No items found'."""
        r = self.c.get("/?q=nothingmatches")
        self.assertIn(b"No items found", r.data)

    # ---- TC8-TC9: matching ----
    def test_08_possible_match_within_7_days(self):
        """TC8: Lost and Found items (same category and location, 4 days apart) are suggested as a match."""
        self.register("A", "a@x.com"); self.login("a@x.com")
        self.post("Found", title="Found Wallet", secret="s", date="2026-11-10")
        self.post("Lost", title="Lost Wallet", date="2026-11-14")
        lost_id = self.db("SELECT id FROM items WHERE type='Lost'")[0]["id"]
        r = self.c.get(f"/item/{lost_id}")
        self.assertIn(b"Found Wallet", r.data)

    def test_09_no_match_when_dates_over_7_days_or_other_location(self):
        """TC9: no match when the dates are more than 7 days apart or the location is different."""
        self.register("A", "a@x.com"); self.login("a@x.com")
        self.post("Found", title="Found Wallet", secret="s", date="2026-11-01")
        self.post("Lost", title="Lost Wallet", date="2026-11-20")
        self.post("Lost", title="Lost Wallet 2", loc="Canteen", date="2026-11-02")
        for row in self.db("SELECT id FROM items WHERE type='Lost'"):
            r = self.c.get(f"/item/{row['id']}")
            self.assertIn(b"No possible matches", r.data)

    # ---- TC10-TC11: claim + secret privacy ----
    def test_10_claim_changes_status_to_under_review(self):
        """TC10: submitting a claim changes the item status to 'Under Review'."""
        iid = self.setup_found_item()
        self.register("Owner", "o@x.com"); self.login("o@x.com")
        self.c.post(f"/item/{iid}/claim", data=dict(answer="red keychain"))
        self.assertEqual(self.db("SELECT status FROM items")[0]["status"], "Under Review")

    def test_11_secret_detail_hidden_from_students(self):
        """TC11: the secret detail is never shown to other students."""
        iid = self.setup_found_item()
        self.register("Owner", "o@x.com"); self.login("o@x.com")
        r = self.c.get(f"/item/{iid}")
        self.assertNotIn(b"Red keychain", r.data)

    # ---- TC12-TC14: admin decisions, flagging ----
    def test_12_approve_then_return_flow(self):
        """TC12: admin approves the claim (Claimed), then marks it Returned."""
        iid = self.setup_found_item()
        self.register("Owner", "o@x.com"); self.login("o@x.com")
        self.c.post(f"/item/{iid}/claim", data=dict(answer="Red keychain")); self.logout()
        self.login("admin@campus.edu", "admin123")
        cid = self.db("SELECT id FROM claims")[0]["id"]
        self.c.post(f"/admin/claim/{cid}/approve")
        self.assertEqual(self.db("SELECT status FROM items")[0]["status"], "Claimed")
        self.c.post(f"/admin/item/{iid}/returned")
        self.assertEqual(self.db("SELECT status FROM items")[0]["status"], "Returned")

    def test_13_reject_restores_found_and_counts(self):
        """TC13: rejecting a claim sets the item back to 'Found' and adds 1 to the user's rejected count."""
        iid = self.setup_found_item()
        self.register("Liar", "l@x.com"); self.login("l@x.com")
        self.c.post(f"/item/{iid}/claim", data=dict(answer="blue pen")); self.logout()
        self.login("admin@campus.edu", "admin123")
        cid = self.db("SELECT id FROM claims")[0]["id"]
        self.c.post(f"/admin/claim/{cid}/reject")
        self.assertEqual(self.db("SELECT status FROM items")[0]["status"], "Found")
        self.assertEqual(self.db("SELECT rejected_count FROM users WHERE email='l@x.com'")[0][0], 1)

    def test_14_three_rejections_flag_and_block_user(self):
        """TC14: after 3 rejected claims the user is flagged and can no longer claim."""
        iid = self.setup_found_item()
        self.register("Liar", "l@x.com")
        for _ in range(3):
            self.login("l@x.com")
            self.c.post(f"/item/{iid}/claim", data=dict(answer="wrong")); self.logout()
            self.login("admin@campus.edu", "admin123")
            cid = self.db("SELECT id FROM claims WHERE status='Pending'")[0]["id"]
            self.c.post(f"/admin/claim/{cid}/reject"); self.logout()
        self.assertEqual(self.db("SELECT flagged FROM users WHERE email='l@x.com'")[0][0], 1)
        self.login("l@x.com")
        r = self.c.post(f"/item/{iid}/claim", data=dict(answer="again"), follow_redirects=True)
        self.assertIn(b"flagged", r.data)
        self.assertEqual(self.db("SELECT COUNT(*) FROM claims")[0][0], 3)

    # ---- TC15: access control ----
    def test_15_student_cannot_open_admin_page(self):
        """TC15: a normal student gets a 403 (Forbidden) error on the admin page."""
        self.register("Asha", "asha@x.com"); self.login("asha@x.com")
        self.assertEqual(self.c.get("/admin").status_code, 403)


if __name__ == "__main__":
    unittest.main()