from fastapi import FastAPI, APIRouter, UploadFile, File, HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict, EmailStr
from typing import List, Optional
import uuid
from datetime import datetime, timezone, timedelta
import pdfplumber
import re
from passlib.context import CryptContext
import jwt
from emergentintegrations.llm.chat import LlmChat, UserMessage
import asyncio

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Create uploads directory
UPLOADS_DIR = ROOT_DIR / 'uploads'
UPLOADS_DIR.mkdir(exist_ok=True)

# Security
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
security = HTTPBearer()
SECRET_KEY = os.environ.get('JWT_SECRET_KEY', 'your-secret-key-change-in-production')
ALGORITHM = "HS256"

# Emergent LLM Key
EMERGENT_LLM_KEY = os.environ.get('EMERGENT_LLM_KEY')

# Create the main app
app = FastAPI()
api_router = APIRouter(prefix="/api")

# Glossary for word simplification
GLOSSARY = {
    "utilize": {"simple": "use", "explanation": "Means to use something."},
    "implement": {"simple": "put into action", "explanation": "Means to start using a plan or idea."},
    "complex": {"simple": "hard to understand", "explanation": "Means something is not simple."},
    "comprehensive": {"simple": "complete", "explanation": "Including everything that is needed."},
    "facilitate": {"simple": "help", "explanation": "To make something easier."},
    "subsequently": {"simple": "later", "explanation": "Happening after something else."},
    "demonstrate": {"simple": "show", "explanation": "To show how something works."},
    "acquire": {"simple": "get", "explanation": "To obtain something."},
    "sufficient": {"simple": "enough", "explanation": "As much as needed."},
    "numerous": {"simple": "many", "explanation": "A large number of."},
}

# Models
class User(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    email: EmailStr
    username: str
    hashed_password: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class UserSignup(BaseModel):
    email: EmailStr
    username: str
    password: str
    confirm_password: str

class UserLogin(BaseModel):
    username_or_email: str
    password: str

class Document(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    filename: str
    file_path: str
    uploaded_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class ChatMessage(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    document_id: Optional[str] = None
    question: str
    answer: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class ProcessTextRequest(BaseModel):
    text: str

class ChatRequest(BaseModel):
    question: str
    context_text: str

class ProcessedTextResponse(BaseModel):
    raw_text: str
    cleaned_text: str
    simplified_text: str
    bullet_points: List[str]
    summary: str
    difficult_words: List[dict]

class ChatResponse(BaseModel):
    answer: str

# Helper Functions
def hash_password(password: str) -> str:
    return pwd_context.hash(password)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)

def create_access_token(data: dict) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(days=7)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    try:
        payload = jwt.decode(credentials.credentials, SECRET_KEY, algorithms=[ALGORITHM])
        user_id: str = payload.get("sub")
        if user_id is None:
            raise HTTPException(status_code=401, detail="Invalid token")
        user = await db.users.find_one({"id": user_id}, {"_id": 0})
        if user is None:
            raise HTTPException(status_code=401, detail="User not found")
        return User(**user)
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")

# Text Processing Functions
def clean_text(text: str) -> str:
    """Clean and normalize text"""
    # Remove extra whitespace
    text = re.sub(r'\s+', ' ', text)
    # Remove multiple newlines
    text = re.sub(r'\n+', '\n', text)
    # Split long paragraphs
    paragraphs = text.split('\n')
    cleaned_paragraphs = []
    for para in paragraphs:
        if len(para) > 500:
            sentences = re.split(r'(?<=[.!?])\s+', para)
            cleaned_paragraphs.extend(sentences)
        else:
            cleaned_paragraphs.append(para)
    return '\n'.join(cleaned_paragraphs).strip()

def simplify_sentences(text: str) -> str:
    """Simplify long sentences"""
    sentences = re.split(r'(?<=[.!?])\s+', text)
    simplified = []
    for sentence in sentences:
        if len(sentence) > 150:
            # Split long sentences at commas
            parts = sentence.split(', ')
            if len(parts) > 1:
                for i, part in enumerate(parts):
                    if i == 0:
                        simplified.append(part.strip() + '.')
                    else:
                        simplified.append(part.strip().capitalize() + '.')
            else:
                simplified.append(sentence)
        else:
            simplified.append(sentence)
    return ' '.join(simplified)

def replace_difficult_words(text: str, glossary: dict) -> tuple:
    """Replace difficult words with simpler alternatives"""
    used_words = []
    modified_text = text
    
    for word, info in glossary.items():
        pattern = r'\b' + word + r'\b'
        if re.search(pattern, modified_text, re.IGNORECASE):
            modified_text = re.sub(pattern, info['simple'], modified_text, flags=re.IGNORECASE)
            used_words.append({
                'word': word,
                'simple': info['simple'],
                'explanation': info['explanation']
            })
    
    return modified_text, used_words

def to_bullet_points(text: str) -> List[str]:
    """Convert text to bullet points"""
    sentences = re.split(r'(?<=[.!?])\s+', text)
    bullets = []
    for sentence in sentences:
        sentence = sentence.strip()
        if sentence and len(sentence) > 20:
            bullets.append(sentence)
    return bullets[:10]  # Limit to 10 bullet points

def generate_summary(text: str) -> str:
    """Generate a simple rule-based summary"""
    sentences = re.split(r'(?<=[.!?])\s+', text)
    # Take first 3-5 meaningful sentences
    summary_sentences = []
    for sentence in sentences[:7]:
        if len(sentence) > 30 and len(sentence) < 200:
            summary_sentences.append(sentence)
        if len(summary_sentences) >= 3:
            break
    return ' '.join(summary_sentences) if summary_sentences else text[:300] + '...'

def process_text_pipeline(text: str) -> dict:
    """Main text processing pipeline"""
    raw_text = text
    cleaned = clean_text(raw_text)
    simplified = simplify_sentences(cleaned)
    simplified_with_glossary, difficult_words = replace_difficult_words(simplified, GLOSSARY)
    bullets = to_bullet_points(simplified_with_glossary)
    summary = generate_summary(simplified_with_glossary)
    
    return {
        "raw_text": raw_text,
        "cleaned_text": cleaned,
        "simplified_text": simplified_with_glossary,
        "bullet_points": bullets,
        "summary": summary,
        "difficult_words": difficult_words
    }

def extract_text_from_pdf(file_path: str) -> str:
    """Extract text from PDF file"""
    try:
        with pdfplumber.open(file_path) as pdf:
            text = ""
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"
            return text.strip()
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Error extracting PDF text: {str(e)}")

# Auth Routes
@api_router.post("/auth/signup")
async def signup(user_data: UserSignup):
    # Validate passwords match
    if user_data.password != user_data.confirm_password:
        raise HTTPException(status_code=400, detail="Passwords do not match")
    
    # Check if email exists
    existing_email = await db.users.find_one({"email": user_data.email})
    if existing_email:
        raise HTTPException(status_code=400, detail="Email already registered")
    
    # Check if username exists
    existing_username = await db.users.find_one({"username": user_data.username})
    if existing_username:
        raise HTTPException(status_code=400, detail="Username already taken")
    
    # Create user
    user = User(
        email=user_data.email,
        username=user_data.username,
        hashed_password=hash_password(user_data.password)
    )
    
    user_dict = user.model_dump()
    user_dict['created_at'] = user_dict['created_at'].isoformat()
    await db.users.insert_one(user_dict)
    
    # Create token
    token = create_access_token({"sub": user.id, "username": user.username})
    
    return {
        "message": "User created successfully",
        "token": token,
        "user": {"id": user.id, "email": user.email, "username": user.username}
    }

@api_router.post("/auth/login")
async def login(login_data: UserLogin):
    # Find user by email or username
    user_doc = await db.users.find_one({
        "$or": [
            {"email": login_data.username_or_email},
            {"username": login_data.username_or_email}
        ]
    }, {"_id": 0})
    
    if not user_doc:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    user = User(**user_doc)
    
    # Verify password
    if not verify_password(login_data.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    # Create token
    token = create_access_token({"sub": user.id, "username": user.username})
    
    return {
        "message": "Login successful",
        "token": token,
        "user": {"id": user.id, "email": user.email, "username": user.username}
    }

@api_router.get("/auth/me")
async def get_me(current_user: User = Depends(get_current_user)):
    return {
        "id": current_user.id,
        "email": current_user.email,
        "username": current_user.username
    }

# Document Processing Routes
@api_router.post("/process-pdf", response_model=ProcessedTextResponse)
async def process_pdf(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user)
):
    # Validate file type
    if not file.filename.endswith('.pdf'):
        raise HTTPException(status_code=400, detail="Only PDF files are allowed")
    
    # Save file
    file_id = str(uuid.uuid4())
    file_path = UPLOADS_DIR / f"{file_id}_{file.filename}"
    
    try:
        content = await file.read()
        with open(file_path, 'wb') as f:
            f.write(content)
        
        # Extract text
        text = extract_text_from_pdf(str(file_path))
        
        if not text or text.strip() == "":
            raise HTTPException(status_code=400, detail="Could not extract text from PDF. File may be empty or corrupted.")
        
        # Process text
        result = process_text_pipeline(text)
        
        # Save document record
        document = Document(
            user_id=current_user.id,
            filename=file.filename,
            file_path=str(file_path)
        )
        doc_dict = document.model_dump()
        doc_dict['uploaded_at'] = doc_dict['uploaded_at'].isoformat()
        await db.documents.insert_one(doc_dict)
        
        return ProcessedTextResponse(**result)
    
    except Exception as e:
        # Clean up file if error
        if file_path.exists():
            file_path.unlink()
        if isinstance(e, HTTPException):
            raise e
        raise HTTPException(status_code=500, detail=f"Error processing PDF: {str(e)}")

@api_router.post("/process-text", response_model=ProcessedTextResponse)
async def process_text(
    request: ProcessTextRequest,
    current_user: User = Depends(get_current_user)
):
    if not request.text or request.text.strip() == "":
        raise HTTPException(status_code=400, detail="Text cannot be empty")
    
    result = process_text_pipeline(request.text)
    return ProcessedTextResponse(**result)

@api_router.get("/documents")
async def get_user_documents(current_user: User = Depends(get_current_user)):
    documents = await db.documents.find(
        {"user_id": current_user.id},
        {"_id": 0}
    ).sort("uploaded_at", -1).to_list(100)
    
    return {"documents": documents}

# AI Chat Route
@api_router.post("/chat", response_model=ChatResponse)
async def chat_with_document(
    request: ChatRequest,
    current_user: User = Depends(get_current_user)
):
    if not request.question or request.question.strip() == "":
        raise HTTPException(status_code=400, detail="Question cannot be empty")
    
    if not EMERGENT_LLM_KEY:
        raise HTTPException(status_code=500, detail="AI service unavailable right now.")
    
    try:
        # Create LLM chat instance
        chat = LlmChat(
            api_key=EMERGENT_LLM_KEY,
            session_id=f"user_{current_user.id}_{uuid.uuid4()}",
            system_message="You are a friendly tutor helping students understand documents. Answer questions ONLY using the provided document context. Explain concepts clearly and in simple language suitable for beginners. If the answer is not in the context, say so."
        ).with_model("openai", "gpt-5.1")
        
        # Create user message with context
        user_message_text = f"""Document Context:
{request.context_text[:3000]}

Student Question: {request.question}

Please answer based only on the document context above."""
        
        user_message = UserMessage(text=user_message_text)
        
        # Get response
        response = await chat.send_message(user_message)
        
        # Save chat message
        chat_msg = ChatMessage(
            user_id=current_user.id,
            question=request.question,
            answer=response
        )
        chat_dict = chat_msg.model_dump()
        chat_dict['timestamp'] = chat_dict['timestamp'].isoformat()
        await db.chat_messages.insert_one(chat_dict)
        
        return ChatResponse(answer=response)
    
    except Exception as e:
        logger.error(f"Chat error: {str(e)}")
        raise HTTPException(status_code=500, detail="AI service unavailable right now.")

# Include router
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()