from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import traceback
import os

from app.configs.settings import settings
from app.middlewares.error_handler import ErrorHandlerMiddleware
from app.controllers.api_router import api_router
from app.api.v1.auth_router import router as auth_router
from app.api.v1.registration_router import router as registration_router
from app.celery_app import celery_app

app = FastAPI(
    title=settings.APP_NAME,
    description="API cho ứng dụng đăng bài tự động lên mạng xã hội",
    version="1.0.0",
    debug=True,  # Thêm debug nếu chưa có
)

# 📌 Middleware log lỗi chi tiết cho tất cả các request
@app.middleware("http")
async def log_exceptions(request: Request, call_next):
    try:
        response = await call_next(request)
        return response
    except Exception as e:
        print("🔥🔥🔥 Lỗi xảy ra trong middleware log_exceptions:")
        traceback.print_exc()
        return JSONResponse(
            status_code=500,
            content={"detail": f"Lỗi hệ thống: {str(e)}"},
        )

# Cấu hình CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Middleware xử lý lỗi (nếu bạn có custom handler logic riêng)
app.add_middleware(ErrorHandlerMiddleware)

# Đăng ký router API
app.include_router(api_router, prefix="/api/v1")
app.include_router(auth_router, prefix="/api/v1/auth", tags=["auth"])
app.include_router(registration_router, prefix="/api/v1/registration", tags=["registration"])
app.include_router(registration_router, prefix="/api/v1/users", tags=["users"])

@app.get("/")
def root():
    return {
        "app_name": settings.APP_NAME,
        "version": "1.0.0",
        "description": "API cho ứng dụng đăng bài tự động lên mạng xã hội",
        "documentation": "/docs",
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
