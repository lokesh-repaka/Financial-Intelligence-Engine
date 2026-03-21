from fastapi.testclient import TestClient
from app.main import app
from app.core.exceptions import ValidationError

def test_global_error_handler_validation():
    # Arrange: Add a temporary route that raises a ValidationError
    @app.get("/test-error")
    async def raise_validation_error():
        raise ValidationError("Test error", {"field": "value"})
    
    client = TestClient(app)
    
    # Act
    response = client.get("/test-error")
    
    # Assert
    assert response.status_code == 422
    data = response.json()
    assert data["success"] is False
    assert data["error"]["code"] == "VALIDATION_ERROR"
    assert data["error"]["message"] == "Test error"
    assert data["error"]["details"]["field"] == "value"
    assert "request_id" in data["meta"]
    assert "X-Request-ID" in response.headers

def test_request_id_header():
    client = TestClient(app)
    response = client.get("/")
    assert "X-Request-ID" in response.headers
    assert "X-Process-Time" in response.headers
