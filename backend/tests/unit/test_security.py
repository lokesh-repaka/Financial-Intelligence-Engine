import pytest
from datetime import timedelta
from jose import jwt
from app.core.security import create_access_token, verify_password, get_password_hash, ALGORITHM
from app.config import settings

def test_password_hashing():
    password = "secret_password"
    hashed = get_password_hash(password)
    assert hashed != password
    assert verify_password(password, hashed) is True
    assert verify_password("wrong_password", hashed) is False

def test_create_access_token():
    subject = "test_tenant_id"
    token = create_access_token(subject)
    
    payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[ALGORITHM])
    assert payload["sub"] == subject
    assert "exp" in payload

def test_token_expiration():
    subject = "test_tenant_id"
    # Create an already expired token by passing a negative delta
    expires_delta = timedelta(minutes=-1)
    token = create_access_token(subject, expires_delta=expires_delta)
    
    with pytest.raises(jwt.ExpiredSignatureError):
        jwt.decode(token, settings.SECRET_KEY, algorithms=[ALGORITHM])
