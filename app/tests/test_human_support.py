import unittest
from unittest.mock import patch
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient

from auth import get_current_user
from human_support import save_interest_response
from main import app as main_app
from routes import router

test_app = FastAPI()
test_app.include_router(router)


class FakeCursor:
    def __init__(self, row):
        self.row = row
        self.query = None
        self.params = None

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    def execute(self, query, params=None):
        self.query = query
        self.params = params

    def fetchone(self):
        return self.row


class FakeConnection:
    def __init__(self, cursor):
        self.fake_cursor = cursor

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    def cursor(self):
        return self.fake_cursor


class HumanSupportRouteTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(test_app)

    def test_patient_interest_requires_sign_in(self):
        response = self.client.post(
            "/api/human-support/interest",
            json={
                "support_level": "conversation",
                "preferred_format": "phone",
                "price_band": "25_49",
            },
        )

        self.assertEqual(response.status_code, 401)

    @patch("routes.get_interest_response", return_value={"id": "response-id"})
    def test_patient_can_load_only_their_own_saved_response(self, get_response):
        user = {"id": uuid4(), "username": "patient", "display_name": "Patient", "role": "user"}
        test_app.dependency_overrides[get_current_user] = lambda: user
        try:
            response = self.client.get("/api/human-support/interest")
        finally:
            test_app.dependency_overrides.pop(get_current_user, None)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"response": {"id": "response-id"}})
        get_response.assert_called_once_with(user["id"])

    @patch("routes.save_interest_response", return_value={"id": "response-id"})
    def test_patient_interest_records_only_opted_in_email(self, save_response):
        user = {"id": uuid4(), "username": "patient", "display_name": "Patient", "role": "user"}
        test_app.dependency_overrides[get_current_user] = lambda: user
        try:
            response = self.client.post(
                "/api/human-support/interest",
                json={
                    "support_level": "document_review",
                    "preferred_format": "messaging",
                    "price_band": "50_99",
                    "wants_contact": True,
                    "contact_email": " Patient@Example.com ",
                },
            )
        finally:
            test_app.dependency_overrides.pop(get_current_user, None)

        self.assertEqual(response.status_code, 201)
        payload = save_response.call_args.args[1]
        self.assertEqual(payload["contact_email"], "patient@example.com")
        self.assertTrue(payload["wants_contact"])

    @patch("routes.save_interest_response")
    def test_patient_cannot_submit_email_without_contact_consent(self, save_response):
        user = {"id": uuid4(), "username": "patient", "display_name": "Patient", "role": "user"}
        test_app.dependency_overrides[get_current_user] = lambda: user
        try:
            response = self.client.post(
                "/api/human-support/interest",
                json={
                    "support_level": "conversation",
                    "preferred_format": "phone",
                    "price_band": "unsure",
                    "contact_email": "patient@example.com",
                },
            )
        finally:
            test_app.dependency_overrides.pop(get_current_user, None)

        self.assertEqual(response.status_code, 422)
        save_response.assert_not_called()

    @patch("routes.save_interest_response", return_value={"id": "response-id"})
    def test_patient_can_submit_without_sharing_email(self, save_response):
        user = {"id": uuid4(), "username": "patient", "display_name": "Patient", "role": "user"}
        test_app.dependency_overrides[get_current_user] = lambda: user
        try:
            response = self.client.post(
                "/api/human-support/interest",
                json={
                    "support_level": "conversation",
                    "preferred_format": "phone",
                    "price_band": "free_only",
                },
            )
        finally:
            test_app.dependency_overrides.pop(get_current_user, None)

        self.assertEqual(response.status_code, 201)
        payload = save_response.call_args.args[1]
        self.assertFalse(payload["wants_contact"])
        self.assertIsNone(payload["contact_email"])

    @patch("routes.create_advocate_application", return_value={"id": "application-id"})
    def test_advocate_application_is_public_and_normalizes_email(self, create_application):
        response = self.client.post("/api/advocate-applications", json=self.advocate_payload())

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json(), {"status": "received", "application_id": "application-id"})
        self.assertEqual(create_application.call_args.args[0]["email"], "advocate@example.com")

    @patch("routes.create_advocate_application")
    def test_advocate_application_requires_contact_consent(self, create_application):
        payload = self.advocate_payload()
        payload["contact_consent"] = False

        response = self.client.post("/api/advocate-applications", json=payload)

        self.assertEqual(response.status_code, 422)
        create_application.assert_not_called()

    @patch("routes.create_advocate_application")
    def test_advocate_application_rejects_invalid_email(self, create_application):
        payload = self.advocate_payload()
        payload["email"] = "not-an-email"

        response = self.client.post("/api/advocate-applications", json=payload)

        self.assertEqual(response.status_code, 422)
        create_application.assert_not_called()

    def test_non_admin_cannot_review_patient_interest(self):
        async def current_user():
            return {"id": uuid4(), "role": "user"}

        test_app.dependency_overrides[get_current_user] = current_user
        try:
            response = self.client.get("/api/admin/human-support/interest")
        finally:
            test_app.dependency_overrides.pop(get_current_user, None)

        self.assertEqual(response.status_code, 403)

    @patch("routes.update_advocate_application_status", return_value=True)
    def test_admin_can_update_advocate_application_status(self, update_status):
        async def current_user():
            return {"id": uuid4(), "role": "admin"}

        test_app.dependency_overrides[get_current_user] = current_user
        application_id = uuid4()
        try:
            response = self.client.patch(
                f"/api/admin/human-support/advocates/{application_id}",
                json={"status": "reviewing"},
            )
        finally:
            test_app.dependency_overrides.pop(get_current_user, None)

        self.assertEqual(response.status_code, 200)
        update_status.assert_called_once_with(application_id, "reviewing")

    def test_new_research_pages_are_served(self):
        client = TestClient(main_app)

        self.assertIn('id="human-support-panel"', client.get("/human-support/").text)
        self.assertIn('id="advocate-form"', client.get("/advocates/").text)
        pet_page = client.get("/pet/")
        self.assertEqual(pet_page.status_code, 200)
        self.assertIn('id="app-shell"', pet_page.text)
        self.assertIn('src="/static/app.js"', pet_page.text)
        vet_resources = client.get("/pet/vet-resources/")
        self.assertEqual(vet_resources.status_code, 200)
        self.assertIn("Trusted veterinary resources are on their way", vet_resources.text)
        pet_landing = client.get("/pet/landing/")
        self.assertEqual(pet_landing.status_code, 200)
        self.assertIn("A new kind of care companion", pet_landing.text)
        self.assertIn("pet-hero-art", pet_landing.text)
        self.assertIn("Human support interest", client.get("/admin/human-support/").text)

    def test_survey_upsert_clears_contact_details_without_consent(self):
        user_id = uuid4()
        cursor = FakeCursor(("response-id", user_id, 1, "conversation", "phone", "free_only", None, None, None, None))
        payload = {
            "support_level": "conversation",
            "preferred_format": "phone",
            "price_band": "free_only",
            "wants_contact": False,
            "contact_email": None,
        }

        with patch("human_support.get_db_connection", return_value=FakeConnection(cursor)):
            save_interest_response(user_id, payload)

        self.assertIn("ON CONFLICT (user_id) DO UPDATE", cursor.query)
        self.assertIsNone(cursor.params[5])
        self.assertFalse(cursor.params[6])

    @staticmethod
    def advocate_payload():
        return {
            "name": "Advocate Example",
            "email": " Advocate@Example.com ",
            "region": "New York",
            "timezone": "Eastern Time",
            "years_experience": 4,
            "credentials": "Patient advocacy training",
            "case_types": ["insurance_denial"],
            "support_services": ["consultation", "document_review"],
            "formats": ["phone", "video"],
            "availability_days": ["weekday"],
            "availability_times": ["afternoon"],
            "monthly_capacity": 5,
            "consultation_rate_usd": 75,
            "document_review_rate_usd": 45,
            "experience_summary": "Experience supporting patients with insurance questions.",
            "contact_consent": True,
        }


if __name__ == "__main__":
    unittest.main()
