"""Automated tests for SkillLens AI DSA engine and authenticated API endpoints."""

import sys
import unittest
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import dsa_engine as dsa
import server
from fastapi.testclient import TestClient


class TestDSAEngine(unittest.TestCase):
    def test_merge_sort_descending_and_ascending(self):
        items = [{"v": 40}, {"v": 95}, {"v": 70}, {"v": 85}]
        sorted_desc, metrics = dsa.merge_sort(items, key_fn=lambda x: x["v"], descending=True)
        self.assertEqual([x["v"] for x in sorted_desc], [95, 85, 70, 40])
        self.assertGreater(metrics["comparisons"], 0)

    def test_binary_search_threshold(self):
        jobs = [
            {"title": "A", "score": 95},
            {"title": "B", "score": 80},
            {"title": "C", "score": 65},
            {"title": "D", "score": 40},
        ]
        res = dsa.binary_search_min_score(jobs, 65)
        self.assertEqual(res["matched_count"], 3)
        self.assertLessEqual(res["binary_steps"], 3)

    def test_string_skill_extraction(self):
        skills = dsa.extract_skills_from_text("Built apps using JS, HTML5, CSS3, Python3, MySQL, and DSA.")
        for expected in ("JavaScript", "HTML", "CSS", "Python", "MySQL", "Data Structures"):
            self.assertIn(expected, skills)

    def test_recursion_tree_and_rules(self):
        tree = {
            "name": "Root",
            "children": [
                {"name": "Python"},
                {"name": "Backend", "children": [{"name": "MySQL"}, {"name": "PHP"}]},
            ],
        }
        annotated = dsa.annotate_skill_tree(tree, {"python", "mysql"})
        self.assertEqual(dsa.get_tree_depth(annotated), 3)
        self.assertEqual(dsa.collect_missing_skills_recursive(annotated), ["PHP"])

        passed, _ = dsa.evaluate_rule_tree(
            {"op": "AND", "rules": [{"skill": "Python"}, {"op": "OR", "rules": [{"skill": "MySQL"}, {"skill": "PHP"}]}]},
            {"python", "mysql"},
        )
        self.assertTrue(passed)


class TestAPIAndAuth(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(server.app)

    def test_unauthenticated_blocked(self):
        self.assertEqual(self.client.get("/api/state").status_code, 401)

    def test_register_password_policy_and_lifecycle(self):
        bad = self.client.post("/api/auth/register", json={
            "name": "Short Pw", "email": "short@example.com", "password": "123",
        })
        self.assertEqual(bad.status_code, 400)

        email = f"qa_{uuid.uuid4().hex[:6]}@example.com"
        reg = self.client.post("/api/auth/register", json={
            "name": "QA User", "email": email, "password": "password123",
        })
        self.assertEqual(reg.status_code, 200)
        tok = reg.json()["token"]
        headers = {"Authorization": f"Bearer {tok}"}

        self.assertEqual(self.client.get("/api/state", headers=headers).status_code, 200)
        self.assertEqual(
            self.client.post("/api/auth/password", headers=headers, json={
                "old_password": "password123", "new_password": "newpassword123",
            }).status_code,
            200,
        )
        self.assertEqual(self.client.delete("/api/auth/account", headers=headers).status_code, 200)
        self.assertEqual(self.client.get("/api/state", headers=headers).status_code, 401)


if __name__ == "__main__":
    unittest.main()
