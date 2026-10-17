from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
Description = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000)
]
Category = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
Sku = Annotated[str, StringConstraints(pattern=r"^[A-Z0-9][A-Z0-9_-]{0,63}$")]
Money = Annotated[int, Field(strict=True, ge=0, le=2_000_000_000)]
Stock = Annotated[int, Field(strict=True, ge=0, le=1_000_000)]


class Envelope[T](BaseModel):
    status: Literal["success", "error"]
    data: T | None = None
    error_code: str | None = None
    request_id: str


class InputModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PatchModel(InputModel):
    @model_validator(mode="after")
    def reject_empty_or_null(self):
        if not self.model_fields_set:
            raise ValueError("At least one field is required")
        if any(getattr(self, name) is None for name in self.model_fields_set):
            raise ValueError("Fields cannot be null")
        return self


class VariantCreate(InputModel):
    sku: Sku
    size: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20)]
    color: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]
    unit_price_minor: Money
    stock: Stock


class VariantPatch(PatchModel):
    sku: Sku | None = None
    unit_price_minor: Money | None = None
    stock: Stock | None = None


class ProductCreate(InputModel):
    title: Name
    description: Description
    category: Category
    active: bool = True
    variants: list[VariantCreate] = Field(min_length=1, max_length=100)


class ProductPatch(PatchModel):
    title: Name | None = None
    description: Description | None = None
    category: Category | None = None
    active: bool | None = None


class VariantView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    product_id: str
    sku: str
    size: str
    color: str
    unit_price_minor: int
    stock: int


class ProductView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    title: str
    description: str
    category: str
    active: bool
    variants: list[VariantView]


class CatalogPage(BaseModel):
    items: list[ProductView]
    total: int
    limit: int
    offset: int


class ShopVariantView(BaseModel):
    id: str
    size: str
    color: str
    unit_price_minor: int
    available: bool


class ShopProductView(BaseModel):
    id: str
    title: str
    description: str
    category: str
    variants: list[ShopVariantView]


class ShopCatalogPage(BaseModel):
    items: list[ShopProductView]
    total: int
    limit: int
    offset: int


class StoreView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    currency: str


class PolicyView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    topic: str
    content: str
    version: int


class ConversationView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    channel: str
    mode: str
    state: str


class ConversationMode(InputModel):
    mode: Literal["bot", "human"]


class JobAction(InputModel):
    action: Literal["retry", "close"]
    acknowledge_unknown_outcome: bool = False


class EvidenceView(BaseModel):
    type: str
    id: str
    version: str


class AiReplyView(BaseModel):
    model_name: str
    prompt_version: str
    evidence: list[EvidenceView]


class MessageView(BaseModel):
    id: str
    direction: str
    message_type: str
    text: str
    received_at: datetime
    provider_message_id: str | None
    job_id: int | None = None
    processing_state: str | None = None
    delivery_state: str | None = None
    error_code: str | None = None
    attempts: int = 0
    ai: AiReplyView | None = None


class InboxView(BaseModel):
    conversation: ConversationView
    messages: list[MessageView]
    truncated: bool


class HealthView(BaseModel):
    database: Literal["ready"]
    dialect: str
    vector_extension: Literal["ready", "not_applicable"]
