from pydantic import BaseModel, EmailStr, Field
from typing import Optional
from datetime import datetime


class UserBase(BaseModel):
    """Base user fields."""
    email: EmailStr
    name: Optional[str] = None


class UserCreate(UserBase):
    """User registration request."""
    password: str = Field(min_length=8, max_length=100)
    
    class Config:
        json_schema_extra = {
            "example": {
                "email": "user@example.com",
                "name": "John Doe",
                "password": "securepassword123"
            }
        }


class UserLogin(BaseModel):
    """User login request."""
    email: EmailStr
    password: str


class UserResponse(UserBase):
    """User data response."""
    id: int
    role: str
    created_at: datetime
    
    class Config:
        from_attributes = True


class TokenResponse(BaseModel):
    """JWT token response."""
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class RefreshTokenRequest(BaseModel):
    """Refresh token request."""
    refresh_token: str


class PlanResponse(BaseModel):
    """Subscription plan details."""
    id: int
    name: str
    max_words_per_check: int
    monthly_checks: int
    can_export_pdf: bool
    price: float
    
    class Config:
        from_attributes = True


class SubscriptionResponse(BaseModel):
    """User subscription status."""
    id: int
    plan: PlanResponse
    status: str
    start_at: datetime
    end_at: datetime
    
    class Config:
        from_attributes = True


class UserProfileResponse(BaseModel):
    """Complete user profile with subscription."""
    user: UserResponse
    subscription: Optional[SubscriptionResponse] = None
    usage_today: int = 0
    usage_limit: int = 5
