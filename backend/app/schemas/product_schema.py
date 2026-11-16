"""Pydantic request and response models for catalog endpoints."""

from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator


class CategoryResponse(BaseModel):
    """Public representation of a product category."""

    category_id: int
    category_name: str

    model_config = ConfigDict(from_attributes=True)

class CategoryCreate(BaseModel):
    """Validated input for creating a product category."""

    category_name: str = Field(min_length=1, max_length=150)

    @field_validator("category_name")
    @classmethod
    def validate_category_name(cls, value: str):
        value = value.strip()
        if not value:
            raise ValueError("Category name cannot be empty or whitespace")
        return value

class CategoryUpdate(CategoryCreate):

    pass


class ProductResponse(BaseModel):
    """Public representation of a catalog product."""

    product_id: int
    product_name: str
    description: str | None
    category_id: int
    price: Decimal
    available_quantity: int
    product_url: str | None
    image_url: str | None

    model_config = ConfigDict(from_attributes=True)


class ProductCreate(BaseModel):
    """Validated input for creating a catalog product."""

    product_name: str = Field(min_length=1, max_length=150)
    description: str | None = None
    category_id: int = Field(gt=0)
    price: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    available_quantity: int = Field(ge=0)
    product_url: HttpUrl | None = None
    image_url: HttpUrl | None = None

    @field_validator("product_name")
    @classmethod
    def validate_product_name(cls, value: str):
        value = value.strip()
        if not value:
            raise ValueError("Product name cannot be empty or whitespace")
        return value

class ProductUpdate(BaseModel):
    product_name: str | None = Field(
        default=None,
        min_length=1,
        max_length=150
    )
    description: str | None = None
    category_id: int | None = Field(default=None, gt=0)
    price: Decimal | None = Field(default=None, gt=0, max_digits=10, decimal_places=2)
    available_quantity: int | None = Field(default=None, ge=0)
    product_url: HttpUrl | None = None
    image_url: HttpUrl | None = None
    is_active: bool | None = None

    @field_validator("product_name")
    @classmethod
    def validate_product_name(cls, value: str):
        if value is  None:
            return value
        value = value.strip()
        if not value:
            raise ValueError("Product name cannot be empty or whitespace")
        return value