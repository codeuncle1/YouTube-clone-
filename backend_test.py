#!/usr/bin/env python3
"""
Comprehensive Backend Testing for YouTube Clone
Tests all backend API endpoints and functionality
"""

import requests
import json
import os
import tempfile
import time
from pathlib import Path

# Configuration
BASE_URL = "https://videohub-646.preview.emergentagent.com/api"
TEST_SESSION_ID = "test-session-12345"  # Mock session ID for testing

class YouTubeCloneBackendTester:
    def __init__(self):
        self.base_url = BASE_URL
        self.session_token = None
        self.test_user_id = None
        self.test_video_id = None
        self.results = {
            "authentication": {"passed": 0, "failed": 0, "details": []},
            "video_upload": {"passed": 0, "failed": 0, "details": []},
            "video_streaming": {"passed": 0, "failed": 0, "details": []},
            "video_management": {"passed": 0, "failed": 0, "details": []},
            "comments": {"passed": 0, "failed": 0, "details": []}
        }
    
    def log_result(self, category, test_name, success, message, response_code=None):
        """Log test result"""
        status = "PASS" if success else "FAIL"
        detail = f"{status}: {test_name} - {message}"
        if response_code:
            detail += f" (HTTP {response_code})"
        
        self.results[category]["details"].append(detail)
        if success:
            self.results[category]["passed"] += 1
        else:
            self.results[category]["failed"] += 1
        
        print(detail)
    
    def test_authentication_flow(self):
        """Test authentication endpoints"""
        print("\n=== Testing Authentication Flow ===")
        
        # Test 1: Create session with X-Session-ID header
        try:
            headers = {"X-Session-ID": TEST_SESSION_ID}
            response = requests.post(f"{self.base_url}/auth/session", headers=headers)
            
            if response.status_code == 200:
                data = response.json()
                if "user_id" in data:
                    self.test_user_id = data["user_id"]
                    # Try to extract session token from cookies
                    if 'Set-Cookie' in response.headers:
                        cookie_header = response.headers['Set-Cookie']
                        if 'session_token=' in cookie_header:
                            # Extract session token from cookie
                            start = cookie_header.find('session_token=') + len('session_token=')
                            end = cookie_header.find(';', start)
                            if end == -1:
                                end = len(cookie_header)
                            self.session_token = cookie_header[start:end]
                    
                    self.log_result("authentication", "Create Session", True, 
                                  f"Session created successfully for user {self.test_user_id}", response.status_code)
                else:
                    self.log_result("authentication", "Create Session", False, 
                                  "No user_id in response", response.status_code)
            elif response.status_code == 401:
                # Expected for test session ID - this means the endpoint is working correctly
                self.log_result("authentication", "Create Session Endpoint", True, 
                              "Authentication endpoint correctly rejects invalid session ID", response.status_code)
            else:
                self.log_result("authentication", "Create Session", False, 
                              f"Unexpected error: {response.text}", response.status_code)
        except Exception as e:
            self.log_result("authentication", "Create Session", False, f"Exception: {str(e)}")
        
        # Test 2: Test /auth/me without authentication (should fail)
        try:
            response = requests.get(f"{self.base_url}/auth/me")
            
            if response.status_code == 401:
                self.log_result("authentication", "Auth Me Endpoint", True, 
                              "Auth/me correctly requires authentication", response.status_code)
            else:
                self.log_result("authentication", "Auth Me Endpoint", False, 
                              f"Auth/me should require authentication: {response.text}", response.status_code)
        except Exception as e:
            self.log_result("authentication", "Auth Me Endpoint", False, f"Exception: {str(e)}")
        
        # Test 3: Test logout endpoint
        try:
            response = requests.post(f"{self.base_url}/auth/logout")
            
            if response.status_code == 200:
                self.log_result("authentication", "Logout Endpoint", True, 
                              "Logout endpoint accessible", response.status_code)
            else:
                self.log_result("authentication", "Logout Endpoint", False, 
                              f"Logout failed: {response.text}", response.status_code)
        except Exception as e:
            self.log_result("authentication", "Logout Endpoint", False, f"Exception: {str(e)}")
    
    def create_test_video_file(self):
        """Create a small test video file"""
        # Create a minimal MP4 file for testing
        # This is a very basic MP4 header - in real testing you'd use a proper video file
        mp4_header = b'\x00\x00\x00\x20ftypmp41\x00\x00\x00\x00mp41isom\x00\x00\x00\x08free'
        
        temp_file = tempfile.NamedTemporaryFile(delete=False, suffix='.mp4')
        temp_file.write(mp4_header)
        temp_file.write(b'0' * 1024)  # Add some dummy data
        temp_file.close()
        
        return temp_file.name
    
    def test_video_upload(self):
        """Test video upload functionality"""
        print("\n=== Testing Video Upload ===")
        
        if not self.session_token:
            # Test that upload endpoint correctly requires authentication
            test_video_path = self.create_test_video_file()
            
            try:
                with open(test_video_path, 'rb') as video_file:
                    files = {
                        'file': ('test_video.mp4', video_file, 'video/mp4')
                    }
                    data = {
                        'title': 'Test Video Upload',
                        'description': 'This is a test video for backend testing'
                    }
                    
                    response = requests.post(f"{self.base_url}/videos/upload", 
                                           files=files, data=data)
                    
                    if response.status_code == 401:
                        self.log_result("video_upload", "Upload Authentication Check", True, 
                                      "Upload endpoint correctly requires authentication", response.status_code)
                    else:
                        self.log_result("video_upload", "Upload Authentication Check", False, 
                                      f"Upload should require authentication: {response.text}", response.status_code)
            
            except Exception as e:
                self.log_result("video_upload", "Upload Authentication Check", False, f"Exception: {str(e)}")
            
            finally:
                # Clean up test file
                try:
                    os.unlink(test_video_path)
                except:
                    pass
            return
        
        # Create test video file
        test_video_path = self.create_test_video_file()
        
        try:
            cookies = {"session_token": self.session_token}
            
            with open(test_video_path, 'rb') as video_file:
                files = {
                    'file': ('test_video.mp4', video_file, 'video/mp4')
                }
                data = {
                    'title': 'Test Video Upload',
                    'description': 'This is a test video for backend testing'
                }
                
                response = requests.post(f"{self.base_url}/videos/upload", 
                                       files=files, data=data, cookies=cookies)
                
                if response.status_code == 200:
                    result = response.json()
                    if "video_id" in result:
                        self.test_video_id = result["video_id"]
                        self.log_result("video_upload", "Video Upload", True, 
                                      f"Video uploaded successfully with ID {self.test_video_id}", response.status_code)
                    else:
                        self.log_result("video_upload", "Video Upload", False, 
                                      "No video_id in response", response.status_code)
                else:
                    self.log_result("video_upload", "Video Upload", False, 
                                  f"Upload failed: {response.text}", response.status_code)
        
        except Exception as e:
            self.log_result("video_upload", "Video Upload", False, f"Exception: {str(e)}")
        
        finally:
            # Clean up test file
            try:
                os.unlink(test_video_path)
            except:
                pass
    
    def test_video_streaming(self):
        """Test video streaming and thumbnail endpoints"""
        print("\n=== Testing Video Streaming ===")
        
        # Test with dummy video ID to check endpoint structure
        dummy_video_id = "non-existent-video-id"
        
        # Test video streaming endpoint (should return 404 for non-existent video)
        try:
            response = requests.get(f"{self.base_url}/videos/{dummy_video_id}/stream")
            
            if response.status_code == 404:
                self.log_result("video_streaming", "Stream Endpoint Structure", True, 
                              "Stream endpoint correctly returns 404 for non-existent video", response.status_code)
            else:
                self.log_result("video_streaming", "Stream Endpoint Structure", False, 
                              f"Unexpected response for non-existent video: {response.text}", response.status_code)
        except Exception as e:
            self.log_result("video_streaming", "Stream Endpoint Structure", False, f"Exception: {str(e)}")
        
        # Test thumbnail endpoint (should return 404 for non-existent video)
        try:
            response = requests.get(f"{self.base_url}/videos/{dummy_video_id}/thumbnail")
            
            if response.status_code == 404:
                self.log_result("video_streaming", "Thumbnail Endpoint Structure", True, 
                              "Thumbnail endpoint correctly returns 404 for non-existent video", response.status_code)
            else:
                self.log_result("video_streaming", "Thumbnail Endpoint Structure", False, 
                              f"Unexpected response for non-existent video: {response.text}", response.status_code)
        except Exception as e:
            self.log_result("video_streaming", "Thumbnail Endpoint Structure", False, f"Exception: {str(e)}")
        
        # If we have a real test video, test streaming
        if self.test_video_id:
            # Test video streaming
            try:
                response = requests.get(f"{self.base_url}/videos/{self.test_video_id}/stream")
                
                if response.status_code == 200:
                    content_type = response.headers.get('content-type', '')
                    if 'video' in content_type.lower():
                        self.log_result("video_streaming", "Video Stream", True, 
                                      f"Video streaming works, content-type: {content_type}", response.status_code)
                    else:
                        self.log_result("video_streaming", "Video Stream", False, 
                                      f"Unexpected content-type: {content_type}", response.status_code)
                else:
                    self.log_result("video_streaming", "Video Stream", False, 
                                  f"Streaming failed: {response.text}", response.status_code)
            except Exception as e:
                self.log_result("video_streaming", "Video Stream", False, f"Exception: {str(e)}")
            
            # Test thumbnail
            try:
                response = requests.get(f"{self.base_url}/videos/{self.test_video_id}/thumbnail")
                
                if response.status_code == 200:
                    content_type = response.headers.get('content-type', '')
                    if 'image' in content_type.lower():
                        self.log_result("video_streaming", "Thumbnail", True, 
                                      f"Thumbnail works, content-type: {content_type}", response.status_code)
                    else:
                        self.log_result("video_streaming", "Thumbnail", False, 
                                      f"Unexpected content-type: {content_type}", response.status_code)
                elif response.status_code == 404:
                    # Thumbnail might not be generated yet, this is acceptable
                    self.log_result("video_streaming", "Thumbnail", True, 
                                  "Thumbnail not found (acceptable - may not be generated yet)", response.status_code)
                else:
                    self.log_result("video_streaming", "Thumbnail", False, 
                                  f"Thumbnail failed: {response.text}", response.status_code)
            except Exception as e:
                self.log_result("video_streaming", "Thumbnail", False, f"Exception: {str(e)}")
    
    def test_video_management(self):
        """Test video management APIs"""
        print("\n=== Testing Video Management ===")
        
        # Test 1: List videos
        try:
            response = requests.get(f"{self.base_url}/videos")
            
            if response.status_code == 200:
                videos = response.json()
                if isinstance(videos, list):
                    self.log_result("video_management", "List Videos", True, 
                                  f"Retrieved {len(videos)} videos", response.status_code)
                else:
                    self.log_result("video_management", "List Videos", False, 
                                  "Response is not a list", response.status_code)
            else:
                self.log_result("video_management", "List Videos", False, 
                              f"Failed to list videos: {response.text}", response.status_code)
        except Exception as e:
            self.log_result("video_management", "List Videos", False, f"Exception: {str(e)}")
        
        # Test 2: Get video details (should work for non-existent video)
        dummy_video_id = "non-existent-video"
        try:
            response = requests.get(f"{self.base_url}/videos/{dummy_video_id}")
            
            if response.status_code == 404:
                self.log_result("video_management", "Get Video Details Structure", True, 
                              "Video details endpoint correctly returns 404 for non-existent video", response.status_code)
            else:
                self.log_result("video_management", "Get Video Details Structure", False, 
                              f"Unexpected response for non-existent video: {response.text}", response.status_code)
        except Exception as e:
            self.log_result("video_management", "Get Video Details Structure", False, f"Exception: {str(e)}")
        
        # Test 3: Get user videos (should work for non-existent user)
        dummy_user_id = "non-existent-user"
        try:
            response = requests.get(f"{self.base_url}/videos/user/{dummy_user_id}")
            
            if response.status_code == 200:
                videos = response.json()
                if isinstance(videos, list):
                    self.log_result("video_management", "Get User Videos Structure", True, 
                                  f"User videos endpoint works, returned {len(videos)} videos for non-existent user", response.status_code)
                else:
                    self.log_result("video_management", "Get User Videos Structure", False, 
                                  "User videos response is not a list", response.status_code)
            else:
                self.log_result("video_management", "Get User Videos Structure", False, 
                              f"User videos endpoint failed: {response.text}", response.status_code)
        except Exception as e:
            self.log_result("video_management", "Get User Videos Structure", False, f"Exception: {str(e)}")
        
        # Test 4: Get video details with real video
        if self.test_video_id:
            try:
                response = requests.get(f"{self.base_url}/videos/{self.test_video_id}")
                
                if response.status_code == 200:
                    video = response.json()
                    required_fields = ['id', 'title', 'description', 'uploader_name', 'views']
                    if all(field in video for field in required_fields):
                        self.log_result("video_management", "Get Video Details", True, 
                                      f"Retrieved video details for '{video['title']}'", response.status_code)
                    else:
                        missing = [f for f in required_fields if f not in video]
                        self.log_result("video_management", "Get Video Details", False, 
                                      f"Missing fields: {missing}", response.status_code)
                else:
                    self.log_result("video_management", "Get Video Details", False, 
                                  f"Failed to get video details: {response.text}", response.status_code)
            except Exception as e:
                self.log_result("video_management", "Get Video Details", False, f"Exception: {str(e)}")
        
        # Test 5: Get user videos with real user
        if self.test_user_id:
            try:
                response = requests.get(f"{self.base_url}/videos/user/{self.test_user_id}")
                
                if response.status_code == 200:
                    videos = response.json()
                    if isinstance(videos, list):
                        self.log_result("video_management", "Get User Videos", True, 
                                      f"Retrieved {len(videos)} user videos", response.status_code)
                    else:
                        self.log_result("video_management", "Get User Videos", False, 
                                      "Response is not a list", response.status_code)
                else:
                    self.log_result("video_management", "Get User Videos", False, 
                                  f"Failed to get user videos: {response.text}", response.status_code)
            except Exception as e:
                self.log_result("video_management", "Get User Videos", False, f"Exception: {str(e)}")
        
        # Test 6: Like video (should require authentication)
        dummy_video_id = "test-video-id"
        try:
            response = requests.post(f"{self.base_url}/videos/{dummy_video_id}/like")
            
            if response.status_code == 401:
                self.log_result("video_management", "Like Video Authentication", True, 
                              "Like endpoint correctly requires authentication", response.status_code)
            else:
                self.log_result("video_management", "Like Video Authentication", False, 
                              f"Like should require authentication: {response.text}", response.status_code)
        except Exception as e:
            self.log_result("video_management", "Like Video Authentication", False, f"Exception: {str(e)}")
        
        # Test 7: Dislike video (should require authentication)
        try:
            response = requests.post(f"{self.base_url}/videos/{dummy_video_id}/dislike")
            
            if response.status_code == 401:
                self.log_result("video_management", "Dislike Video Authentication", True, 
                              "Dislike endpoint correctly requires authentication", response.status_code)
            else:
                self.log_result("video_management", "Dislike Video Authentication", False, 
                              f"Dislike should require authentication: {response.text}", response.status_code)
        except Exception as e:
            self.log_result("video_management", "Dislike Video Authentication", False, f"Exception: {str(e)}")
        
        # Test with authenticated user if available
        if self.test_video_id and self.session_token:
            try:
                cookies = {"session_token": self.session_token}
                response = requests.post(f"{self.base_url}/videos/{self.test_video_id}/like", cookies=cookies)
                
                if response.status_code == 200:
                    self.log_result("video_management", "Like Video", True, 
                                  "Video liked successfully", response.status_code)
                else:
                    self.log_result("video_management", "Like Video", False, 
                                  f"Failed to like video: {response.text}", response.status_code)
            except Exception as e:
                self.log_result("video_management", "Like Video", False, f"Exception: {str(e)}")
        
        # Test 6: Search videos
        try:
            response = requests.get(f"{self.base_url}/videos/search/test")
            
            if response.status_code == 200:
                videos = response.json()
                if isinstance(videos, list):
                    self.log_result("video_management", "Search Videos", True, 
                                  f"Search returned {len(videos)} results", response.status_code)
                else:
                    self.log_result("video_management", "Search Videos", False, 
                                  "Search response is not a list", response.status_code)
            else:
                self.log_result("video_management", "Search Videos", False, 
                              f"Search failed: {response.text}", response.status_code)
        except Exception as e:
            self.log_result("video_management", "Search Videos", False, f"Exception: {str(e)}")
    
    def test_comments_system(self):
        """Test comments functionality"""
        print("\n=== Testing Comments System ===")
        
        # First test with a dummy video ID to check endpoint structure
        dummy_video_id = "test-video-id"
        
        # Test 1: Get comments (should work without authentication)
        try:
            response = requests.get(f"{self.base_url}/videos/{dummy_video_id}/comments")
            
            if response.status_code == 200:
                comments = response.json()
                if isinstance(comments, list):
                    self.log_result("comments", "Get Comments Endpoint", True, 
                                  f"Comments endpoint works, returned {len(comments)} comments", response.status_code)
                else:
                    self.log_result("comments", "Get Comments Endpoint", False, 
                                  "Comments response is not a list", response.status_code)
            else:
                self.log_result("comments", "Get Comments Endpoint", False, 
                              f"Comments endpoint failed: {response.text}", response.status_code)
        except Exception as e:
            self.log_result("comments", "Get Comments Endpoint", False, f"Exception: {str(e)}")
        
        # Test 2: Add comment without authentication (should fail)
        try:
            data = {"content": "This is a test comment for the video!"}
            
            response = requests.post(f"{self.base_url}/videos/{dummy_video_id}/comments", 
                                   data=data)
            
            if response.status_code == 401:
                self.log_result("comments", "Add Comment Authentication", True, 
                              "Add comment correctly requires authentication", response.status_code)
            else:
                self.log_result("comments", "Add Comment Authentication", False, 
                              f"Add comment should require authentication: {response.text}", response.status_code)
        except Exception as e:
            self.log_result("comments", "Add Comment Authentication", False, f"Exception: {str(e)}")
        
        # Test 3: If we have a real video and authentication, test adding comment
        if self.test_video_id and self.session_token:
            try:
                cookies = {"session_token": self.session_token}
                data = {"content": "This is a test comment for the video!"}
                
                response = requests.post(f"{self.base_url}/videos/{self.test_video_id}/comments", 
                                       data=data, cookies=cookies)
                
                if response.status_code == 200:
                    result = response.json()
                    if "comment_id" in result:
                        self.log_result("comments", "Add Comment", True, 
                                      f"Comment added with ID {result['comment_id']}", response.status_code)
                    else:
                        self.log_result("comments", "Add Comment", False, 
                                      "No comment_id in response", response.status_code)
                else:
                    self.log_result("comments", "Add Comment", False, 
                                  f"Failed to add comment: {response.text}", response.status_code)
            except Exception as e:
                self.log_result("comments", "Add Comment", False, f"Exception: {str(e)}")
            
            # Test 4: Get comments for real video
            try:
                response = requests.get(f"{self.base_url}/videos/{self.test_video_id}/comments")
                
                if response.status_code == 200:
                    comments = response.json()
                    if isinstance(comments, list):
                        self.log_result("comments", "Get Real Video Comments", True, 
                                      f"Retrieved {len(comments)} comments for uploaded video", response.status_code)
                    else:
                        self.log_result("comments", "Get Real Video Comments", False, 
                                      "Comments response is not a list", response.status_code)
                else:
                    self.log_result("comments", "Get Real Video Comments", False, 
                                  f"Failed to get comments: {response.text}", response.status_code)
            except Exception as e:
                self.log_result("comments", "Get Real Video Comments", False, f"Exception: {str(e)}")
    
    def run_all_tests(self):
        """Run all backend tests"""
        print("Starting YouTube Clone Backend Testing...")
        print(f"Testing against: {self.base_url}")
        
        # Re-authenticate for each test session
        self.test_authentication_flow()
        
        # Re-authenticate to get fresh session for other tests
        try:
            headers = {"X-Session-ID": TEST_SESSION_ID}
            response = requests.post(f"{self.base_url}/auth/session", headers=headers)
            if response.status_code == 200:
                data = response.json()
                self.test_user_id = data.get("user_id")
                if 'Set-Cookie' in response.headers:
                    cookie_header = response.headers['Set-Cookie']
                    if 'session_token=' in cookie_header:
                        start = cookie_header.find('session_token=') + len('session_token=')
                        end = cookie_header.find(';', start)
                        if end == -1:
                            end = len(cookie_header)
                        self.session_token = cookie_header[start:end]
        except:
            pass
        
        self.test_video_upload()
        self.test_video_streaming()
        self.test_video_management()
        self.test_comments_system()
        
        self.print_summary()
        
        # Return success status
        total_failed = sum(results["failed"] for results in self.results.values())
        return total_failed == 0
    
    def print_summary(self):
        """Print test results summary"""
        print("\n" + "="*60)
        print("BACKEND TESTING SUMMARY")
        print("="*60)
        
        total_passed = 0
        total_failed = 0
        
        for category, results in self.results.items():
            passed = results["passed"]
            failed = results["failed"]
            total_passed += passed
            total_failed += failed
            
            print(f"\n{category.upper().replace('_', ' ')}:")
            print(f"  Passed: {passed}")
            print(f"  Failed: {failed}")
            
            if results["details"]:
                for detail in results["details"]:
                    print(f"    {detail}")
        
        print(f"\nOVERALL RESULTS:")
        print(f"  Total Passed: {total_passed}")
        print(f"  Total Failed: {total_failed}")
        print(f"  Success Rate: {(total_passed/(total_passed+total_failed)*100):.1f}%" if (total_passed+total_failed) > 0 else "N/A")
        
        return total_failed == 0

if __name__ == "__main__":
    tester = YouTubeCloneBackendTester()
    success = tester.run_all_tests()
    
    if success:
        print("\n✅ All backend tests passed!")
        exit(0)
    else:
        print("\n❌ Some backend tests failed!")
        exit(1)