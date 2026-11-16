from fastapi import HTTPException
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
import logging


from app.models.category import Category
from app.models.product import Product
from app.repositories.product_repository import ProductRepository
from app.repositories.order_repository import OrderRepository

logger = logging.getLogger(__name__)
class AdminService:
    def __init__(self, db: Session):
        self.db = db
        self.product_repo = ProductRepository(db)
        self.order_repo = OrderRepository(db)

    def _save(self, entity):
        try:
            return self.product_repo.save(entity)
        except IntegrityError as exc:
            self.db.rollback()
            logger.error("database integrity error: %s")
            raise HTTPException(status_code=409, detail="duplicate or conflicting entry"
            ) from exc

    def _check_product_name(self, name: str,exclude_id: int | None = None):
        product = self.product_repo.get_by_name(name)
        if product and product.product_id != exclude_id:
            raise HTTPException(status_code=409, detail="product name already exists")

    def _check_category_name(self, name: str, exclude_id: int | None = None):
        category = self.db.query(Category).filter(Category.category_name == name).first()
        if category and category.category_id != exclude_id:
            raise HTTPException(status_code=409, detail="category name already exists")

    def _get_category(self, category_id: int):
        category = self.product_repo.get_category_by_id(category_id)
        if not category:
            raise HTTPException(status_code=404, detail="category not found")
        return category

    def _get_product(self, product_id: int):
        product = self.product_repo.get_by_id(product_id)
        if not product:
            raise HTTPException(status_code=404, detail="product not found")
        return product

    def create_product(self, data):
        self._check_product_name(data.product_name)
        self._get_category(data.category_id)
        values=data.model_dump()

        if values["product_url"] is not None:
            values["product_url"] = str(values["product_url"])
        if values["image_url"] is not None:
            values["image_url"] = str(values["image_url"])
        product = Product(**values,is_active=True)
        return self._save(product)

    def update_product(self, product_id: int, data):
        product = self._get_product(product_id)
        
        values = data.model_dump(exclude_unset=True)

        if not values:
            raise HTTPException(
                status_code=422,
                detail="at least one field must be provided for update")

        required_fields = ["product_name", "category_id", "price", "available_quantity","is_active"]
        for field, value in values.items():
            if field in required_fields and value is None:
                raise HTTPException(
                    status_code=422,
                    detail=f"{field} cannot be None"
                )

        if "product_name" in values:
            self._check_product_name(values["product_name"], exclude_id=product_id)
        if "category_id" in values:
            self._get_category(values["category_id"])

        if values.get("product_url") is not None:
            values["product_url"] = str(values["product_url"])
        if values.get("image_url") is not None:
            values["image_url"] = str(values["image_url"])

        for field, value in values.items():
            setattr(product, field, value)

        return self._save(product)

    def delete_product(self, product_id: int):
        product = self._get_product(product_id)

        if not product.is_active:
            raise HTTPException(status_code=409, detail="product is already deactivated")
        product.is_active = False
        self._save(product)
        return {"message": "product deactivated successfully"}

    def create_category(self, data):
        self._check_category_name(data.category_name)
        
        category = Category(category_name=data.category_name)
        return self._save(category)

    def update_category(self, category_id: int, data):
        category = self._get_category(category_id)

        self._check_category_name(data.category_name, exclude_id=category_id)

        category.category_name = data.category_name
        return self._save(category)

    def delete_category(self, category_id: int):
        category = self._get_category(category_id)

        products = self.product_repo.get_products_by_category_id(category_id)
        if products:
            raise HTTPException(status_code=409, detail="category has associated products and cannot be deleted")
        
        try:
            self.product_repo.delete_category(category)
        except Exception as exc:
            self.db.rollback()
            raise HTTPException(
                status_code=409,
                detail="category is referenced by other records and cannot be deleted"
                )from exc

        return {"message": "category deleted successfully"}

    def get_all_orders(self):
        return self.order_repo.get_all_orders()