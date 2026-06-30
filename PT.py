"""
[Phân tích] API Update thông tin sản phẩm
API: PUT /products/{product_id}
"""

from fastapi import FastAPI, HTTPException, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator

app = FastAPI(title="Product Update API")


# 1. "DATABASE" GIẢ LẬP (DICT - GIẢI PHÁP ĐƯỢC CHỌN)
# products_db: dict khóa là id -> tra cứu O(1) thay vì duyệt list O(n)
products_db: dict[int, dict] = {
    1: {"id": 1, "code": "SP001", "name": "Keyboard", "price": 500000, "stock": 10},
    2: {"id": 2, "code": "SP002", "name": "Mouse", "price": 300000, "stock": 5},
}

# code_index: dict phụ ánh xạ code -> id, dùng để kiểm tra trùng code ở O(1)
# thay vì phải duyệt lại toàn bộ products_db lần thứ hai.
code_index: dict[str, int] = {p["code"]: p["id"] for p in products_db.values()}


# 2. SCHEMA (REQUEST BODY) - PYDANTIC BASEMODEL
class ProductUpdate(BaseModel):
    code: str = Field(..., min_length=1, description="Mã sản phẩm, không trùng sản phẩm khác")
    name: str = Field(..., description="Tên sản phẩm, không được rỗng")
    price: float = Field(..., description="Giá bán, phải lớn hơn 0")
    stock: int = Field(..., description="Số lượng tồn kho, phải >= 0")

    @field_validator("code")
    @classmethod
    def validate_code(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("code không được để trống")
        return cleaned

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("name không được để trống")
        return cleaned

    @field_validator("price")
    @classmethod
    def validate_price(cls, value: float) -> float:
        if value <= 0:
            raise ValueError("price phải lớn hơn 0")
        return value

    @field_validator("stock")
    @classmethod
    def validate_stock(cls, value: int) -> int:
        if value < 0:
            raise ValueError("stock phải lớn hơn hoặc bằng 0")
        return value


# 3. XỬ LÝ LỖI VALIDATION (name rỗng / price <= 0 / stock < 0)
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request, exc: RequestValidationError):
    errors = []
    for err in exc.errors():
        field = ".".join(str(loc) for loc in err["loc"] if loc != "body")
        errors.append({"field": field, "message": err["msg"]})
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"detail": "Dữ liệu không hợp lệ", "errors": errors},
    )


# 4. HÀM TRA CỨU (TÁCH RIÊNG, TÁI SỬ DỤNG CHO CÁC API KHÁC)
def find_product_by_id(product_id: int) -> dict | None:
    """Tra cứu sản phẩm theo id - O(1) nhờ dict."""
    return products_db.get(product_id)


def is_code_duplicated(code: str, exclude_id: int) -> bool:
    """Kiểm tra code đã thuộc về sản phẩm KHÁC hay chưa - O(1) nhờ code_index."""
    owner_id = code_index.get(code)
    return owner_id is not None and owner_id != exclude_id


# 5. ENDPOINT: PUT /products/{product_id}
@app.put("/products/{product_id}", status_code=status.HTTP_200_OK)
def update_product(product_id: int, payload: ProductUpdate):
    """
    Cập nhật thông tin sản phẩm.

    - Bẫy 1: product_id không tồn tại -> 404 {"detail": "Product not found"}
    - Bẫy 2: code trùng với sản phẩm khác -> 400 {"detail": "Product code already exists"}
    - name rỗng / price <= 0 / stock < 0 -> 422 (Pydantic tự validate)
    """
    product = find_product_by_id(product_id)
    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product not found",
        )

    if is_code_duplicated(payload.code, exclude_id=product_id):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Product code already exists",
        )

    # Đồng bộ lại code_index nếu code thay đổi
    old_code = product["code"]
    if old_code != payload.code:
        code_index.pop(old_code, None)
        code_index[payload.code] = product_id

    # Cập nhật dữ liệu sản phẩm
    product.update(
        {
            "code": payload.code,
            "name": payload.name,
            "price": payload.price,
            "stock": payload.stock,
        }
    )

    return product


# 6. (Tuỳ chọn) Endpoint phụ trợ để kiểm tra dữ liệu
@app.get("/products")
def list_products():
    return list(products_db.values())


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)