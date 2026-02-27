from fastapi import FastAPI, APIRouter, HTTPException, Depends, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, EmailStr, ConfigDict
from typing import List, Optional, Literal
import uuid
from datetime import datetime, timezone, timedelta
import bcrypt
import jwt
from emergentintegrations.llm.chat import LlmChat, UserMessage
from advanced_endpoints import advanced_router, check_and_award_achievements
from notifications import NotificationService
from fastapi.responses import StreamingResponse
from export_service import ExportService
import io

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

SECRET_KEY = os.environ.get('JWT_SECRET', 'studysprint_secret_key_2026')
ALGORITHM = 'HS256'
EMERGENT_LLM_KEY = os.environ['EMERGENT_LLM_KEY']

app = FastAPI()
api_router = APIRouter(prefix="/api")
security = HTTPBearer()

class User(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    email: EmailStr
    name: str
    role: Literal["student", "business"]
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class UserCreate(BaseModel):
    email: EmailStr
    password: str
    name: str
    role: Literal["student", "business"]

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class TokenResponse(BaseModel):
    token: str
    user: User

class Assignment(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    topic: str
    content: str
    ai_generated: bool = False
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class AssignmentCreate(BaseModel):
    topic: str
    content: Optional[str] = ""
    generate_with_ai: bool = False

class PPTOutline(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    title: str
    outline: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class PPTOutlineCreate(BaseModel):
    title: str
    topic: str

class Exam(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    name: str
    date: datetime
    subject: str
    notes: Optional[str] = ""
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class ExamCreate(BaseModel):
    name: str
    date: str
    subject: str
    notes: Optional[str] = ""

class StudyTask(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    title: str
    description: Optional[str] = ""
    completed: bool = False
    due_date: Optional[datetime] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class StudyTaskCreate(BaseModel):
    title: str
    description: Optional[str] = ""
    due_date: Optional[str] = None

class Note(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    title: str
    content: str
    tags: List[str] = []
    shared_with: List[str] = []
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class NoteCreate(BaseModel):
    title: str
    content: str
    tags: List[str] = []

class Resume(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    name: str
    content: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class ResumeCreate(BaseModel):
    name: str
    user_info: str

class Flashcard(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    topic: str
    cards: List[dict]
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class FlashcardCreate(BaseModel):
    topic: str
    content: str

class Sale(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    amount: float
    description: str
    date: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class SaleCreate(BaseModel):
    amount: float
    description: str
    date: Optional[str] = None

class Order(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    customer_name: str
    amount: float
    status: Literal["pending", "delivered"]
    items: List[dict] = []
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class OrderCreate(BaseModel):
    customer_name: str
    amount: float
    status: Literal["pending", "delivered"] = "pending"
    items: List[dict] = []

class Customer(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    name: str
    email: Optional[str] = ""
    phone: Optional[str] = ""
    due_amount: float = 0.0
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class CustomerCreate(BaseModel):
    name: str
    email: Optional[str] = ""
    phone: Optional[str] = ""
    due_amount: float = 0.0

class Expense(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    amount: float
    category: str
    description: str
    date: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class ExpenseCreate(BaseModel):
    amount: float
    category: str
    description: str
    date: Optional[str] = None

class InventoryItem(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    name: str
    quantity: int
    unit_price: float
    low_stock_alert: int = 10
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class InventoryItemCreate(BaseModel):
    name: str
    quantity: int
    unit_price: float
    low_stock_alert: int = 10

class Invoice(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    customer_name: str
    items: List[dict]
    total: float
    content: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class InvoiceCreate(BaseModel):
    customer_name: str
    items: List[dict]

class ChatMessage(BaseModel):
    message: str
    context: Optional[str] = ""

class ReportsResponse(BaseModel):
    total_sales: float
    total_expenses: float
    profit: float
    pending_orders: int
    delivered_orders: int
    low_stock_items: int

def create_token(user_id: str, email: str, role: str) -> str:
    payload = {
        'user_id': user_id,
        'email': email,
        'role': role,
        'exp': datetime.now(timezone.utc) + timedelta(days=7)
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)

async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)) -> dict:
    try:
        token = credentials.credentials
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")

@api_router.post("/auth/register", response_model=TokenResponse)
async def register(user_data: UserCreate):
    existing = await db.users.find_one({"email": user_data.email}, {"_id": 0})
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")
    
    hashed_password = bcrypt.hashpw(user_data.password.encode('utf-8'), bcrypt.gensalt())
    user_obj = User(**user_data.model_dump(exclude={'password'}))
    doc = user_obj.model_dump()
    doc['password'] = hashed_password.decode('utf-8')
    doc['created_at'] = doc['created_at'].isoformat()
    
    await db.users.insert_one(doc)
    token = create_token(user_obj.id, user_obj.email, user_obj.role)
    return TokenResponse(token=token, user=user_obj)

@api_router.post("/auth/login", response_model=TokenResponse)
async def login(credentials: UserLogin):
    user_doc = await db.users.find_one({"email": credentials.email}, {"_id": 0})
    if not user_doc:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    if not bcrypt.checkpw(credentials.password.encode('utf-8'), user_doc['password'].encode('utf-8')):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    user_doc.pop('password')
    if isinstance(user_doc['created_at'], str):
        user_doc['created_at'] = datetime.fromisoformat(user_doc['created_at'])
    user = User(**user_doc)
    token = create_token(user.id, user.email, user.role)
    return TokenResponse(token=token, user=user)

@api_router.get("/auth/me", response_model=User)
async def get_me(current_user: dict = Depends(get_current_user)):
    user_doc = await db.users.find_one({"id": current_user['user_id']}, {"_id": 0, "password": 0})
    if not user_doc:
        raise HTTPException(status_code=404, detail="User not found")
    if isinstance(user_doc['created_at'], str):
        user_doc['created_at'] = datetime.fromisoformat(user_doc['created_at'])
    return User(**user_doc)

async def generate_with_ai(prompt: str, system_message: str = "You are a helpful AI assistant.") -> str:
    try:
        chat = LlmChat(
            api_key=EMERGENT_LLM_KEY,
            session_id=str(uuid.uuid4()),
            system_message=system_message
        ).with_model("gemini", "gemini-3-flash-preview")
        
        response = await chat.send_message(UserMessage(text=prompt))
        return response
    except Exception as e:
        logging.error(f"AI generation error: {e}")
        return "AI service temporarily unavailable. Please try again later."

@api_router.post("/student/assignments", response_model=Assignment)
async def create_assignment(data: AssignmentCreate, current_user: dict = Depends(get_current_user)):
    content = data.content
    if data.generate_with_ai:
        prompt = f"Create a detailed assignment outline and content for the topic: {data.topic}. Include an introduction, main sections, key points, and a conclusion."
        content = await generate_with_ai(prompt, "You are an educational AI assistant helping students with assignments.")
    
    assignment_obj = Assignment(user_id=current_user['user_id'], topic=data.topic, content=content, ai_generated=data.generate_with_ai)
    doc = assignment_obj.model_dump()
    doc['created_at'] = doc['created_at'].isoformat()
    await db.assignments.insert_one(doc)
    
    await check_and_award_achievements(current_user['user_id'], db)
    
    return assignment_obj

@api_router.get("/student/assignments", response_model=List[Assignment])
async def get_assignments(current_user: dict = Depends(get_current_user)):
    docs = await db.assignments.find({"user_id": current_user['user_id']}, {"_id": 0}).to_list(1000)
    for doc in docs:
        if isinstance(doc['created_at'], str):
            doc['created_at'] = datetime.fromisoformat(doc['created_at'])
    return docs

@api_router.post("/student/ppt-outlines", response_model=PPTOutline)
async def create_ppt_outline(data: PPTOutlineCreate, current_user: dict = Depends(get_current_user)):
    prompt = f"Create a PowerPoint presentation outline for: {data.title}. Topic details: {data.topic}. Provide 5-7 slide titles with brief bullet points for each slide."
    outline = await generate_with_ai(prompt, "You are an AI assistant helping create presentation outlines.")
    
    ppt_obj = PPTOutline(user_id=current_user['user_id'], title=data.title, outline=outline)
    doc = ppt_obj.model_dump()
    doc['created_at'] = doc['created_at'].isoformat()
    await db.ppt_outlines.insert_one(doc)
    return ppt_obj

@api_router.get("/student/ppt-outlines", response_model=List[PPTOutline])
async def get_ppt_outlines(current_user: dict = Depends(get_current_user)):
    docs = await db.ppt_outlines.find({"user_id": current_user['user_id']}, {"_id": 0}).to_list(1000)
    for doc in docs:
        if isinstance(doc['created_at'], str):
            doc['created_at'] = datetime.fromisoformat(doc['created_at'])
    return docs

@api_router.post("/student/exams", response_model=Exam)
async def create_exam(data: ExamCreate, current_user: dict = Depends(get_current_user)):
    exam_date = datetime.fromisoformat(data.date) if data.date else datetime.now(timezone.utc)
    exam_obj = Exam(user_id=current_user['user_id'], name=data.name, date=exam_date, subject=data.subject, notes=data.notes)
    doc = exam_obj.model_dump()
    doc['date'] = doc['date'].isoformat()
    doc['created_at'] = doc['created_at'].isoformat()
    await db.exams.insert_one(doc)
    return exam_obj

@api_router.get("/student/exams", response_model=List[Exam])
async def get_exams(current_user: dict = Depends(get_current_user)):
    docs = await db.exams.find({"user_id": current_user['user_id']}, {"_id": 0}).to_list(1000)
    for doc in docs:
        if isinstance(doc['date'], str):
            doc['date'] = datetime.fromisoformat(doc['date'])
        if isinstance(doc['created_at'], str):
            doc['created_at'] = datetime.fromisoformat(doc['created_at'])
    return docs

@api_router.post("/student/tasks", response_model=StudyTask)
async def create_task(data: StudyTaskCreate, current_user: dict = Depends(get_current_user)):
    due_date = datetime.fromisoformat(data.due_date) if data.due_date else None
    task_obj = StudyTask(user_id=current_user['user_id'], title=data.title, description=data.description, due_date=due_date)
    doc = task_obj.model_dump()
    if doc['due_date']:
        doc['due_date'] = doc['due_date'].isoformat()
    doc['created_at'] = doc['created_at'].isoformat()
    await db.study_tasks.insert_one(doc)
    return task_obj

@api_router.get("/student/tasks", response_model=List[StudyTask])
async def get_tasks(current_user: dict = Depends(get_current_user)):
    docs = await db.study_tasks.find({"user_id": current_user['user_id']}, {"_id": 0}).to_list(1000)
    for doc in docs:
        if doc.get('due_date') and isinstance(doc['due_date'], str):
            doc['due_date'] = datetime.fromisoformat(doc['due_date'])
        if isinstance(doc['created_at'], str):
            doc['created_at'] = datetime.fromisoformat(doc['created_at'])
    return docs

@api_router.patch("/student/tasks/{task_id}")
async def toggle_task(task_id: str, current_user: dict = Depends(get_current_user)):
    task = await db.study_tasks.find_one({"id": task_id, "user_id": current_user['user_id']}, {"_id": 0})
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    await db.study_tasks.update_one({"id": task_id}, {"$set": {"completed": not task['completed']}})
    return {"success": True}

@api_router.post("/student/notes", response_model=Note)
async def create_note(data: NoteCreate, current_user: dict = Depends(get_current_user)):
    note_obj = Note(user_id=current_user['user_id'], title=data.title, content=data.content, tags=data.tags)
    doc = note_obj.model_dump()
    doc['created_at'] = doc['created_at'].isoformat()
    await db.notes.insert_one(doc)
    return note_obj

@api_router.get("/student/notes", response_model=List[Note])
async def get_notes(current_user: dict = Depends(get_current_user)):
    docs = await db.notes.find({"user_id": current_user['user_id']}, {"_id": 0}).to_list(1000)
    for doc in docs:
        if isinstance(doc['created_at'], str):
            doc['created_at'] = datetime.fromisoformat(doc['created_at'])
    return docs

@api_router.post("/student/resumes", response_model=Resume)
async def create_resume(data: ResumeCreate, current_user: dict = Depends(get_current_user)):
    prompt = f"Create a professional resume based on this information: {data.user_info}. Include sections for summary, education, skills, experience, and achievements. Format it professionally."
    content = await generate_with_ai(prompt, "You are a professional resume writer AI assistant.")
    
    resume_obj = Resume(user_id=current_user['user_id'], name=data.name, content=content)
    doc = resume_obj.model_dump()
    doc['created_at'] = doc['created_at'].isoformat()
    await db.resumes.insert_one(doc)
    return resume_obj

@api_router.get("/student/resumes", response_model=List[Resume])
async def get_resumes(current_user: dict = Depends(get_current_user)):
    docs = await db.resumes.find({"user_id": current_user['user_id']}, {"_id": 0}).to_list(1000)
    for doc in docs:
        if isinstance(doc['created_at'], str):
            doc['created_at'] = datetime.fromisoformat(doc['created_at'])
    return docs

@api_router.post("/student/flashcards", response_model=Flashcard)
async def create_flashcard(data: FlashcardCreate, current_user: dict = Depends(get_current_user)):
    prompt = f"Create 10 flashcards for studying the following topic: {data.topic}. Content: {data.content}. Format each flashcard as a JSON object with 'question' and 'answer' fields. Return as a JSON array."
    cards_text = await generate_with_ai(prompt, "You are an educational AI creating study flashcards. Return only valid JSON array.")
    
    import json
    try:
        cards = json.loads(cards_text)
    except:
        cards = [{"question": "Sample Question", "answer": "Sample Answer"}]
    
    flashcard_obj = Flashcard(user_id=current_user['user_id'], topic=data.topic, cards=cards)
    doc = flashcard_obj.model_dump()
    doc['created_at'] = doc['created_at'].isoformat()
    await db.flashcards.insert_one(doc)
    return flashcard_obj

@api_router.get("/student/flashcards", response_model=List[Flashcard])
async def get_flashcards(current_user: dict = Depends(get_current_user)):
    docs = await db.flashcards.find({"user_id": current_user['user_id']}, {"_id": 0}).to_list(1000)
    for doc in docs:
        if isinstance(doc['created_at'], str):
            doc['created_at'] = datetime.fromisoformat(doc['created_at'])
    return docs

@api_router.post("/business/sales", response_model=Sale)
async def create_sale(data: SaleCreate, current_user: dict = Depends(get_current_user)):
    sale_date = datetime.fromisoformat(data.date) if data.date else datetime.now(timezone.utc)
    sale_obj = Sale(user_id=current_user['user_id'], amount=data.amount, description=data.description, date=sale_date)
    doc = sale_obj.model_dump()
    doc['date'] = doc['date'].isoformat()
    await db.sales.insert_one(doc)
    return sale_obj

@api_router.get("/business/sales", response_model=List[Sale])
async def get_sales(current_user: dict = Depends(get_current_user)):
    docs = await db.sales.find({"user_id": current_user['user_id']}, {"_id": 0}).to_list(1000)
    for doc in docs:
        if isinstance(doc['date'], str):
            doc['date'] = datetime.fromisoformat(doc['date'])
    return docs

@api_router.post("/business/orders", response_model=Order)
async def create_order(data: OrderCreate, current_user: dict = Depends(get_current_user)):
    order_obj = Order(user_id=current_user['user_id'], customer_name=data.customer_name, amount=data.amount, status=data.status, items=data.items)
    doc = order_obj.model_dump()
    doc['created_at'] = doc['created_at'].isoformat()
    await db.orders.insert_one(doc)
    return order_obj

@api_router.get("/business/orders", response_model=List[Order])
async def get_orders(current_user: dict = Depends(get_current_user)):
    docs = await db.orders.find({"user_id": current_user['user_id']}, {"_id": 0}).to_list(1000)
    for doc in docs:
        if isinstance(doc['created_at'], str):
            doc['created_at'] = datetime.fromisoformat(doc['created_at'])
    return docs

@api_router.patch("/business/orders/{order_id}")
async def update_order_status(order_id: str, status: str, current_user: dict = Depends(get_current_user)):
    await db.orders.update_one({"id": order_id, "user_id": current_user['user_id']}, {"$set": {"status": status}})
    return {"success": True}

@api_router.post("/business/customers", response_model=Customer)
async def create_customer(data: CustomerCreate, current_user: dict = Depends(get_current_user)):
    customer_obj = Customer(user_id=current_user['user_id'], name=data.name, email=data.email, phone=data.phone, due_amount=data.due_amount)
    doc = customer_obj.model_dump()
    doc['created_at'] = doc['created_at'].isoformat()
    await db.customers.insert_one(doc)
    return customer_obj

@api_router.get("/business/customers", response_model=List[Customer])
async def get_customers(current_user: dict = Depends(get_current_user)):
    docs = await db.customers.find({"user_id": current_user['user_id']}, {"_id": 0}).to_list(1000)
    for doc in docs:
        if isinstance(doc['created_at'], str):
            doc['created_at'] = datetime.fromisoformat(doc['created_at'])
    return docs

@api_router.post("/business/expenses", response_model=Expense)
async def create_expense(data: ExpenseCreate, current_user: dict = Depends(get_current_user)):
    expense_date = datetime.fromisoformat(data.date) if data.date else datetime.now(timezone.utc)
    expense_obj = Expense(user_id=current_user['user_id'], amount=data.amount, category=data.category, description=data.description, date=expense_date)
    doc = expense_obj.model_dump()
    doc['date'] = doc['date'].isoformat()
    await db.expenses.insert_one(doc)
    return expense_obj

@api_router.get("/business/expenses", response_model=List[Expense])
async def get_expenses(current_user: dict = Depends(get_current_user)):
    docs = await db.expenses.find({"user_id": current_user['user_id']}, {"_id": 0}).to_list(1000)
    for doc in docs:
        if isinstance(doc['date'], str):
            doc['date'] = datetime.fromisoformat(doc['date'])
    return docs

@api_router.post("/business/inventory", response_model=InventoryItem)
async def create_inventory_item(data: InventoryItemCreate, current_user: dict = Depends(get_current_user)):
    item_obj = InventoryItem(user_id=current_user['user_id'], name=data.name, quantity=data.quantity, unit_price=data.unit_price, low_stock_alert=data.low_stock_alert)
    doc = item_obj.model_dump()
    doc['created_at'] = doc['created_at'].isoformat()
    await db.inventory.insert_one(doc)
    return item_obj

@api_router.get("/business/inventory", response_model=List[InventoryItem])
async def get_inventory(current_user: dict = Depends(get_current_user)):
    docs = await db.inventory.find({"user_id": current_user['user_id']}, {"_id": 0}).to_list(1000)
    for doc in docs:
        if isinstance(doc['created_at'], str):
            doc['created_at'] = datetime.fromisoformat(doc['created_at'])
    return docs

@api_router.patch("/business/inventory/{item_id}")
async def update_inventory(item_id: str, quantity: int, current_user: dict = Depends(get_current_user)):
    await db.inventory.update_one({"id": item_id, "user_id": current_user['user_id']}, {"$inc": {"quantity": quantity}})
    return {"success": True}

@api_router.post("/business/invoices", response_model=Invoice)
async def create_invoice(data: InvoiceCreate, current_user: dict = Depends(get_current_user)):
    total = sum(item.get('price', 0) * item.get('quantity', 1) for item in data.items)
    items_text = "\n".join([f"{item.get('name', 'Item')} - Qty: {item.get('quantity', 1)} - ${item.get('price', 0):.2f}" for item in data.items])
    prompt = f"Create a professional invoice for customer: {data.customer_name}. Items:\n{items_text}\nTotal: ${total:.2f}. Include invoice header, itemized list, subtotal, and total."
    content = await generate_with_ai(prompt, "You are a professional invoice generator.")
    
    invoice_obj = Invoice(user_id=current_user['user_id'], customer_name=data.customer_name, items=data.items, total=total, content=content)
    doc = invoice_obj.model_dump()
    doc['created_at'] = doc['created_at'].isoformat()
    await db.invoices.insert_one(doc)
    return invoice_obj

@api_router.get("/business/invoices", response_model=List[Invoice])
async def get_invoices(current_user: dict = Depends(get_current_user)):
    docs = await db.invoices.find({"user_id": current_user['user_id']}, {"_id": 0}).to_list(1000)
    for doc in docs:
        if isinstance(doc['created_at'], str):
            doc['created_at'] = datetime.fromisoformat(doc['created_at'])
    return docs

@api_router.get("/business/reports", response_model=ReportsResponse)
async def get_reports(current_user: dict = Depends(get_current_user)):
    sales = await db.sales.find({"user_id": current_user['user_id']}, {"_id": 0}).to_list(1000)
    expenses = await db.expenses.find({"user_id": current_user['user_id']}, {"_id": 0}).to_list(1000)
    orders = await db.orders.find({"user_id": current_user['user_id']}, {"_id": 0}).to_list(1000)
    inventory = await db.inventory.find({"user_id": current_user['user_id']}, {"_id": 0}).to_list(1000)
    
    total_sales = sum(s['amount'] for s in sales)
    total_expenses = sum(e['amount'] for e in expenses)
    profit = total_sales - total_expenses
    pending_orders = sum(1 for o in orders if o['status'] == 'pending')
    delivered_orders = sum(1 for o in orders if o['status'] == 'delivered')
    low_stock_items = sum(1 for i in inventory if i['quantity'] <= i['low_stock_alert'])
    
    return ReportsResponse(
        total_sales=total_sales,
        total_expenses=total_expenses,
        profit=profit,
        pending_orders=pending_orders,
        delivered_orders=delivered_orders,
        low_stock_items=low_stock_items
    )

@api_router.post("/ai/chat")
async def ai_chat(message: ChatMessage, current_user: dict = Depends(get_current_user)):
    user = await db.users.find_one({"id": current_user['user_id']}, {"_id": 0})
    context = f"User role: {user['role']}. " + message.context if message.context else f"User role: {user['role']}."
    system_msg = f"You are StudySprint Business+ AI assistant. {context} Provide helpful, concise answers."
    
    response = await generate_with_ai(message.message, system_msg)
    return {"response": response}

app.include_router(api_router)

def setup_advanced_routes(router, db_instance, get_current_user_func):
    """Setup advanced routes with dependencies"""
    from functools import wraps
    
    @router.get("/api/notifications")
    async def get_notifications(current_user: dict = Depends(get_current_user_func)):
        from advanced_endpoints import advanced_router
        notifications = await db_instance.notifications.find(
            {"user_id": current_user['user_id']},
            {"_id": 0}
        ).sort("created_at", -1).to_list(100)
        
        for notif in notifications:
            if isinstance(notif['created_at'], str):
                notif['created_at'] = datetime.fromisoformat(notif['created_at'])
        
        return notifications
    
    @router.patch("/api/notifications/{notification_id}/read")
    async def mark_notification_read(notification_id: str, current_user: dict = Depends(get_current_user_func)):
        result = await db_instance.notifications.update_one(
            {"id": notification_id, "user_id": current_user['user_id']},
            {"$set": {"read": True}}
        )
        if result.modified_count == 0:
            raise HTTPException(status_code=404, detail="Notification not found")
        return {"success": True}
    
    @router.get("/api/achievements")
    async def get_achievements(current_user: dict = Depends(get_current_user_func)):
        achievements = await db_instance.achievements.find(
            {"user_id": current_user['user_id']},
            {"_id": 0}
        ).to_list(100)
        
        for ach in achievements:
            if isinstance(ach['earned_at'], str):
                ach['earned_at'] = datetime.fromisoformat(ach['earned_at'])
        
        return achievements
    
    @router.get("/api/student/stats")
    async def get_student_stats(current_user: dict = Depends(get_current_user_func)):
        if current_user['role'] != 'student':
            raise HTTPException(status_code=403, detail="Student only")
        
        assignments_count = await db_instance.assignments.count_documents({"user_id": current_user['user_id']})
        ai_generated_count = await db_instance.assignments.count_documents({"user_id": current_user['user_id'], "ai_generated": True})
        tasks_count = await db_instance.study_tasks.count_documents({"user_id": current_user['user_id']})
        completed_tasks = await db_instance.study_tasks.count_documents({"user_id": current_user['user_id'], "completed": True})
        notes_count = await db_instance.notes.count_documents({"user_id": current_user['user_id']})
        flashcard_sets = await db_instance.flashcards.count_documents({"user_id": current_user['user_id']})
        
        total_points = (assignments_count * 10) + (completed_tasks * 5) + (notes_count * 3)
        level = min(10, (total_points // 100) + 1)
        
        return {
            "assignments_count": assignments_count,
            "ai_generated_count": ai_generated_count,
            "tasks_count": tasks_count,
            "completed_tasks": completed_tasks,
            "notes_count": notes_count,
            "flashcard_sets": flashcard_sets,
            "total_points": total_points,
            "level": level,
            "next_level_points": level * 100
        }

setup_advanced_routes(app, db, get_current_user)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
