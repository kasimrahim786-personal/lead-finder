"""Tests for Phase 2 features: Scheduler, CSV Import/Template, SendGrid Webhooks"""
import pytest
import requests
import os
import io
import csv

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', '').rstrip('/')

@pytest.fixture(scope="module")
def auth_token():
    resp = requests.post(f"{BASE_URL}/api/auth/login", json={"email": "test@test.com", "password": "test123"})
    assert resp.status_code == 200, f"Login failed: {resp.text}"
    return resp.json().get("token")

@pytest.fixture(scope="module")
def auth_headers(auth_token):
    return {"Authorization": f"Bearer {auth_token}"}

# Scheduler tests
class TestScheduler:
    def test_scheduler_status_returns_200(self, auth_headers):
        resp = requests.get(f"{BASE_URL}/api/scheduler/status", headers=auth_headers)
        assert resp.status_code == 200, f"Expected 200, got {resp.status_code}: {resp.text}"

    def test_scheduler_running_true(self, auth_headers):
        resp = requests.get(f"{BASE_URL}/api/scheduler/status", headers=auth_headers)
        data = resp.json()
        assert data.get("running") == True, f"Scheduler not running: {data}"

    def test_scheduler_has_jobs(self, auth_headers):
        resp = requests.get(f"{BASE_URL}/api/scheduler/status", headers=auth_headers)
        data = resp.json()
        assert isinstance(data.get("jobs"), list), f"No jobs list: {data}"
        assert len(data["jobs"]) > 0, f"Jobs list is empty: {data}"

# CSV Template tests
class TestCSVTemplate:
    def test_csv_template_returns_200(self, auth_headers):
        resp = requests.get(f"{BASE_URL}/api/leads/csv-template", headers=auth_headers)
        assert resp.status_code == 200, f"Expected 200, got {resp.status_code}: {resp.text}"

    def test_csv_template_content_type(self, auth_headers):
        resp = requests.get(f"{BASE_URL}/api/leads/csv-template", headers=auth_headers)
        assert "text/csv" in resp.headers.get("content-type", ""), f"Wrong content-type: {resp.headers}"

    def test_csv_template_has_correct_columns(self, auth_headers):
        resp = requests.get(f"{BASE_URL}/api/leads/csv-template", headers=auth_headers)
        content = resp.text
        reader = csv.reader(io.StringIO(content))
        headers = next(reader)
        expected_cols = ["First Name", "Last Name", "Email", "Phone", "Title", "Company", "Country"]
        for col in expected_cols:
            assert col in headers, f"Missing column '{col}' in template headers: {headers}"

# CSV Import tests
class TestCSVImport:
    def test_csv_import_returns_200(self, auth_headers):
        csv_content = "First Name,Last Name,Email,Phone,Title,Company,Country\nTest,Lead,testlead_import@test.com,1234567890,Engineer,TestCo,USA\n"
        files = {"file": ("test_leads.csv", csv_content.encode(), "text/csv")}
        resp = requests.post(f"{BASE_URL}/api/leads/import/csv", headers=auth_headers, files=files)
        assert resp.status_code == 200, f"Expected 200, got {resp.status_code}: {resp.text}"

    def test_csv_import_returns_count(self, auth_headers):
        csv_content = "First Name,Last Name,Email,Phone,Title,Company,Country\nTest2,Lead2,testlead2_import@test.com,1234567891,Manager,TestCo2,UK\n"
        files = {"file": ("test_leads.csv", csv_content.encode(), "text/csv")}
        resp = requests.post(f"{BASE_URL}/api/leads/import/csv", headers=auth_headers, files=files)
        data = resp.json()
        assert "count" in data, f"No count in response: {data}"
        assert data["count"] >= 1, f"Expected at least 1 imported: {data}"

    def test_csv_import_rejects_non_csv(self, auth_headers):
        files = {"file": ("test.txt", b"not a csv", "text/plain")}
        resp = requests.post(f"{BASE_URL}/api/leads/import/csv", headers=auth_headers, files=files)
        assert resp.status_code == 400, f"Expected 400, got {resp.status_code}: {resp.text}"

    def test_csv_import_sets_source(self, auth_headers):
        """Import a lead and verify source is csv_import"""
        unique_email = "source_check_csv@test.com"
        csv_content = f"First Name,Last Name,Email,Phone,Title,Company,Country\nSource,Check,{unique_email},555,Tester,SourceCo,US\n"
        files = {"file": ("test_leads.csv", csv_content.encode(), "text/csv")}
        resp = requests.post(f"{BASE_URL}/api/leads/import/csv", headers=auth_headers, files=files)
        assert resp.status_code == 200
        # Verify by fetching leads
        leads_resp = requests.get(f"{BASE_URL}/api/leads", headers=auth_headers)
        if leads_resp.status_code == 200:
            leads = leads_resp.json()
            imported = [l for l in leads if l.get("email") == unique_email]
            if imported:
                assert imported[0].get("source") == "csv_import", f"Wrong source: {imported[0]}"

# SendGrid Webhook tests
class TestSendGridWebhook:
    def test_webhook_returns_200(self):
        """Webhook doesn't require auth"""
        payload = [{"event": "open", "sg_message_id": "nonexistent", "timestamp": 1700000000}]
        resp = requests.post(f"{BASE_URL}/api/webhooks/sendgrid", json=payload)
        assert resp.status_code == 200, f"Expected 200, got {resp.status_code}: {resp.text}"

    def test_webhook_accepts_click_event(self):
        payload = [{"event": "click", "url": "https://example.com", "sg_message_id": "nonexistent2", "timestamp": 1700000001}]
        resp = requests.post(f"{BASE_URL}/api/webhooks/sendgrid", json=payload)
        assert resp.status_code == 200, f"Expected 200, got {resp.status_code}: {resp.text}"

    def test_webhook_accepts_empty_array(self):
        resp = requests.post(f"{BASE_URL}/api/webhooks/sendgrid", json=[])
        assert resp.status_code == 200, f"Expected 200, got {resp.status_code}: {resp.text}"
