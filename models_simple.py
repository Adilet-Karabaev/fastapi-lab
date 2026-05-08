from datetime import datetime
from typing import Optional

from sqlmodel import Field, SQLModel

class Tenant(SQLModel, table=True):
    tenant_id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(index=True, max_length=120)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    active: bool = Field(default=True)
