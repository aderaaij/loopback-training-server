import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.bounds import Int32


class InventoryDate(BaseModel):
    year: Int32
    month: Int32
    day: Int32
    hour: Int32
    minute: Int32


class InventoryItem(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: uuid.UUID
    display_name: str = Field(alias="displayName")
    date: InventoryDate
    complete: bool = False


class InventoryItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    display_name: str
    year: int | None
    month: int | None
    day: int | None
    hour: int | None
    minute: int | None
    complete: bool
    synced_at: datetime
