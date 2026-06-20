from fastapi import FastAPI, Depends, HTTPException, status
from pydantic import BaseModel
from typing import List, Optional
from decimal import Decimal
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

app = FastAPI(title="Информационная Система Фотоцентра (ИСФ)")

DATABASE_URL = "postgresql+asyncpg://postgres:root@localhost:5432/photocenter"
engine = create_async_engine(DATABASE_URL)
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)

async def get_db():
    async with AsyncSessionLocal() as session:
        yield session

#схемы валидации данных
class ItemRequest(BaseModel):
    id: int
    quantity: int

class OrderCreateSchema(BaseModel):
    client_phone: str
    client_last_name: Optional[str] = None
    client_first_name: Optional[str] = None
    kiosk_id: int
    kiosk_employee_id: int
    urgency: bool = False
    products: List[ItemRequest] = []
    services: List[ItemRequest] = []

class AssignServiceSchema(BaseModel):
    order_id: int
    service_id: int
    branch_employee_id: int


#ПРИЕМ ЗАКАЗА СОТРУДНИКОМ КИОСКА
@app.post("/api/orders/create", status_code=status.HTTP_201_CREATED)
async def create_order(payload: OrderCreateSchema, db: AsyncSession = Depends(get_db)):
    #поиск или регистрация нового клиента (поиск по телефону)
    res = await db.execute(
        text("SELECT client_id, client_type_id FROM clients WHERE phone = :phone"),
        {"phone": payload.client_phone}
    )
    client = res.fetchone()

    if not client:
        #если не найден, регистрируем как любитель
        res_type = await db.execute(text("SELECT client_type_id FROM client_types WHERE name = 'Любитель'"))
        type_id = res_type.scalar() or 1
        res_cli = await db.execute(
            text("""
                INSERT INTO clients (client_type_id, last_name, first_name, phone) 
                VALUES (:tid, :ln, :fn, :ph) RETURNING client_id
            """),
            {
                "tid": type_id,
                "ln": payload.client_last_name or "Новый",
                "fn": payload.client_first_name or "Клиент",
                "ph": payload.client_phone
            }
        )
        client_id = res_cli.scalar()
        discount = 5
    else:
        client_id, type_id = client.client_id, client.client_type_id
        res_disc = await db.execute(
            text("SELECT personal_discount FROM client_types WHERE client_type_id = :tid"),
            {"tid": type_id}
        )
        discount = res_disc.scalar() or 0

    #создание заголовка заказа
    res_ord = await db.execute(
        text("""
            INSERT INTO orders (client_id, kiosk_id, kiosk_employee_id, urgency, status) 
            VALUES (:cid, :kid, :keid, :urg, 'принят') RETURNING order_id
        """),
        {"cid": client_id, "kid": payload.kiosk_id, "keid": payload.kiosk_employee_id, "urg": payload.urgency}
    )
    order_id = res_ord.scalar()

    total_cost = Decimal("0.00")
    added_products, skipped_products = [], []

    #добавление товаров (с проверкой фактического наличия на складе)
    for p in payload.products:
        res_p = await db.execute(
            text("SELECT stock_quantity, name, price FROM products WHERE product_id = :pid"),
            {"pid": p.id}
        )
        prod = res_p.fetchone()

        if prod and prod.stock_quantity >= p.quantity:
            #списываем со склада киоска
            await db.execute(
                text("UPDATE products SET stock_quantity = stock_quantity - :q WHERE product_id = :pid"),
                {"q": p.quantity, "pid": p.id}
            )
            #фиксируем в составе заказа
            await db.execute(
                text("INSERT INTO order_product_composition (order_id, product_id, quantity) VALUES (:oid, :pid, :q)"),
                {"oid": order_id, "pid": p.id, "q": p.quantity}
            )
            total_cost += Decimal(str(prod.price)) * p.quantity
            added_products.append({"id": p.id, "name": prod.name, "quantity": p.quantity})
        else:
            #если нужных товаров в наличии нет, в заказ они не добавляются
            skipped_products.append({"id": p.id, "name": prod.name if prod else "Неизвестный товар"})

    #расчет стоимости добавленных услуг (передаются в очередь выполнения филиала)
    added_services = []
    for s in payload.services:
        res_s = await db.execute(
            text("SELECT price, name FROM services WHERE service_id = :sid"),
            {"sid": s.id}
        )
        serv = res_s.fetchone()
        if serv:
            total_cost += Decimal(str(serv.price)) * s.quantity
            added_services.append({"id": s.id, "name": serv.name, "quantity": s.quantity})

    #применение скидки
    final_cost = total_cost * (Decimal(1) - (Decimal(discount) / Decimal(100)))
    await db.commit()

    return {
        "status": "success",
        "order_id": order_id,
        "final_cost": float(final_cost),
        "added_products": added_products,
        "skipped_products": skipped_products,
        "services_queued_for_branch": added_services
    }


#ФИКСАЦИЯ ИСПОЛНИТЕЛЯ ФИЛИАЛА
@app.post("/api/branch/assign-employee")
async def assign_branch_employee(payload: AssignServiceSchema, db: AsyncSession = Depends(get_db)):
    try:
        #добавляем запись в order_service_composition
        await db.execute(
            text("""
                INSERT INTO order_service_composition (order_id, service_id, branch_employee_id, quantity) 
                VALUES (:oid, :sid, :beid, 1)
                ON CONFLICT (order_id, service_id, branch_employee_id) 
                DO UPDATE SET quantity = order_service_composition.quantity + 1
            """),
            {"oid": payload.order_id, "sid": payload.service_id, "beid": payload.branch_employee_id}
        )

        #обновляем статус самого заказа на в работе
        await db.execute(
            text("UPDATE orders SET status = 'в работе' WHERE order_id = :oid"),
            {"oid": payload.order_id}
        )
        await db.commit()
        return {"status": "success", "message": "Исполнитель успешно зафиксирован за услугой"}
    except Exception as e:
        await db.rollback()
        raise HTTPException(status_code=400, detail=f"Ошибка при привязке исполнителя: {str(e)}")


#ЛИЧНЫЙ КАБИНЕТ КЛИЕНТА (ДЛЯ PyQt5 GUI)
@app.get("/api/clients/profile/{phone}")
async def get_client_profile(phone: str, db: AsyncSession = Depends(get_db)):
    res = await db.execute(
        text("""
            SELECT c.client_id, c.first_name, c.last_name, t.name as type_name, t.personal_discount 
            FROM clients c 
            JOIN client_types t ON c.client_type_id = t.client_type_id 
            WHERE c.phone = :phone
        """),
        {"phone": phone}
    )
    client = res.fetchone()
    if not client:
        raise HTTPException(status_code=404, detail="Клиент с таким номером не зарегистрирован")

    orders_res = await db.execute(
        text("""
            SELECT order_id, order_date, status, urgency 
            FROM orders 
            WHERE client_id = :cid 
            ORDER BY order_date DESC
        """),
        {"cid": client.client_id}
    )

    return {
        "profile": {
            "first_name": client.first_name,
            "last_name": client.last_name,
            "type": client.type_name,
            "discount": client.personal_discount
        },
        "orders": [
            {
                "id": o.order_id,
                "date": o.order_date.strftime('%Y-%m-%d %H:%M'),
                "status": o.status,
                "urgency": o.urgency
            } for o in orders_res.fetchall()
        ]
    }