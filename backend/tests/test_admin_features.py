"""
Tests for Admin Role System
Features: Admin login, admin endpoints, role-based access control, user management
"""
import pytest
import requests
import os

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', '').rstrip('/')

# Test credentials
ADMIN_EMAIL = "kasimrahim@gmail.com"
ADMIN_PASSWORD = "admin123"
REGULAR_EMAIL = "test@test.com"
REGULAR_PASSWORD = "test123"


@pytest.fixture(scope="module")
def admin_token():
    """Get auth token for admin user"""
    resp = requests.post(f"{BASE_URL}/api/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
    if resp.status_code == 200:
        return resp.json().get("token")
    pytest.skip(f"Admin login failed: {resp.status_code} {resp.text}")


@pytest.fixture(scope="module")
def admin_headers(admin_token):
    return {"Authorization": f"Bearer {admin_token}", "Content-Type": "application/json"}


@pytest.fixture(scope="module")
def regular_token():
    """Get auth token for regular user"""
    resp = requests.post(f"{BASE_URL}/api/auth/login", json={"email": REGULAR_EMAIL, "password": REGULAR_PASSWORD})
    if resp.status_code == 200:
        return resp.json().get("token")
    pytest.skip(f"Regular user login failed: {resp.status_code} {resp.text}")


@pytest.fixture(scope="module")
def regular_headers(regular_token):
    return {"Authorization": f"Bearer {regular_token}", "Content-Type": "application/json"}


# --- Auth Tests with Role ---
class TestAuthWithRole:
    """Test that login and /me endpoints return role field"""
    
    def test_admin_login_returns_role_admin(self):
        """Admin login should return role=admin in response"""
        resp = requests.post(f"{BASE_URL}/api/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
        assert resp.status_code == 200, f"Admin login failed: {resp.status_code} {resp.text}"
        data = resp.json()
        assert "user" in data, "No user field in login response"
        assert "role" in data["user"], "No role field in user data"
        assert data["user"]["role"] == "admin", f"Expected admin role, got {data['user'].get('role')}"

    def test_regular_login_returns_role_user(self):
        """Regular user login should return role=user in response"""
        resp = requests.post(f"{BASE_URL}/api/auth/login", json={"email": REGULAR_EMAIL, "password": REGULAR_PASSWORD})
        assert resp.status_code == 200, f"Regular user login failed: {resp.status_code} {resp.text}"
        data = resp.json()
        assert "user" in data, "No user field in login response"
        assert "role" in data["user"], "No role field in user data"
        assert data["user"]["role"] == "user", f"Expected user role, got {data['user'].get('role')}"

    def test_admin_me_endpoint_returns_role(self, admin_headers):
        """/api/auth/me should return role for admin user"""
        resp = requests.get(f"{BASE_URL}/api/auth/me", headers=admin_headers)
        assert resp.status_code == 200, f"/me failed: {resp.status_code} {resp.text}"
        data = resp.json()
        assert "role" in data, f"No role in /me response: {data}"
        assert data["role"] == "admin", f"Expected admin, got {data.get('role')}"

    def test_regular_me_endpoint_returns_role(self, regular_headers):
        """/api/auth/me should return role for regular user"""
        resp = requests.get(f"{BASE_URL}/api/auth/me", headers=regular_headers)
        assert resp.status_code == 200, f"/me failed: {resp.status_code} {resp.text}"
        data = resp.json()
        assert "role" in data, f"No role in /me response: {data}"
        assert data["role"] == "user", f"Expected user, got {data.get('role')}"


# --- Admin Stats Endpoint Tests ---
class TestAdminStats:
    """Test GET /api/admin/stats endpoint"""
    
    def test_admin_stats_returns_200_for_admin(self, admin_headers):
        """Admin user should be able to access /api/admin/stats"""
        resp = requests.get(f"{BASE_URL}/api/admin/stats", headers=admin_headers)
        assert resp.status_code == 200, f"Admin stats failed: {resp.status_code} {resp.text}"

    def test_admin_stats_returns_correct_fields(self, admin_headers):
        """Stats should return total_users, total_leads, total_campaigns, total_sequences, total_emails_sent"""
        resp = requests.get(f"{BASE_URL}/api/admin/stats", headers=admin_headers)
        data = resp.json()
        expected_fields = ["total_users", "total_leads", "total_campaigns", "total_sequences", "total_emails_sent"]
        for field in expected_fields:
            assert field in data, f"Missing field '{field}' in admin stats: {data}"
            assert isinstance(data[field], int), f"Field {field} should be int, got {type(data[field])}"

    def test_admin_stats_returns_403_for_regular_user(self, regular_headers):
        """Regular user should get 403 when accessing admin stats"""
        resp = requests.get(f"{BASE_URL}/api/admin/stats", headers=regular_headers)
        assert resp.status_code == 403, f"Expected 403 for regular user, got {resp.status_code}"


# --- Admin Users Endpoint Tests ---
class TestAdminUsers:
    """Test GET /api/admin/users endpoint"""
    
    def test_admin_users_returns_200_for_admin(self, admin_headers):
        """Admin user should be able to access /api/admin/users"""
        resp = requests.get(f"{BASE_URL}/api/admin/users", headers=admin_headers)
        assert resp.status_code == 200, f"Admin users failed: {resp.status_code} {resp.text}"

    def test_admin_users_returns_list(self, admin_headers):
        """Users endpoint should return a list"""
        resp = requests.get(f"{BASE_URL}/api/admin/users", headers=admin_headers)
        data = resp.json()
        assert isinstance(data, list), f"Expected list, got {type(data)}"

    def test_admin_users_contains_required_fields(self, admin_headers):
        """Each user should have id, email, role, leads_count, sequences_count, campaigns_count"""
        resp = requests.get(f"{BASE_URL}/api/admin/users", headers=admin_headers)
        data = resp.json()
        assert len(data) > 0, "No users returned"
        user = data[0]
        expected_fields = ["id", "email", "role", "leads_count", "sequences_count", "campaigns_count", 
                          "has_apollo", "has_hunter", "has_sendgrid"]
        for field in expected_fields:
            assert field in user, f"Missing field '{field}' in user data: {user}"

    def test_admin_users_returns_403_for_regular_user(self, regular_headers):
        """Regular user should get 403 when accessing admin users"""
        resp = requests.get(f"{BASE_URL}/api/admin/users", headers=regular_headers)
        assert resp.status_code == 403, f"Expected 403 for regular user, got {resp.status_code}"


# --- Admin User Activity Endpoint Tests ---
class TestAdminUserActivity:
    """Test GET /api/admin/users/{user_id}/activity endpoint"""
    
    def test_admin_activity_returns_200(self, admin_headers):
        """Admin should be able to view user activity"""
        # First get a user id
        users_resp = requests.get(f"{BASE_URL}/api/admin/users", headers=admin_headers)
        if users_resp.status_code != 200 or not users_resp.json():
            pytest.skip("No users to test activity")
        user_id = users_resp.json()[0]["id"]
        
        resp = requests.get(f"{BASE_URL}/api/admin/users/{user_id}/activity", headers=admin_headers)
        assert resp.status_code == 200, f"Activity failed: {resp.status_code} {resp.text}"

    def test_admin_activity_contains_required_data(self, admin_headers):
        """Activity should contain user info, recent_leads, sequences, campaigns"""
        users_resp = requests.get(f"{BASE_URL}/api/admin/users", headers=admin_headers)
        if users_resp.status_code != 200 or not users_resp.json():
            pytest.skip("No users to test activity")
        user_id = users_resp.json()[0]["id"]
        
        resp = requests.get(f"{BASE_URL}/api/admin/users/{user_id}/activity", headers=admin_headers)
        data = resp.json()
        assert "user" in data, f"No user info in activity: {data}"
        assert "recent_leads" in data, f"No recent_leads in activity: {data}"
        assert "sequences" in data, f"No sequences in activity: {data}"
        assert "campaigns" in data, f"No campaigns in activity: {data}"

    def test_admin_activity_returns_403_for_regular_user(self, regular_headers, admin_headers):
        """Regular user should get 403 when accessing activity endpoint"""
        users_resp = requests.get(f"{BASE_URL}/api/admin/users", headers=admin_headers)
        if users_resp.status_code != 200 or not users_resp.json():
            pytest.skip("No users to test activity")
        user_id = users_resp.json()[0]["id"]
        
        resp = requests.get(f"{BASE_URL}/api/admin/users/{user_id}/activity", headers=regular_headers)
        assert resp.status_code == 403, f"Expected 403 for regular user, got {resp.status_code}"


# --- Dashboard Access Tests ---
class TestDashboardAccess:
    """Test that dashboard works for both admin and regular users"""
    
    def test_dashboard_works_for_admin(self, admin_headers):
        """Admin should access dashboard normally"""
        resp = requests.get(f"{BASE_URL}/api/dashboard/stats", headers=admin_headers)
        assert resp.status_code == 200, f"Dashboard failed for admin: {resp.status_code}"

    def test_dashboard_works_for_regular_user(self, regular_headers):
        """Regular user should access dashboard normally"""
        resp = requests.get(f"{BASE_URL}/api/dashboard/stats", headers=regular_headers)
        assert resp.status_code == 200, f"Dashboard failed for regular user: {resp.status_code}"
