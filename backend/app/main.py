from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(
  title="Refurbished Device Lifecycle & Inspection API",
  description="API Hệ thống quản lý kiểm định và truy xuất vòng đời thiết bị điện tử cũ",
  version="1.0.0"
)

app.add_middleware(
  CORSMiddleware,
  allow_origins=["*"],
  allow_credentials=True,
  allow_methods=["*"],
  allow_headers=["*"],
)

@app.get("/")
def health_check():
  return {"status": "ok", "message": "Backend API is running"}