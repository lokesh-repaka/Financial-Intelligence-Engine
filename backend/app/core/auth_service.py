import hashlib
from datetime import datetime, timedelta
from typing import Optional
from jose import jwt
from passlib.context import CryptContext
from app.config import settings
from app.core.exceptions import AuthError
from app.core.interfaces.repo_interface import IAdminRepo, ITenantRepo
from app.domain.schemas.auth import TokenPair

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

class AuthService:
    def __init__(self, admin_repo: IAdminRepo, tenant_repo: ITenantRepo):
        self.admin_repo = admin_repo
        self.tenant_repo = tenant_repo

    async def login_admin(self, username: str, password: str) -> TokenPair:
        admin = await self.admin_repo.get_by_username(username)
        if not admin:
            raise AuthError("Invalid credentials")
        if not pwd_context.verify(password, admin.password_hash):
            raise AuthError("Invalid credentials")
        if not admin.is_active:
            raise AuthError("Account is deactivated")

        await self.admin_repo.update_last_login(admin.id)

        access_token = self._create_token(
            sub=str(admin.id), 
            role="admin",
            username=admin.username,
            expires_minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
        )
        refresh_token = self._create_token(
            sub=str(admin.id), 
            role="admin",
            expires_minutes=60*24*settings.REFRESH_TOKEN_EXPIRE_DAYS,
            token_type="refresh"
        )
        return TokenPair(
            access_token=access_token, 
            refresh_token=refresh_token,
            role="admin"
        )

    async def login_tenant(self, api_key: str) -> TokenPair:
        api_key_hash = hashlib.sha256(api_key.encode()).hexdigest()
        tenant = await self.tenant_repo.get_by_api_key_hash(api_key_hash)
        
        if not tenant:
            raise AuthError("Invalid API key")
        if not tenant.is_active:
            raise AuthError("Account deactivated")
        if hasattr(tenant, 'status') and tenant.status == "suspended":
            raise AuthError("Account suspended — contact support")

        await self.tenant_repo.update_last_active(tenant.id)

        access_token = self._create_token(
            sub=str(tenant.id), 
            role="tenant",
            display_name=tenant.name,
            expires_minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
        )
        refresh_token = self._create_token(
            sub=str(tenant.id), 
            role="tenant",
            expires_minutes=60*24*settings.REFRESH_TOKEN_EXPIRE_DAYS,
            token_type="refresh"
        )
        return TokenPair(
            access_token=access_token, 
            refresh_token=refresh_token,
            role="tenant"
        )

    def verify_token(self, token: str) -> dict:
        try:
            payload = jwt.decode(
                token, 
                settings.SECRET_KEY, 
                algorithms=[settings.ALGORITHM if hasattr(settings, 'ALGORITHM') else "HS256"]
            )
            if payload.get("type") == "refresh":
                raise AuthError("Refresh token cannot be used as access token")
            return payload
        except jwt.ExpiredSignatureError:
            raise AuthError("Token expired")
        except jwt.JWTError:
            raise AuthError("Invalid token")

    async def refresh_access_token(self, refresh_token: str) -> str:
        try:
            payload = jwt.decode(
                refresh_token, 
                settings.SECRET_KEY, 
                algorithms=[settings.ALGORITHM if hasattr(settings, 'ALGORITHM') else "HS256"]
            )
            if payload.get("type") != "refresh":
                raise AuthError("Not a refresh token")
            
            return self._create_token(
                sub=payload["sub"],
                role=payload["role"],
                expires_minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES,
                **{k: v for k, v in payload.items() if k not in ["sub", "role", "type", "iat", "exp"]}
            )
        except jwt.JWTError:
            raise AuthError("Invalid refresh token")

    def _create_token(self, sub: str, role: str, expires_minutes: int, token_type: str = "access", **extra) -> str:
        payload = {
            "sub": sub,
            "role": role,
            "type": token_type,
            "iat": datetime.utcnow(),
            "exp": datetime.utcnow() + timedelta(minutes=expires_minutes),
            **extra
        }
        return jwt.encode(
            payload, 
            settings.SECRET_KEY, 
            algorithm=settings.ALGORITHM if hasattr(settings, 'ALGORITHM') else "HS256"
        )
