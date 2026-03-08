#!/usr/bin/env python3

import requests
import sys
import json
import io
import openpyxl
from datetime import datetime

class B2BLeadsAPITester:
    def __init__(self, base_url="https://batch-mail-trigger.preview.emergentagent.com/api"):
        self.base_url = base_url
        self.token = None
        self.tests_run = 0
        self.tests_passed = 0
        self.session = requests.Session()

    def run_test(self, name, method, endpoint, expected_status, data=None, files=None):
        """Run a single API test"""
        url = f"{self.base_url}/{endpoint}"
        headers = {'Content-Type': 'application/json'}
        if self.token:
            headers['Authorization'] = f'Bearer {self.token}'
        
        # Remove Content-Type for file uploads
        if files:
            headers.pop('Content-Type', None)

        self.tests_run += 1
        print(f"\n🔍 Testing {name}...")
        print(f"   URL: {url}")
        
        try:
            if method == 'GET':
                response = self.session.get(url, headers=headers)
            elif method == 'POST':
                if files:
                    response = self.session.post(url, files=files, headers=headers)
                else:
                    response = self.session.post(url, json=data, headers=headers)
            elif method == 'DELETE':
                response = self.session.delete(url, headers=headers)

            success = response.status_code == expected_status
            if success:
                self.tests_passed += 1
                print(f"✅ Passed - Status: {response.status_code}")
                try:
                    response_data = response.json() if response.content else {}
                    if response_data:
                        print(f"   Response: {json.dumps(response_data, indent=2)[:200]}...")
                except:
                    print(f"   Response: Non-JSON content (length: {len(response.content)} bytes)")
            else:
                print(f"❌ Failed - Expected {expected_status}, got {response.status_code}")
                print(f"   Response: {response.text[:500]}")

            return success, response.json() if response.content and 'application/json' in response.headers.get('content-type', '') else {}

        except Exception as e:
            print(f"❌ Failed - Error: {str(e)}")
            return False, {}

    def test_login(self):
        """Test login with provided credentials"""
        print("\n=== AUTHENTICATION TESTS ===")
        success, response = self.run_test(
            "User Login",
            "POST",
            "auth/login",
            200,
            data={
                "email": "test@example.com",
                "password": "Test123!"
            }
        )
        if success and 'token' in response:
            self.token = response['token']
            print(f"   🔑 Token obtained: {self.token[:20]}...")
            return True
        return False

    def test_register(self):
        """Test user registration (backup if login fails)"""
        success, response = self.run_test(
            "User Registration",
            "POST",
            "auth/register",
            200,
            data={
                "email": "test@example.com",
                "password": "Test123!",
                "full_name": "Test User"
            }
        )
        if success and 'token' in response:
            self.token = response['token']
            print(f"   🔑 Token obtained from registration: {self.token[:20]}...")
            return True
        return False

    def test_get_me(self):
        """Test get current user info"""
        success, response = self.run_test(
            "Get Current User",
            "GET",
            "auth/me",
            200
        )
        return success

    def create_test_xlsx_file(self):
        """Create a test XLSX file with sample lead data"""
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Test Leads"
        
        # Headers
        headers = ["Name", "Email", "Phone", "Country Code", "Title", "Company", "Country", "Industry"]
        for col, header in enumerate(headers, 1):
            ws.cell(row=1, column=col, value=header)
        
        # Sample data
        test_data = [
            ["John Doe", "john.doe@testcompany.com", "1234567890", "+1", "CEO", "Test Company", "United States", "IT / Technology"],
            ["Jane Smith", "jane.smith@example.org", "9876543210", "+44", "CTO", "Example Corp", "United Kingdom", "Manufacturing"],
            ["Bob Johnson", "bob@startup.co", "5555555555", "+1", "Founder", "Startup Co", "Canada", "Healthcare"]
        ]
        
        for row_idx, row_data in enumerate(test_data, 2):
            for col_idx, value in enumerate(row_data, 1):
                ws.cell(row=row_idx, column=col_idx, value=value)
        
        # Save to BytesIO
        xlsx_buffer = io.BytesIO()
        wb.save(xlsx_buffer)
        xlsx_buffer.seek(0)
        return xlsx_buffer

    def test_xlsx_template_download(self):
        """Test XLSX template download endpoint"""
        print("\n=== XLSX TEMPLATE TESTS ===")
        success, _ = self.run_test(
            "Download XLSX Template",
            "GET",
            "leads/xlsx-template",
            200
        )
        return success

    def test_csv_template_download(self):
        """Test CSV template download endpoint"""
        print("\n=== CSV TEMPLATE TESTS ===")
        success, _ = self.run_test(
            "Download CSV Template",
            "GET",
            "leads/csv-template",
            200
        )
        return success

    def test_xlsx_import(self):
        """Test XLSX file import"""
        print("\n=== XLSX IMPORT TESTS ===")
        
        # Create test XLSX file
        xlsx_file = self.create_test_xlsx_file()
        
        # Test XLSX import
        files = {'file': ('test_leads.xlsx', xlsx_file, 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')}
        success, response = self.run_test(
            "Import XLSX File",
            "POST",
            "leads/import/xlsx",
            200,
            files=files
        )
        
        if success:
            expected_count = 3  # We created 3 test leads
            actual_count = response.get('count', 0)
            if actual_count == expected_count:
                print(f"   ✅ Correct number of leads imported: {actual_count}")
            else:
                print(f"   ⚠️  Expected {expected_count} leads, got {actual_count}")
        
        return success

    def test_leads_retrieval(self):
        """Test retrieving saved leads"""
        print("\n=== LEADS RETRIEVAL TESTS ===")
        success, response = self.run_test(
            "Get Saved Leads",
            "GET",
            "leads",
            200
        )
        
        if success:
            leads_count = len(response) if isinstance(response, list) else 0
            print(f"   📊 Found {leads_count} saved leads")
            
            # Check if we have leads from XLSX import
            xlsx_leads = [lead for lead in response if lead.get('source') == 'xlsx_import'] if isinstance(response, list) else []
            print(f"   📊 XLSX imported leads: {len(xlsx_leads)}")
            
            # Check for proper country code + phone combination
            for i, lead in enumerate(xlsx_leads[:2]):  # Check first 2 leads
                phone = lead.get('phone', '')
                if phone.startswith('+1') or phone.startswith('+44'):
                    print(f"   ✅ Lead {i+1}: Country code properly combined with phone: {phone}")
                else:
                    print(f"   ⚠️  Lead {i+1}: Phone format might be incorrect: {phone}")
        
        return success

    def test_leads_export_csv(self):
        """Test exporting leads to CSV"""
        print("\n=== LEADS EXPORT TESTS ===")
        success, _ = self.run_test(
            "Export Leads CSV",
            "GET",
            "leads/export/csv",
            200
        )
        return success

    def test_dashboard_stats(self):
        """Test dashboard statistics"""
        print("\n=== DASHBOARD TESTS ===")
        success, response = self.run_test(
            "Get Dashboard Stats",
            "GET",
            "dashboard/stats",
            200
        )
        
        if success:
            print(f"   📊 Dashboard Stats:")
            print(f"      - Total Leads: {response.get('total_leads', 0)}")
            print(f"      - Total Sequences: {response.get('total_sequences', 0)}")
            print(f"      - Total Campaigns: {response.get('total_campaigns', 0)}")
            print(f"      - Emails Sent: {response.get('emails_sent', 0)}")
            print(f"      - Positive Responses: {response.get('positive_responses', 0)}")
        
        return success

    def test_invalid_xlsx_file(self):
        """Test error handling for invalid file types"""
        print("\n=== ERROR HANDLING TESTS ===")
        
        # Test with non-XLSX file
        invalid_file = io.BytesIO(b"This is not an XLSX file")
        files = {'file': ('fake.xlsx', invalid_file, 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')}
        
        success, response = self.run_test(
            "Invalid XLSX File Upload",
            "POST",
            "leads/import/xlsx",
            400,  # Should return 400 for invalid file
            files=files
        )
        return success

def main():
    print("🚀 Starting B2B Sales Leads API Tests")
    print(f"⏰ Test started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    # Initialize tester
    tester = B2BLeadsAPITester()
    
    # Test sequence
    test_results = {
        "authentication": False,
        "xlsx_template": False,
        "csv_template": False,
        "xlsx_import": False,
        "leads_retrieval": False,
        "leads_export": False,
        "dashboard_stats": False,
        "error_handling": False
    }
    
    # Authentication (try login first, then registration if needed)
    if not tester.test_login():
        print("   🔄 Login failed, attempting registration...")
        if not tester.test_register():
            print("❌ Authentication failed completely, stopping tests")
            return 1
    
    test_results["authentication"] = tester.test_get_me()
    
    # Template downloads (don't require auth)
    test_results["xlsx_template"] = tester.test_xlsx_template_download()
    test_results["csv_template"] = tester.test_csv_template_download()
    
    # XLSX import and data tests
    test_results["xlsx_import"] = tester.test_xlsx_import()
    test_results["leads_retrieval"] = tester.test_leads_retrieval()
    test_results["leads_export"] = tester.test_leads_export_csv()
    
    # Dashboard and stats
    test_results["dashboard_stats"] = tester.test_dashboard_stats()
    
    # Error handling
    test_results["error_handling"] = tester.test_invalid_xlsx_file()
    
    # Print results summary
    print(f"\n{'='*60}")
    print("📊 TEST RESULTS SUMMARY")
    print(f"{'='*60}")
    
    passed_tests = sum(test_results.values())
    total_tests = len(test_results)
    
    for category, passed in test_results.items():
        status = "✅ PASSED" if passed else "❌ FAILED"
        print(f"{category.replace('_', ' ').title():.<40} {status}")
    
    print(f"\n🎯 Overall: {tester.tests_passed}/{tester.tests_run} individual tests passed")
    print(f"📈 Categories: {passed_tests}/{total_tests} passed")
    
    success_rate = (tester.tests_passed / tester.tests_run) * 100 if tester.tests_run > 0 else 0
    print(f"📊 Success Rate: {success_rate:.1f}%")
    
    if success_rate >= 80:
        print("🎉 Tests completed successfully!")
        return 0
    else:
        print("⚠️  Some tests failed - needs investigation")
        return 1

if __name__ == "__main__":
    sys.exit(main())