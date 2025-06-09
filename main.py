from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.configs.settings import settings
from app.middlewares.error_handler import ErrorHandlerMiddleware
from app.controllers.api_router import api_router
app = FastAPI(
    title=settings.APP_NAME,
    description="API cho ứng dụng đăng bài tự động lên mạng xã hội",
    version="1.0.0",
)

# Cấu hình CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Middleware xử lý lỗi
app.add_middleware(ErrorHandlerMiddleware)
# Đăng ký router API
app.include_router(api_router, prefix="/api")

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
# uvicorn main:app --host 0.0.0.0 --port 8000 --reload
# netstat -ano | findstr :8000
# taskkill /PID 1234 /F
