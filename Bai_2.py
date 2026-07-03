from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field
from typing import Optional, Literal

app = FastAPI()

assets = [
    {"id": 1, "serial_number": "SN-MAC-01", "model": "MacBook Pro M3", "stock_available": 5, "status": "READY"},
    {"id": 2, "serial_number": "SN-DELL-02", "model": "Dell UltraSharp 27", "stock_available": 10, "status": "READY"},
    {"id": 3, "serial_number": "SN-THINK-03", "model": "ThinkPad X1 Carbon", "stock_available": 0, "status": "REPAIRING"}
]

allocations = [
    {
        "id": 1,
        "asset_id": 1,
        "employee_email": "dev.nguyen@company.com",
        "allocated_quantity": 1,
        "start_date": "2026-07-01",
        "duration_months": 12
    }
]

class AssetSchema(BaseModel):
    serial_number: str = Field(..., min_length=1)
    model: str = Field(..., min_length=2, max_length=255)
    stock_available: int = Field(..., ge=0)
    status: Literal["READY", "ALLOCATED", "REPAIRING", "SCRAPPED"]

class AllocationCreate(BaseModel):
    asset_id: int
    employee_email: str = Field(..., pattern=r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$")
    allocated_quantity: int = Field(..., gt=0)
    start_date: str
    duration_months: int = Field(..., ge=1, le=12)

@app.get("/assets")
def get_assets(
    keyword: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    min_stock: Optional[int] = Query(None)
):
    results = assets
    if keyword:
        k = keyword.lower()
        results = [a for a in results if k in a["serial_number"].lower() or k in a["model"].lower()]
    if status:
        results = [a for a in results if a["status"] == status]
    if min_stock is not None:
        results = [a for a in results if a["stock_available"] >= min_stock]
    return results

@app.post("/assets", status_code=201)
def create_asset(asset_in: AssetSchema):
    if any(a["serial_number"] == asset_in.serial_number for a in assets):
        raise HTTPException(status_code=400, detail="Số Serial đã tồn tại trên hệ thống")
    
    new_id = max([a["id"] for a in assets], default=0) + 1
    new_asset = {"id": new_id, **asset_in.dict()}
    assets.append(new_asset)
    return new_asset

@app.get("/assets/{asset_id}")
def get_asset_detail(asset_id: int):
    asset = next((a for a in assets if a["id"] == asset_id), None)
    if not asset:
        raise HTTPException(status_code=404, detail="Không tìm thấy tài sản")
    return asset

@app.put("/assets/{asset_id}")
def update_asset(asset_id: int, asset_in: AssetSchema):
    asset = next((a for a in assets if a["id"] == asset_id), None)
    if not asset:
        raise HTTPException(status_code=404, detail="Không tìm thấy tài sản")
    
    if any(a["serial_number"] == asset_in.serial_number and a["id"] != asset_id for a in assets):
        raise HTTPException(status_code=400, detail="Số Serial đã tồn tại trên hệ thống")
        
    asset.update(asset_in.dict())
    return asset

@app.delete("/assets/{asset_id}")
def delete_asset(asset_id: int):
    global assets
    asset = next((a for a in assets if a["id"] == asset_id), None)
    if not asset:
        raise HTTPException(status_code=404, detail="Không tìm thấy tài sản")
    assets = [a for a in assets if a["id"] != asset_id]
    return {"message": "Xóa tài sản thành công"}

@app.get("/allocations")
def get_all_allocations():
    return allocations

@app.post("/allocations", status_code=201)
def create_allocation(alloc_in: AllocationCreate):
    asset = next((a for a in assets if a["id"] == alloc_in.asset_id), None)
    if not asset:
        raise HTTPException(status_code=404, detail="Không tìm thấy tài sản")

    if asset["status"] != "READY":
        raise HTTPException(
            status_code=400, 
            detail=f"Không thể cấp phát. Thiết bị hiện đang ở trạng thái {asset['status']}."
        )

    if alloc_in.allocated_quantity > asset["stock_available"]:
        raise HTTPException(
            status_code=400, 
            detail=f"Số lượng tồn kho không đủ. Hiện có: {asset['stock_available']}"
        )

    asset["stock_available"] -= alloc_in.allocated_quantity
    
    if asset["stock_available"] == 0:
        asset["status"] = "ALLOCATED"

    new_id = max([al["id"] for al in allocations], default=0) + 1
    new_alloc = {"id": new_id, **alloc_in.dict()}
    allocations.append(new_alloc)
    
    return {
        "message": "Cấp phát tài sản thành công",
        "data": new_alloc,
        "remaining_stock": asset["stock_available"]
    }