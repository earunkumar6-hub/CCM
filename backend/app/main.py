import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.v1.router import api_router
from app.auth_middleware import BasicAuthMiddleware
from app.config import settings
from app.database import Base, engine
from app.models import database as _models  # noqa: F401 - ensures models are registered

logging.basicConfig(level=settings.log_level, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

Base.metadata.create_all(bind=engine)

app = FastAPI(title="AI CCM Composition Prototype", version="1.0")

# Order matters: CORS is added last so it ends up outermost, applying CORS
# headers to auth's 401 responses too - otherwise the browser can't even read
# the 401/WWW-Authenticate to prompt for credentials, it just sees a CORS error.
app.add_middleware(BasicAuthMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logging.getLogger("ccm.error").exception("Unhandled error on %s", request.url)
    return JSONResponse(status_code=500, content={"code": "INTERNAL_ERROR", "message": str(exc)})


app.include_router(api_router, prefix="/api/v1")
app.mount("/files", StaticFiles(directory=settings.storage_path), name="files")


@app.get("/health")
def health():
    return {"status": "ok"}
