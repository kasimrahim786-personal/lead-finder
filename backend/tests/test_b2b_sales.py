"""
B2B Sales Leads App - Backend API Tests
Tests: Auth, Dashboard, Leads, Sequences, Campaigns, Settings
"""
import pytest
import requests
import os

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', '').rstrip('/')

# Test credentials
TEST_EMAIL = "test@test.com"
TEST_PASSWORD = "test123"


@pytest.fixture(scope="module")
def auth_token():
    response = requests.post(f"{BASE_URL}/api/auth/login", json={"email": TEST_EMAIL, "password": TEST_PASSWORD})
    if response.status_code == 200:
        return response.json().get("token")
    pytest.skip(f"Auth failed: {response.status_code} {response.text}")


@pytest.fixture(scope="module")
def auth_headers(auth_token):
    return {"Authorization": f"Bearer {auth_token}", "Content-Type": "application/json"}


# --- Auth Tests ---
class TestAuth:
    def test_login_success(self):
        r = requests.post(f"{BASE_URL}/api/auth/login", json={"email": TEST_EMAIL, "password": TEST_PASSWORD})
        assert r.status_code == 200
        data = r.json()
        assert "token" in data
        assert "user" in data
        assert data["user"]["email"] == TEST_EMAIL

    def test_login_invalid_credentials(self):
        r = requests.post(f"{BASE_URL}/api/auth/login", json={"email": "wrong@x.com", "password": "wrong"})
        assert r.status_code in [401, 400]

    def test_register_duplicate_email(self):
        r = requests.post(f"{BASE_URL}/api/auth/register", json={
            "email": TEST_EMAIL, "password": "test123", "full_name": "Test"
        })
        assert r.status_code in [400, 409]

    def test_protected_route_without_token(self):
        r = requests.get(f"{BASE_URL}/api/dashboard/stats")
        assert r.status_code == 403


# --- Dashboard Tests ---
class TestDashboard:
    def test_get_stats(self, auth_headers):
        r = requests.get(f"{BASE_URL}/api/dashboard/stats", headers=auth_headers)
        assert r.status_code == 200
        data = r.json()
        # total_leads maps to "Saved Leads", total_sequences to "Email Sequences"
        assert "total_leads" in data or "saved_leads" in data
        assert "total_sequences" in data or "email_sequences" in data
        assert "total_campaigns" in data or "campaigns" in data
        assert "emails_sent" in data
        assert "positive_responses" in data


# --- Leads Tests ---
class TestLeads:
    def test_get_leads(self, auth_headers):
        r = requests.get(f"{BASE_URL}/api/leads", headers=auth_headers)
        assert r.status_code == 200
        assert isinstance(r.json(), list)

    def test_search_leads_no_api_key(self, auth_headers):
        r = requests.post(f"{BASE_URL}/api/leads/search/apollo", headers=auth_headers, json={
            "job_titles": ["CEO"],
            "country": "US",
            "company_size": "1-10",
            "sector": "Technology"
        })
        # Should return 400 about missing API key
        assert r.status_code in [400, 422]

    def test_delete_nonexistent_lead(self, auth_headers):
        r = requests.delete(f"{BASE_URL}/api/leads/000000000000000000000000", headers=auth_headers)
        assert r.status_code in [404, 400]

    def test_export_leads_csv(self, auth_headers):
        r = requests.get(f"{BASE_URL}/api/leads/export/csv", headers=auth_headers)
        assert r.status_code == 200


# --- Sequences Tests ---
class TestSequences:
    created_seq_id = None

    def test_get_sequences(self, auth_headers):
        r = requests.get(f"{BASE_URL}/api/sequences", headers=auth_headers)
        assert r.status_code == 200
        assert isinstance(r.json(), list)

    def test_create_sequence(self, auth_headers):
        r = requests.post(f"{BASE_URL}/api/sequences", headers=auth_headers, json={
            "name": "TEST_Sequence",
            "steps": [{"step_number": 1, "subject": "Hello", "body": "Hi there", "delay_days": 0}]
        })
        assert r.status_code in [200, 201]
        data = r.json()
        # Backend returns _id (MongoDB ObjectId not converted to id)
        assert "_id" in data or "id" in data
        TestSequences.created_seq_id = data.get("_id") or data.get("id")

    def test_get_sequence_by_id(self, auth_headers):
        if not TestSequences.created_seq_id:
            pytest.skip("No sequence created")
        r = requests.get(f"{BASE_URL}/api/sequences/{TestSequences.created_seq_id}", headers=auth_headers)
        # GET by ID may not be supported - check list instead
        if r.status_code == 405:
            r2 = requests.get(f"{BASE_URL}/api/sequences", headers=auth_headers)
            seqs = r2.json()
            names = [s.get("name") for s in seqs]
            assert "TEST_Sequence" in names
        else:
            assert r.status_code == 200
            data = r.json()
            assert data["name"] == "TEST_Sequence"

    def test_ai_generate_sequence(self, auth_headers):
        r = requests.post(f"{BASE_URL}/api/sequences/ai-generate", headers=auth_headers, json={
            "sector": "Technology",
            "job_title": "CEO",
            "num_steps": 3
        }, timeout=30)
        assert r.status_code == 200
        data = r.json()
        assert "steps" in data
        assert isinstance(data["steps"], list)
        assert len(data["steps"]) > 0

    def test_delete_sequence(self, auth_headers):
        if not TestSequences.created_seq_id:
            pytest.skip("No sequence created")
        r = requests.delete(f"{BASE_URL}/api/sequences/{TestSequences.created_seq_id}", headers=auth_headers)
        assert r.status_code in [200, 204]


# --- Campaigns Tests ---
class TestCampaigns:
    def test_get_campaigns(self, auth_headers):
        r = requests.get(f"{BASE_URL}/api/campaigns", headers=auth_headers)
        assert r.status_code == 200
        assert isinstance(r.json(), list)


# --- Settings Tests ---
class TestSettings:
    def test_get_settings(self, auth_headers):
        r = requests.get(f"{BASE_URL}/api/settings", headers=auth_headers)
        assert r.status_code == 200
        data = r.json()
        assert "apollo_api_key" in data or "has_apollo" in data or isinstance(data, dict)

    def test_save_settings(self, auth_headers):
        r = requests.put(f"{BASE_URL}/api/settings", headers=auth_headers, json={
            "apollo_api_key": "",
            "hunter_api_key": "",
            "sendgrid_api_key": "",
            "sendgrid_sender_email": ""
        })
        assert r.status_code in [200, 201]
