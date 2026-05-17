import os
import sys
import uuid
import logging
import datetime as dt
import asyncio
from typing import Optional
from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, HTTPException
from pydantic import BaseModel, EmailStr
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

# Import our custom modular files from the src directory
from src.models import Base, Contact, Template, Campaign, Reminder
from src.scheduler import plan_next_fires, dispatch_due

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger("SystemLogger")

DB_DIR = os.path.abspath("db")
os.makedirs(DB_DIR, exist_ok=True)
DB_URL = f"sqlite:///{os.path.join(DB_DIR, 'email.db')}"

engine = create_engine(DB_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Build out tables fresh on execution
Base.metadata.create_all(bind=engine)

async def background_worker_daemon():
    logger.info("Asynchronous Background Worker Engine Loop successfully active.")
    while True:
        db = SessionLocal()
        try:
            now = dt.datetime.utcnow()
            await plan_next_fires(db, now)
            await dispatch_due(db, now)
        except Exception as e:
            logger.error(f"Worker Loop iteration error: {e}")
        finally:
            db.close()
        await asyncio.sleep(5)

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Setup initial database templates and campaigns on startup
    db = SessionLocal()
    if not db.query(Template).first():
        db.add(Template(
            id="t-101", 
            name="Default Welcome", 
            subject="System Verification Alert Sync Notice", 
            body_md="Hi **{{name}}**,\n\nYour automated validation trace finalized successfully on **{{current_date}}**.\n\nBest, Ops Node"
        ))
        db.add(Campaign(id="camp-101", name="System Performance Audit", template_id="t-101"))
        db.commit()
        logger.info("Database initialized with base seed template references successfully.")
    db.close()
    
    # Launch background loop asynchronously alongside the web server framework threads
    worker_task = asyncio.create_task(background_worker_daemon())
    yield
    worker_task.cancel()

app = FastAPI(title="Modular Email Automation Control Hub", lifespan=lifespan)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

class ContactSchema(BaseModel):
    name: str
    email: EmailStr

class ReminderSchema(BaseModel):
    title: str
    contact_id: str
    campaign_id: str
    start_at_utc: str
    rrule: Optional[str] = None

@app.post("/contacts")
def register_contact(payload: ContactSchema, db: Session = Depends(get_db)):
    existing = db.query(Contact).filter(Contact.email == payload.email).first()
    if existing:
        return {"id": existing.id, "status": "already_exists"}
    cid = str(uuid.uuid4())
    db_obj = Contact(id=cid, name=payload.name, email=payload.email)
    db.add(db_obj)
    db.commit()
    return {"id": cid, "status": "success"}

@app.post("/reminders")
def schedule_reminder(payload: ReminderSchema, db: Session = Depends(get_db)):
    rid = str(uuid.uuid4())
    try:
        parsed_time = dt.datetime.fromisoformat(payload.start_at_utc.replace("Z", "+00:00")).replace(tzinfo=None)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid date format pattern string. Use ISO-8601 standard layout.")
    
    db_obj = Reminder(id=rid, title=payload.title, contact_id=payload.contact_id, campaign_id=payload.campaign_id, start_at_utc=parsed_time, rrule=payload.rrule)
    db.add(db_obj)
    db.commit()
    return {"id": rid, "status": "success"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
    