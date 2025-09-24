import pytest
from fastapi.testclient import TestClient
from app.services.auth_service import auth_service


class TestAuthentication:
    \"\"\"Test authentication endpoints and functionality.\"\"\"
    
    def test_login_success(self, client: TestClient, test_user):
        \"\"\"Test successful login.\"\"\"
        response = client.post(
            \"/api/v1/auth/login\",
            json={
                \"username\": \"testuser\",
                \"password\": \"testpassword\"
            }
        )
        
        assert response.status_code == 200
        data = response.json()
        assert \"access_token\" in data
        assert \"refresh_token\" in data
        assert data[\"token_type\"] == \"bearer\"
        assert \"expires_in\" in data
    
    def test_login_invalid_credentials(self, client: TestClient, test_user):
        \"\"\"Test login with invalid credentials.\"\"\"
        response = client.post(
            \"/api/v1/auth/login\",
            json={
                \"username\": \"testuser\",
                \"password\": \"wrongpassword\"
            }
        )
        
        assert response.status_code == 401
        assert \"Invalid credentials\" in response.json()[\"detail\"]
    
    def test_login_nonexistent_user(self, client: TestClient):
        \"\"\"Test login with non-existent user.\"\"\"
        response = client.post(
            \"/api/v1/auth/login\",
            json={
                \"username\": \"nonexistent\",
                \"password\": \"password\"
            }
        )
        
        assert response.status_code == 401
        assert \"Invalid credentials\" in response.json()[\"detail\"]
    
    def test_get_current_user(self, client: TestClient, auth_headers):
        \"\"\"Test getting current user information.\"\"\"
        response = client.get(
            \"/api/v1/auth/me\",
            headers=auth_headers
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data[\"username\"] == \"testuser\"
        assert data[\"email\"] == \"test@example.com\"
        assert data[\"role\"] == \"USER\"
        assert data[\"is_active\"] is True
    
    def test_get_current_user_unauthorized(self, client: TestClient):
        \"\"\"Test getting current user without authentication.\"\"\"
        response = client.get(\"/api/v1/auth/me\")
        
        assert response.status_code == 403  # No credentials provided
    
    def test_get_current_user_invalid_token(self, client: TestClient):
        \"\"\"Test getting current user with invalid token.\"\"\"
        response = client.get(
            \"/api/v1/auth/me\",
            headers={\"Authorization\": \"Bearer invalid_token\"}
        )
        
        assert response.status_code == 401
    
    def test_change_password(self, client: TestClient, auth_headers):
        \"\"\"Test password change.\"\"\"
        response = client.post(
            \"/api/v1/auth/change-password\",
            headers=auth_headers,
            json={
                \"current_password\": \"testpassword\",
                \"new_password\": \"newpassword123\",
                \"confirm_password\": \"newpassword123\"
            }
        )
        
        assert response.status_code == 200
        assert \"Password changed successfully\" in response.json()[\"message\"]
    
    def test_change_password_wrong_current(self, client: TestClient, auth_headers):
        \"\"\"Test password change with wrong current password.\"\"\"
        response = client.post(
            \"/api/v1/auth/change-password\",
            headers=auth_headers,
            json={
                \"current_password\": \"wrongpassword\",
                \"new_password\": \"newpassword123\",
                \"confirm_password\": \"newpassword123\"
            }
        )
        
        assert response.status_code == 400
        assert \"Current password is incorrect\" in response.json()[\"detail\"]
    
    def test_change_password_mismatch(self, client: TestClient, auth_headers):
        \"\"\"Test password change with mismatched confirmation.\"\"\"
        response = client.post(
            \"/api/v1/auth/change-password\",
            headers=auth_headers,
            json={
                \"current_password\": \"testpassword\",
                \"new_password\": \"newpassword123\",
                \"confirm_password\": \"differentpassword\"
            }
        )
        
        assert response.status_code == 400
        assert \"do not match\" in response.json()[\"detail\"]


class TestAuthService:
    \"\"\"Test authentication service functions.\"\"\"
    
    def test_password_hashing(self):
        \"\"\"Test password hashing and verification.\"\"\"
        password = \"testpassword123\"
        hashed = auth_service.hash_password(password)
        
        # Hash should be different from original
        assert hashed != password
        
        # Should verify correctly
        assert auth_service.verify_password(password, hashed) is True
        
        # Should not verify wrong password
        assert auth_service.verify_password(\"wrongpassword\", hashed) is False
    
    def test_token_creation_and_verification(self):
        \"\"\"Test JWT token creation and verification.\"\"\"
        token_data = {
            \"sub\": \"user123\",
            \"username\": \"testuser\",
            \"role\": \"USER\"
        }
        
        # Create token
        access_token = auth_service.create_access_token(token_data)
        assert access_token is not None
        assert len(access_token) > 0
        
        # Verify token
        payload = auth_service.verify_token(access_token)
        assert payload is not None
        assert payload[\"sub\"] == \"user123\"
        assert payload[\"username\"] == \"testuser\"
        assert payload[\"role\"] == \"USER\"
        assert payload[\"type\"] == \"access\"
    
    def test_refresh_token(self):
        \"\"\"Test refresh token creation.\"\"\"
        token_data = {
            \"sub\": \"user123\",
            \"username\": \"testuser\",
            \"role\": \"USER\"
        }
        
        refresh_token = auth_service.create_refresh_token(token_data)
        assert refresh_token is not None
        
        # Verify refresh token
        payload = auth_service.verify_token(refresh_token, token_type=\"refresh\")
        assert payload is not None
        assert payload[\"type\"] == \"refresh\"
    
    def test_invalid_token(self):
        \"\"\"Test verification of invalid token.\"\"\"
        invalid_token = \"invalid.token.here\"
        payload = auth_service.verify_token(invalid_token)
        assert payload is None
    
    def test_permission_checking(self):
        \"\"\"Test permission checking functionality.\"\"\"
        # Admin should have all permissions
        assert auth_service.check_permission(\"ADMIN\", \"read\") is True
        assert auth_service.check_permission(\"ADMIN\", \"write\") is True
        assert auth_service.check_permission(\"ADMIN\", \"delete\") is True
        
        # User should have limited permissions
        assert auth_service.check_permission(\"USER\", \"read\") is True
        assert auth_service.check_permission(\"USER\", \"write\") is False
        assert auth_service.check_permission(\"USER\", \"admin\") is False
        
        # Operator should have read and write
        assert auth_service.check_permission(\"OPERATOR\", \"read\") is True
        assert auth_service.check_permission(\"OPERATOR\", \"write\") is True
        assert auth_service.check_permission(\"OPERATOR\", \"admin\") is False"