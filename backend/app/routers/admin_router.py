from fastapi import APIRouter, Depends,status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies.authorization import require_permission

from app.services.admin_services import AdminService

from app.schemas.product_schema import (
    ProductCreate,
    ProductUpdate,
    ProductResponse,
    CategoryCreate,
    CategoryUpdate,
    CategoryResponse
)

from app.schemas.admin_schema import (
    AdminOrderResponse,
    DeleteResponse)

router = APIRouter(prefix="/api/admin", tags=["admin"])

@router.post("/products", response_model=ProductResponse, status_code=status.HTTP_201_CREATED)
def create_product(
    data: ProductCreate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(require_permission)
):
    return AdminService(db).create_product(data)

@router.put("/products/{id}", response_model=ProductResponse)
def update_product(
    id: int,
    data: ProductUpdate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(require_permission)
):
    return AdminService(db).update_product(id, data)

@router.delete("/products/{id}", response_model=DeleteResponse)
def delete_product(
    id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(require_permission)
):
    return AdminService(db).delete_product(id)

@router.post("/categories", response_model=CategoryResponse, status_code=status.HTTP_201_CREATED)
def create_category(
    data: CategoryCreate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(require_permission)
):
    return AdminService(db).create_category(data)

@router.put("/categories/{id}", response_model=CategoryResponse)
def update_category(
    id: int,
    data: CategoryUpdate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(require_permission)
):
    return AdminService(db).update_category(id, data)

@router.delete("/categories/{id}", response_model=DeleteResponse)
def delete_category(
    id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(require_permission)
):
    return AdminService(db).delete_category(id)

@router.get("/orders", response_model=list[AdminOrderResponse])
def get_all_orders(
    db: Session = Depends(get_db),
    current_user: dict = Depends(require_permission)
):
    return AdminService(db).get_all_orders()