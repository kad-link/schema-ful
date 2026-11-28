from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from .database import SessionLocal
from .models import Customer

app = FastAPI(title="SchemaGuard Customer API")

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/customers")
def list_customers(db: Session = Depends(get_db)):
    return db.scalars(select(Customer).order_by(Customer.id)).all()

@app.get("/customers/{customer_id}")
def get_customer(customer_id: int, db: Session = Depends(get_db)):
    customer = db.get(Customer, customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    return customer

def normalized_email_address(email: str | None) -> str | None:
    if not email or not email.strip():
        return None
    return email.strip().lower()

@app.post('/customers')
def create_customer(full_name: str, email: str | None, db: Session = Depends(get_db)):
    customer = Customer(
        full_name=full_name,
        email=email,
        normalized_email=normalized_email_address(email)
    )
    db.add(customer)
    db.commit()
    db.refresh(customer)
    return customer