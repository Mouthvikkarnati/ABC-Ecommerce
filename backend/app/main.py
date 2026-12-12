"""Create the FastAPI application and register routes and error handlers."""

# FastAPI supplies these handler arguments even when a handler does not use all
# of them.
# pylint: disable=unused-argument
import logging
import time
from uuid import uuid4
from dotenv import load_dotenv
load_dotenv()
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.encoders import jsonable_encoder
from starlette.exceptions import HTTPException as StarletteHTTPException
from sqlalchemy.exc import SQLAlchemyError


from app.routers.user_router import router as user_router
from app.routers.product_router import router as product_router
from app.routers.cart_router import router as cart_router
from app.routers.order_router import router as order_router
from app.utils.exceptions import AppException
from app.utils.logging_config import request_id_context, setup_logging

from app.routers.auth_router import router as auth_router
from app.routers.admin_router import router as admin_router
from app.routers.payment_router import router as payment_router
from app.routers.fulfillment_router import router as fulfillment_router
from app.routers.email_router import router as email_router
from app.routers.super_admin_router import router as super_admin_router
from app.services.email_service import EmailConfigurationError

setup_logging()

app = FastAPI(
    title="ABC Online Shopping API",
    description="Backend API for an online shopping application",
    version="1.0.0"
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173","http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

logger = logging.getLogger(__name__)
logger.info("Logger has been set up")

@app.middleware("http")
async def log_requests(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID", "").strip()
    if not request_id or len(request_id) > 128:
        request_id = uuid4().hex
    context_token = request_id_context.set(request_id)
    start_time = time.perf_counter()
    try:
        response = await call_next(request)
        duration = (time.perf_counter() - start_time) * 1000
        response.headers["X-Request-ID"] = request_id
        logger.info(
            "request.completed",
            extra={
                "http_method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "duration_ms": round(duration, 2),
            },
        )
        return response
    except Exception:
        logger.exception(
            "request.failed",
            extra={"http_method": request.method, "path": request.url.path},
        )
        raise
    finally:
        request_id_context.reset(context_token)

app.include_router(auth_router)
app.include_router(user_router)
app.include_router(product_router,prefix="/api",tags=["products and Categories"])
app.include_router(cart_router)
app.include_router(order_router)
app.include_router(admin_router)
app.include_router(payment_router)
app.include_router(fulfillment_router)
app.include_router(email_router)
app.include_router(super_admin_router)



@app.get("/")
def home():
    """Return the API's root status message."""
    return {"message": "ABC Online Shopping API is running"}


@app.get("/health")
def health():
    """Return the service health status."""
    return {"status": "healthy"}

@app.exception_handler(AppException)
async def app_exception_handler(request: Request, exc: AppException):
    """Serialize application-specific exceptions into API responses."""
    return JSONResponse(
        status_code=exc.status_code,
        content={"success": False, "message": exc.message}
    )

@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    """Serialize HTTP exceptions into the standard API response format."""
    return JSONResponse(
        status_code=exc.status_code,
        content={"success": False, "message": str(exc.detail)}
    )
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Serialize request validation failures with their field errors."""
    errors = [{key: value for key, value in error.items() if key in {"loc", "msg", "type"}} for error in exc.errors()]
    logger.warning("request.validation_failed", extra={"path": request.url.path})
    return JSONResponse(
        status_code=422,
        content={"success": False, "message": "; ".join(error["msg"] for error in errors), "errors": jsonable_encoder(errors)}
    )


@app.exception_handler(EmailConfigurationError)
async def email_configuration_exception_handler(request: Request, exc: EmailConfigurationError):
    logger.error("email.configuration_unavailable")
    return JSONResponse(status_code=503, content={"success": False, "message": str(exc)})
@app.exception_handler(SQLAlchemyError)
async def sqlalchemy_exception_handler(request: Request, exc: SQLAlchemyError):
    """Log database failures and return a generic server error."""
    logger.exception("Database error")
    return JSONResponse(
        status_code=500,
        content={"success": False, "message": "A database error occurred."}

    )

@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """Log unexpected failures and return a generic server error."""
    logger.exception("Unexpected error")
    return JSONResponse(
        status_code=500,
        content={"success": False, "message": "An unexpected error occurred."}
    )
