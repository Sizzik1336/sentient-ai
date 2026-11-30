import unittest

from app import app


class APITests(unittest.TestCase):
    def setUp(self):
        app.config["TESTING"] = True
        self.client = app.test_client()

    def test_status_endpoint(self):
        response = self.client.get("/api/status")
        self.assertEqual(response.status_code, 200)
        self.assertIn("status", response.get_json())

    def test_chat_requires_json_object(self):
        response = self.client.post("/api/chat", data="not json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("error", response.get_json())

    def test_chat_rejects_empty_message(self):
        response = self.client.post("/api/chat", json={"message": "  "})
        self.assertEqual(response.status_code, 400)

    def test_modify_rejects_empty_modification(self):
        response = self.client.post("/api/modify", json={"modification": ""})
        self.assertEqual(response.status_code, 400)

    def test_chat_rejects_oversized_message(self):
        response = self.client.post("/api/chat", json={"message": "x" * 4001})
        self.assertEqual(response.status_code, 413)


if __name__ == "__main__":
    unittest.main()
