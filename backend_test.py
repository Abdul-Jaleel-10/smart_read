import requests
import sys
import json
import os
from datetime import datetime
from pathlib import Path

class AccessibleLearningAPITester:
    def __init__(self, base_url="https://acceslearn.preview.emergentagent.com"):
        self.base_url = base_url
        self.api_url = f"{base_url}/api"
        self.token = None
        self.user_data = None
        self.tests_run = 0
        self.tests_passed = 0
        self.test_results = []

    def log_test(self, name, success, details=""):
        """Log test result"""
        self.tests_run += 1
        if success:
            self.tests_passed += 1
        
        result = {
            "test_name": name,
            "success": success,
            "details": details,
            "timestamp": datetime.now().isoformat()
        }
        self.test_results.append(result)
        
        status = "✅ PASSED" if success else "❌ FAILED"
        print(f"{status} - {name}")
        if details:
            print(f"   Details: {details}")

    def run_test(self, name, method, endpoint, expected_status, data=None, files=None):
        """Run a single API test"""
        url = f"{self.api_url}/{endpoint}"
        headers = {'Content-Type': 'application/json'}
        
        if self.token:
            headers['Authorization'] = f'Bearer {self.token}'
        
        if files:
            # Remove Content-Type for file uploads
            headers.pop('Content-Type', None)

        print(f"\n🔍 Testing {name}...")
        print(f"   URL: {url}")
        
        try:
            if method == 'GET':
                response = requests.get(url, headers=headers, timeout=30)
            elif method == 'POST':
                if files:
                    response = requests.post(url, files=files, data=data, headers=headers, timeout=30)
                else:
                    response = requests.post(url, json=data, headers=headers, timeout=30)
            elif method == 'PUT':
                response = requests.put(url, json=data, headers=headers, timeout=30)
            elif method == 'DELETE':
                response = requests.delete(url, headers=headers, timeout=30)

            success = response.status_code == expected_status
            
            if success:
                try:
                    response_data = response.json()
                    self.log_test(name, True, f"Status: {response.status_code}")
                    return True, response_data
                except:
                    self.log_test(name, True, f"Status: {response.status_code} (No JSON response)")
                    return True, {}
            else:
                try:
                    error_data = response.json()
                    self.log_test(name, False, f"Expected {expected_status}, got {response.status_code}. Error: {error_data}")
                except:
                    self.log_test(name, False, f"Expected {expected_status}, got {response.status_code}. Response: {response.text[:200]}")
                return False, {}

        except requests.exceptions.Timeout:
            self.log_test(name, False, "Request timeout (30s)")
            return False, {}
        except requests.exceptions.ConnectionError:
            self.log_test(name, False, "Connection error - server may be down")
            return False, {}
        except Exception as e:
            self.log_test(name, False, f"Exception: {str(e)}")
            return False, {}

    def test_auth_signup(self):
        """Test user signup"""
        timestamp = datetime.now().strftime('%H%M%S')
        signup_data = {
            "email": f"test_{timestamp}@example.com",
            "username": f"testuser_{timestamp}",
            "password": "TestPass123!",
            "confirm_password": "TestPass123!"
        }
        
        success, response = self.run_test(
            "User Signup",
            "POST",
            "auth/signup",
            200,
            data=signup_data
        )
        
        if success and 'token' in response:
            self.token = response['token']
            self.user_data = response.get('user', {})
            return True
        return False

    def test_auth_login(self):
        """Test user login with existing user"""
        if not self.user_data:
            return False
            
        login_data = {
            "username_or_email": self.user_data.get('email'),
            "password": "TestPass123!"
        }
        
        success, response = self.run_test(
            "User Login",
            "POST", 
            "auth/login",
            200,
            data=login_data
        )
        
        if success and 'token' in response:
            self.token = response['token']
            return True
        return False

    def test_auth_me(self):
        """Test get current user"""
        success, response = self.run_test(
            "Get Current User",
            "GET",
            "auth/me", 
            200
        )
        return success

    def test_process_text(self):
        """Test text processing"""
        test_text = """
        This is a comprehensive document that demonstrates the utilization of complex vocabulary. 
        The implementation of advanced algorithms can facilitate better understanding. 
        Subsequently, we will demonstrate how to acquire sufficient knowledge through numerous examples.
        """
        
        success, response = self.run_test(
            "Process Text",
            "POST",
            "process-text",
            200,
            data={"text": test_text}
        )
        
        if success:
            # Verify response structure
            required_fields = ['raw_text', 'cleaned_text', 'simplified_text', 'bullet_points', 'summary', 'difficult_words']
            missing_fields = [field for field in required_fields if field not in response]
            
            if missing_fields:
                self.log_test("Text Processing Response Structure", False, f"Missing fields: {missing_fields}")
                return False
            else:
                self.log_test("Text Processing Response Structure", True, "All required fields present")
                
                # Check if difficult words were processed
                if response.get('difficult_words'):
                    self.log_test("Glossary Generation", True, f"Found {len(response['difficult_words'])} difficult words")
                else:
                    self.log_test("Glossary Generation", False, "No difficult words found")
                
                return True
        return False

    def test_process_pdf(self):
        """Test PDF processing - create a simple test PDF"""
        try:
            # Create a simple test file (not a real PDF, but test the endpoint)
            test_content = b"This is a test file content for PDF processing"
            
            files = {
                'file': ('test.pdf', test_content, 'application/pdf')
            }
            
            success, response = self.run_test(
                "Process PDF Upload",
                "POST",
                "process-pdf",
                400,  # Expecting 400 because it's not a real PDF
                files=files
            )
            
            # This should fail with 400 because it's not a real PDF
            if not success:
                self.log_test("PDF Validation", True, "Correctly rejected invalid PDF")
                return True
            else:
                self.log_test("PDF Validation", False, "Should have rejected invalid PDF")
                return False
                
        except Exception as e:
            self.log_test("Process PDF", False, f"Exception: {str(e)}")
            return False

    def test_get_documents(self):
        """Test get user documents"""
        success, response = self.run_test(
            "Get User Documents",
            "GET",
            "documents",
            200
        )
        
        if success and 'documents' in response:
            self.log_test("Documents Response Structure", True, f"Found {len(response['documents'])} documents")
            return True
        return success

    def test_chat_functionality(self):
        """Test AI chat functionality"""
        chat_data = {
            "question": "What is the main topic of this document?",
            "context_text": "This is a test document about artificial intelligence and machine learning. It covers various topics including neural networks, deep learning, and natural language processing."
        }
        
        success, response = self.run_test(
            "AI Chat",
            "POST",
            "chat",
            200,
            data=chat_data
        )
        
        if success and 'answer' in response:
            answer = response['answer']
            if len(answer) > 10:  # Basic check for meaningful response
                self.log_test("AI Chat Response Quality", True, f"Received {len(answer)} character response")
                return True
            else:
                self.log_test("AI Chat Response Quality", False, "Response too short")
                return False
        return False

    def test_invalid_endpoints(self):
        """Test error handling for invalid endpoints"""
        success, response = self.run_test(
            "Invalid Endpoint",
            "GET",
            "nonexistent-endpoint",
            404
        )
        return success

    def test_unauthorized_access(self):
        """Test unauthorized access"""
        # Temporarily remove token
        original_token = self.token
        self.token = None
        
        success, response = self.run_test(
            "Unauthorized Access",
            "GET",
            "auth/me",
            401
        )
        
        # Restore token
        self.token = original_token
        return success

    def run_all_tests(self):
        """Run all tests in sequence"""
        print("🚀 Starting Accessible Learning API Tests")
        print(f"📍 Testing against: {self.base_url}")
        print("=" * 60)
        
        # Authentication tests
        print("\n📋 AUTHENTICATION TESTS")
        self.test_auth_signup()
        self.test_auth_login()
        self.test_auth_me()
        
        # Document processing tests
        print("\n📋 DOCUMENT PROCESSING TESTS")
        self.test_process_text()
        self.test_process_pdf()
        self.test_get_documents()
        
        # AI functionality tests
        print("\n📋 AI FUNCTIONALITY TESTS")
        self.test_chat_functionality()
        
        # Error handling tests
        print("\n📋 ERROR HANDLING TESTS")
        self.test_invalid_endpoints()
        self.test_unauthorized_access()
        
        # Print summary
        print("\n" + "=" * 60)
        print("📊 TEST SUMMARY")
        print(f"Total tests: {self.tests_run}")
        print(f"Passed: {self.tests_passed}")
        print(f"Failed: {self.tests_run - self.tests_passed}")
        print(f"Success rate: {(self.tests_passed/self.tests_run)*100:.1f}%")
        
        # Save detailed results
        results = {
            "summary": {
                "total_tests": self.tests_run,
                "passed_tests": self.tests_passed,
                "failed_tests": self.tests_run - self.tests_passed,
                "success_rate": (self.tests_passed/self.tests_run)*100,
                "test_timestamp": datetime.now().isoformat()
            },
            "detailed_results": self.test_results
        }
        
        with open('/app/backend_test_results.json', 'w') as f:
            json.dump(results, f, indent=2)
        
        return self.tests_passed == self.tests_run

def main():
    tester = AccessibleLearningAPITester()
    success = tester.run_all_tests()
    return 0 if success else 1

if __name__ == "__main__":
    sys.exit(main())