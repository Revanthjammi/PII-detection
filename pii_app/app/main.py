from fastapi import FastAPI, Request
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
import logging

from app.api.endpoints import router as api_router
from app.core.security import mask_pii

# Configure logging to avoid PII exposure
class PIISafeLogger(logging.Logger):
    def __init__(self, name):
        super().__init__(name)
        
    def warning(self, msg, *args, **kwargs):
        # Mask any potential PII in log messages
        safe_msg = mask_pii(msg, "Unknown")
        super().warning(safe_msg, *args, **kwargs)
        
    def error(self, msg, *args, **kwargs):
        # Mask any potential PII in log messages
        safe_msg = mask_pii(msg, "Unknown")
        super().error(safe_msg, *args, **kwargs)

logging.setLoggerClass(PIISafeLogger)

app = FastAPI(
    title="PII Sentinel",
    description="A Government-Issued PII Detection and Handling System",
    version="1.0.0"
)

# Mount static files and templates
app.mount("/static", StaticFiles(directory="app/static"), name="static")
templates = Jinja2Templates(directory="app/templates")

# Include API router
app.include_router(api_router, prefix="/api/v1")

@app.get("/", response_class=HTMLResponse)
async def read_root(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)