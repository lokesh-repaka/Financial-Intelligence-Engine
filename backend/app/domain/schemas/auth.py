from pydantic import BaseModel, EmailStr
from typing import Optional
from uuid import UUID

class AdminLoginRequest(BaseModel):
    username: str
    password: str

class TenantLoginRequest(BaseModel):
    api_key: str

class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    role: str

class AccessTokenResponse(BaseModel):
    access_token: str

class RefreshTokenRequest(BaseModel):
    refresh_token: str

class MeResponse(BaseModel):
    role: str
    id: str
    display_name: Optional[str] = None
    username: Optional[str] = None
