from fastapi import FastAPI, HTTPException, Depends, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel
from typing import List, Optional, Dict, Any, Tuple
import uvicorn
import os
from dotenv import load_dotenv
import logging
import json
import hashlib
from pathlib import Path
from datetime import datetime
from pathlib import Path
import aiofiles
import uuid
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_community.vectorstores import Chroma
from PyPDF2 import PdfReader
from backend.services.voice_service import VoiceService
from fastapi.responses import FileResponse
import mimetypes
# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="Voice FAQ Agent API",
    description="AI-powered voice FAQ system for organizational policies",
    version="1.0.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Security
security = HTTPBearer()

# Simple in-memory storage
users_db = {}
documents_db = {}
questions_db = []

# Simple models
class QuestionRequest(BaseModel):
    question: str
    generate_audio: bool = True

class Citation(BaseModel):
    document_id: str
    document_name: str
    confidence: float
    excerpt: str

class QuestionResponse(BaseModel):
    answer: str
    citations: List[Citation]
    confidence_score: float
    audio_url: Optional[str] = None
    question_text: Optional[str] = None
    processing_time: float
    user_id: str
    timestamp: datetime

class UserLogin(BaseModel):
    email: str
    password: str

class UserRegister(BaseModel):
    email: str
    password: str
    full_name: str
    department: str
    role: str = "employee"

# Simple auth service
class SimpleAuthService:
    def __init__(self):
        # Create default admin user
        self.users = {
            "admin@company.com": {
                "user_id": "admin-001",
                "email": "admin@company.com",
                "password": "admin123",
                "full_name": "System Administrator",
                "department": "IT",
                "role": "admin",
                "created_at": datetime.now(),
                "is_active": True
            },
            "hr@company.com": {
                "user_id": "hr-001",
                "email": "hr@company.com",
                "password": "hr123",
                "full_name": "HR Manager",
                "department": "HR",
                "role": "hr",
                "created_at": datetime.now(),
                "is_active": True
            },
            "employee@company.com": {
                "user_id": "emp-001",
                "email": "employee@company.com",
                "password": "emp123",
                "full_name": "Test Employee",
                "department": "General",
                "role": "employee",
                "created_at": datetime.now(),
                "is_active": True
            }
        }
    
    def login(self, email: str, password: str):
        if email in self.users and self.users[email]["password"] == password:
            return self.users[email]
        return None
    
    def get_user(self, user_id: str):
        for user in self.users.values():
            if user["user_id"] == user_id:
                return user
        return None

# RAG components (lightweight, file-based)
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_community.vectorstores import Chroma
from PyPDF2 import PdfReader

class SimpleDocumentService:
    def __init__(self, persist_dir: str = "./chroma_simple"):
        self.persist_dir = persist_dir
        self.vectorstore: Optional[Chroma] = None
        self.embeddings: Optional[GoogleGenerativeAIEmbeddings] = None

    def _load_pdf_text(self, pdf_path: Path):
        reader = PdfReader(str(pdf_path))
        pages = []
        for page in reader.pages:
            try:
                text = page.extract_text() or ""
            except Exception:
                text = ""
            pages.append(text)
        return "\n".join(pages), pages

    def build_or_load_index(self, gemini_api_key: str):
        print(f"DEBUG: Initializing embeddings and vector store at {self.persist_dir}")
        self.embeddings = GoogleGenerativeAIEmbeddings(
            google_api_key=gemini_api_key, model="models/text-embedding-004"
        )
        self.vectorstore = Chroma(
            collection_name="policy_documents_simple",
            embedding_function=self.embeddings,
            persist_directory=self.persist_dir,
        )
        # Avoid re-indexing on reloads
        marker = Path(self.persist_dir) / ".indexed"
        if marker.exists():
            print("DEBUG: Index already built; skipping re-index")
            return

        dataset_dir = Path(__file__).resolve().parents[1] / "uploads"
        candidates = [
            dataset_dir / "Cyber Security Policy Template.pdf",
            dataset_dir / "HR Policy Manual 2023 (8).pdf",
        ]

        splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000, chunk_overlap=200, separators=["\n\n", "\n", " ", ""]
        )

        to_add_texts, to_add_meta, to_add_ids = [], [], []
        for pdf in candidates:
            if not pdf.exists():
                print(f"WARN: Dataset file not found: {pdf}")
                continue
            full_text, _ = self._load_pdf_text(pdf)
            chunks = splitter.split_text(full_text)
            print(f"DEBUG: Loaded {pdf.name} -> {len(chunks)} chunks")
            for idx, chunk in enumerate(chunks):
                to_add_texts.append(chunk)
                to_add_meta.append({"document_name": pdf.name, "chunk_index": idx})
                to_add_ids.append(f"{pdf.name}::{idx}")

        if to_add_texts:
            self.vectorstore.add_texts(texts=to_add_texts, metadatas=to_add_meta, ids=to_add_ids)
            try:
                self.vectorstore.persist()
            except Exception:
                pass
            marker.parent.mkdir(parents=True, exist_ok=True)
            marker.write_text("ok")
            print(f"DEBUG: Indexed {len(to_add_texts)} chunks into Chroma")

    def similarity_search(self, query: str, k: int = 5):
        if not self.vectorstore:
            return []
        try:
            results = self.vectorstore.similarity_search_with_relevance_scores(query, k=k)
        except Exception:
            # Fallback for older LC APIs
            results = [(d, s) for d, s in self.vectorstore.similarity_search_with_score(query, k=k)]

        matches = []
        for doc, score in results:
            meta = doc.metadata or {}
            matches.append({
                "document_id": f"{meta.get('document_name','doc')}-{meta.get('chunk_index',0)}",
                "document_name": meta.get("document_name", "Unknown Document"),
                "excerpt": (doc.page_content[:400] + "...") if len(doc.page_content) > 400 else doc.page_content,
                "confidence": float(score),
            })
        # Deduplicate by document_id to avoid repeated context
        seen = set()
        deduped = []
        for m in matches:
            if m["document_id"] in seen:
                continue
            seen.add(m["document_id"])
            deduped.append(m)
        return deduped

# Simple RAG service
class SimpleRAGService:
    def __init__(self):
        self.gemini_api_key = "your_gemini_api_key_here"  # Replace with actual key or fetch from env
        

        self.document_service = SimpleDocumentService()
        self.document_service.build_or_load_index(self.gemini_api_key)
        # Add some sample documents
        #self._add_sample_documents()
    
    # def _add_sample_documents(self):
    #     # Add sample HR policy
    #     hr_policy = """
    #     HR Policy Manual 2023
        
    #     Leave Policy:
    #     - Annual Leave: 20 days per year
    #     - Sick Leave: 10 days per year
    #     - Personal Leave: 5 days per year
    #     - Leave requests must be submitted 2 weeks in advance
    #     - Emergency leave can be approved by immediate supervisor
        
    #     Benefits:
    #     - Health Insurance: Company covers 80% of premium
    #     - Dental Insurance: Company covers 50% of premium
    #     - 401k: Company matches up to 6% of salary
    #     - Life Insurance: Company provides $50,000 coverage
        
    #     Work Hours:
    #     - Standard work week: 40 hours
    #     - Flexible hours: 7 AM to 6 PM
    #     - Remote work: Up to 2 days per week with manager approval
    #     """
        
    #     # Add sample IT policy
    #     it_policy = """
    #     IT Security Policy
        
    #     Password Requirements:
    #     - Minimum 8 characters
    #     - Must contain uppercase, lowercase, number, and special character
    #     - Must be changed every 90 days
    #     - Cannot reuse last 5 passwords
        
    #     VPN Access:
    #     - Required for remote work
    #     - Available 24/7
    #     - Contact IT support for setup: it-support@company.com
        
    #     Software Installation:
    #     - Only approved software allowed
    #     - Submit request to IT department
    #     - No personal software on company devices
        
    #     Data Security:
    #     - All data must be backed up daily
    #     - Use company-approved cloud storage only
    #     - Report security incidents immediately
    #     """
        
    #     self.document_service.add_document("HR Policy Manual 2023.pdf", hr_policy, "hr")
    #     self.document_service.add_document("IT Security Policy.pdf", it_policy, "it")
    
    async def process_question(self, question: str, user_id: str):
        start_time = datetime.now()
        
        try:
            print(f"\n=== DEBUG: Processing Question ===")
            print(f"Question: {question}")
            print(f"User ID: {user_id}")

            # Simple intent handling for small-talk and utilities
            small_talk_map = {
                "hi": "Hi! How can I help you with HR, IT, or company policies today?",
                "hello": "Hello! Ask me about leave, benefits, VPN, password policy, and more.",
                "hey": "Hey there! What would you like to know about our policies?",
                "help": "You can ask: 'What is the leave policy?', 'Password requirements', 'VPN access', 'Benefits overview'."
            }
            normalized_q = question.strip().lower()
            if normalized_q in small_talk_map:
                answer = small_talk_map[normalized_q]
                processing_time = (datetime.now() - start_time).total_seconds()
                print(f"DEBUG: Matched small-talk intent -> '{normalized_q}'")
                return QuestionResponse(
                    answer=answer,
                    citations=[],
                    confidence_score=0.9,
                    processing_time=processing_time,
                    user_id=user_id,
                    timestamp=datetime.now()
                )
            
            # Search for relevant documents
            search_results = self.document_service.similarity_search(question)
            print(f"Search results found: {len(search_results)}")
            
            # Create context from search results
            context = ""
            citations = []
            
            for result in search_results:
                context += f"Document: {result['document_name']}\n{result['excerpt']}\n\n"
                citations.append(Citation(
                    document_id=result["document_id"],
                    document_name=result["document_name"],
                    confidence=result["confidence"],
                    excerpt=result["excerpt"]
                ))
            
            print(f"Context created: {len(context)} characters")
            print(f"Citations: {len(citations)}")
            
            # Generate answer using Gemini API; if no context, ask Gemini directly with safety guard
            if context.strip():
                answer = await self._generate_answer_with_gemini(question, context)
            else:
                fallback_context = (
                    "General organizational assistant for HR and IT. If policy details are not available, "
                    "provide best-practice guidance and suggest contacting HR or IT for official policy."
                )
                answer = await self._generate_answer_with_gemini(question, fallback_context)
            
            # Calculate processing time
            processing_time = (datetime.now() - start_time).total_seconds()
            top_conf = max((c.confidence for c in citations), default=0.0)
            
            print(f"Final answer: {answer}")
            print(f"Processing time: {processing_time}s")
            print(f"=== END DEBUG ===\n")
            
            return QuestionResponse(
                answer=answer,
                citations=citations,
                confidence_score=float(top_conf) if top_conf else (0.8 if context.strip() else 0.5),
                question_text=question,
                processing_time=processing_time,
                user_id=user_id,
                timestamp=datetime.now()
            )
            
        except Exception as e:
            print(f"ERROR in process_question: {str(e)}")
            logger.error(f"Error processing question: {str(e)}")
            # Return a fallback answer
            return QuestionResponse(
                answer="I'm sorry, I couldn't process your question at the moment. Please try again later.",
                citations=[],
                confidence_score=0.0,
                processing_time=(datetime.now() - start_time).total_seconds(),
                user_id=user_id,
                timestamp=datetime.now()
            )
    
    async def _generate_answer_with_gemini(self, question: str, context: str):
        try:
            print(f"\n=== DEBUG: Gemini API Call ===")
            print(f"Question: {question}")
            print(f"Context: {context}")
            print(f"API Key: {self.gemini_api_key[:10]}..." if self.gemini_api_key else "No API Key")
            
            import google.generativeai as genai
            
            if not self.gemini_api_key:
                print("ERROR: No Gemini API key configured")
                return "Gemini API key not configured. Please contact your administrator."
            
            genai.configure(api_key=self.gemini_api_key)
            model = genai.GenerativeModel('gemini-2.0-flash')
            
            prompt = f"""
            Based on the following context from company documents, answer the user's question.
            Provide a clear, informative response with modest detail. Structure the answer as follows:
            1) A one-sentence direct answer at the top.
            2) A short explanation that cites relevant parts of the provided context (mention document names when used).
            3) A brief practical 'Next steps' or 'Where to find more information' line.
            If the answer cannot be found in the provided documents, say so clearly and suggest what to do next (who to contact or where to look).
            Avoid adding information not supported by the context.

            Context:
            {context}

            Question: {question}

            Answer:
            """
            
            print(f"Prompt sent to Gemini: {prompt}")
            
            response = model.generate_content(prompt)
            answer = response.text
            
            print(f"Gemini Response: {answer}")
            print(f"=== END DEBUG ===\n")
            
            return answer
            
        except Exception as e:
            print(f"ERROR in Gemini API call: {str(e)}")
            logger.error(f"Gemini API error: {str(e)}")
            return "I'm having trouble connecting to the AI service. Please try again later."

# Initialize services
auth_service = SimpleAuthService()
rag_service = SimpleRAGService()
voice_service = VoiceService()

# Dependency to get current user - with bypass for demo mode
async def get_current_user(credentials: Optional[HTTPAuthorizationCredentials] = Depends(security)):
    try:
        # If no credentials provided, return default admin user for demo mode
        if not credentials:
            return auth_service.users["admin@company.com"]
            
        # For simplicity, we'll use a basic token system
        # In production, use proper JWT tokens
        token = credentials.credentials
        if token == "demo-token" or token == "admin-token":
            return auth_service.users["admin@company.com"]
        elif token == "hr-token":
            return auth_service.users["hr@company.com"]
        elif token == "emp-token":
            return auth_service.users["employee@company.com"]
        else:
            raise HTTPException(status_code=401, detail="Invalid token")
    except Exception as e:
        # If authentication fails, return default admin user for demo mode
        return auth_service.users["admin@company.com"]

@app.get("/")
async def root():
    return {"message": "Voice FAQ Agent API is running"}

@app.get("/health")
async def health_check():
    return {"status": "healthy", "services": {"rag": "healthy", "auth": "healthy"}}

@app.post("/auth/login")
async def login(user_data: UserLogin):
    try:
        user = auth_service.login(user_data.email, user_data.password)
        if user:
            # Return a simple token (in production, use proper JWT)
            token = f"{user['role']}-token"
            return {
                "access_token": token,
                "token_type": "bearer",
                "user_id": user["user_id"],
                "message": "Login successful"
            }
        else:
            raise HTTPException(status_code=401, detail="Invalid email or password")
    except Exception as e:
        raise HTTPException(status_code=401, detail=str(e))

@app.get("/auth/profile")
async def get_profile(current_user: dict = Depends(get_current_user)):
    return current_user

@app.post("/voice/process", response_model=QuestionResponse)

async def process_voice_question(
    request: QuestionRequest,
    current_user: dict = Depends(get_current_user)
):
    print("DEBUG: /voice/process endpoint")
    try:
        response = await rag_service.process_question(
            question=request.question,
            user_id=current_user["user_id"]
        )
        return response
    except Exception as e:
        logger.error(f"Error processing question: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/documents")
async def list_documents(current_user: dict = Depends(get_current_user)):
    try:
        documents = []
        # First include any documents uploaded via the upload endpoint (in-memory store)
        for doc in documents_db.values():
            documents.append({
                "document_id": doc.get("document_id"),
                "filename": doc.get("filename"),
                "category": doc.get("category"),
                "upload_date": doc.get("upload_date"),
                "file_size": doc.get("file_size"),
                "processed": doc.get("processed", False)
            })
        # Some runs may not populate a documents dict on the document service.
        # Be defensive: if it's present, use it; otherwise, fall back to listing PDF files from the Dataset folder.
        doc_store = getattr(rag_service.document_service, 'documents', None)
        if doc_store:
            for doc in doc_store.values():
                documents.append({
                    "document_id": doc.get("document_id"),
                    "filename": doc.get("filename"),
                    "category": doc.get("category"),
                    "upload_date": doc.get("upload_date"),
                    "file_size": len(doc.get("content", "")),
                    "processed": doc.get("processed", False)
                })
            return {"documents": documents}

    # Fallback: list PDF files from Dataset directory so the frontend has something to show
        dataset_dir = Path(__file__).resolve().parents[1] / "uploads"
        if dataset_dir.exists():
            for pdf in dataset_dir.glob("*.pdf"):
                try:
                    stat = pdf.stat()
                    documents.append({
                        "document_id": pdf.stem,
                        "filename": pdf.name,
                        "category": "general",
                        "upload_date": datetime.fromtimestamp(stat.st_mtime),
                        "file_size": stat.st_size,
                        "processed": False
                    })
                except Exception:
                    # ignore individual file errors
                    continue

        return {"documents": documents}
    except Exception as e:
        logger.exception("Error listing documents")
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/documents/upload")
async def upload_document(
    file: UploadFile = File(...),
    category: str = Form("general"),
    current_user: dict = Depends(get_current_user)
):
    """Accept a document upload, save file to server, and register metadata.
    Only users with admin role may upload (frontend already gates the button).
    """
    try:
        # Simple permission guard: only admin can upload in this lightweight demo
        if not current_user or current_user.get("role") != "admin":
            raise HTTPException(status_code=403, detail="Insufficient permissions to upload documents")

        # uploads_dir = Path(__file__).resolve().parents[1] / "uploads"
        uploads_dir = Path(__file__).resolve().parents[1] / "uploads"
        uploads_dir.mkdir(parents=True, exist_ok=True)

        # Use original filename for readability. Avoid overwriting by adding a numeric suffix if needed.
        original_name = Path(file.filename).name
        dest = uploads_dir / original_name
        base = dest.stem
        ext = dest.suffix
        counter = 1
        while dest.exists():
            dest = uploads_dir / f"{base}({counter}){ext}"
            counter += 1

        # Use a stable file_id internally
        file_id = str(uuid.uuid4())

        # Save file contents asynchronously in chunks (streaming) to support large files
        CHUNK_SIZE = 1024 * 1024  # 1MB
        async with aiofiles.open(dest, 'wb') as out_file:
            while True:
                chunk = await file.read(CHUNK_SIZE)
                if not chunk:
                    break
                await out_file.write(chunk)

        # Register in simple in-memory document store
        # Avoid duplicate entries for the same stored filename
        existing = None
        for did, d in documents_db.items():
            if d.get("stored_filename") == dest.name:
                existing = did
                break

        if existing:
            # Update metadata (size / date) and return existing id
            documents_db[existing].update({
                "file_size": dest.stat().st_size,
                "upload_date": datetime.now(),
                "category": category,
            })
            return {"message": "Upload successful (updated)", "document_id": existing}

        documents_db[file_id] = {
            "document_id": file_id,
            "filename": file.filename,
            "stored_filename": dest.name,
            "category": category,
            "upload_date": datetime.now(),
            "file_size": dest.stat().st_size,
            "processed": False,
            "content": ""  # not loading full content here; processing can be added later
        }

        return {"message": "Upload successful", "document_id": file_id}

    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Error uploading document: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/voice/upload-audio", response_model=QuestionResponse)
async def upload_audio_question(
    audio_file: UploadFile = File(...),
    current_user: dict = Depends(get_current_user)
):
    try:
        # 1) Speech-to-text
        question_text = await voice_service.speech_to_text(audio_file)

        # 2) RAG
        response = await rag_service.process_question(
            question=question_text,
            user_id=current_user["user_id"]
        )

        # include the transcription for client display
        try:
            response.question_text = question_text
        except Exception:
            pass

        # 3) Optional TTS for the answer
        try:
            audio_url = await voice_service.text_to_speech(response.answer)
            response.audio_url = audio_url
        except Exception:
            pass

        return response
    except Exception as e:
        logger.error(f"Error processing audio question: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/documents/{document_id}/download")
async def download_document(document_id: str, current_user: dict = Depends(get_current_user)):
    doc = documents_db.get(document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    uploads_dir = Path(__file__).resolve().parents[1] / "uploads"
    file_path = uploads_dir / doc.get("stored_filename")
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="File not found on server")

    return FileResponse(path=str(file_path), filename=doc.get("filename"), media_type=mimetypes.guess_type(str(file_path))[0] or 'application/octet-stream')


@app.get("/documents/{document_id}/view")
async def view_document(document_id: str, current_user: dict = Depends(get_current_user)):
    doc = documents_db.get(document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    uploads_dir = Path(__file__).resolve().parents[1] / "uploads"
    file_path = uploads_dir / doc.get("stored_filename")
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="File not found on server")

    # Inline viewing (Content-Disposition: inline)
    headers = {"Content-Disposition": f"inline; filename=\"{doc.get('filename')}\""}
    return FileResponse(path=str(file_path), media_type=mimetypes.guess_type(str(file_path))[0] or 'application/octet-stream', headers=headers)



if __name__ == "__main__":
    uvicorn.run(
        "main_simple:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )
