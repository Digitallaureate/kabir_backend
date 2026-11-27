from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .config.settings import settings
from .core.logging import configure_logging
import logging

# Configure logging via the shared helper, driven by settings.LOG_LEVEL.
configure_logging(settings.LOG_LEVEL)
logger = logging.getLogger(__name__)


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.PROJECT_NAME,
        description=settings.PROJECT_DESCRIPTION,
        version=settings.VERSION,
    )

    # CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # 🆔 Request ID Middleware
    from .core.request_id_middleware import RequestIDMiddleware

    app.add_middleware(RequestIDMiddleware)

    # 🔐 Register Firebase Auth Middleware
    from .core.auth_middleware import FirebaseAuthMiddleware

    app.add_middleware(FirebaseAuthMiddleware)

    from .core.error_handler import setup_error_handlers

    setup_error_handlers(app)

    # 🚀 IMPORT AND REGISTER YOUR ROUTES HERE
    from .core.api import register_routes

    register_routes(app)

    return app


app = create_app()


# Add a root endpoint
@app.get("/")
async def root():
    return {"message": settings.PROJECT_NAME, "version": settings.VERSION, "docs": "/docs"}


@app.on_event("startup")
async def startup_event():
    try:
        # Test Firebase connection
        from .database.firebase import firebase_config

        db = firebase_config.get_db()
        logger.info("✅ Firebase connection established successfully")

        # Log registered routes
        logger.info("✅ All routes registered successfully")

    except Exception as e:
        logger.error(f"❌ Firebase connection failed: {e}")
        # You might want to raise this to prevent app startup if Firebase is critical
        # raise e


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("src.main:app", host="127.0.0.1", port=8000, reload=True)
