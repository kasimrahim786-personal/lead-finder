from fastapi import FastAPI, APIRouter, Depends, HTTPException, status, BackgroundTasks, Request, UploadFile, File
from fastapi.responses import StreamingResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel, EmailStr, BeforeValidator
from typing import Optional, List, Annotated, Any, Dict
from bson import ObjectId
from datetime import datetime, timezone, timedelta
import os
import jwt
import bcrypt
import httpx
import io
import csv
import uuid
import json
import asyncio
import re as re_module
import logging
from pathlib import Path
from dotenv import load_dotenv
import openpyxl
from io import BytesIO
from emergentintegrations.llm.chat import LlmChat, UserMessage
from apscheduler.schedulers.asyncio import AsyncIOScheduler
import sendgrid
from sendgrid.helpers.mail import Mail, CustomArg

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

JWT_SECRET = os.environ.get('JWT_SECRET', 'b2b-sales-leads-secret-key-2024')
JWT_ALGORITHM = 'HS256'
JWT_EXPIRY_HOURS = 24
EMERGENT_LLM_KEY = os.environ.get('EMERGENT_LLM_KEY', '')

app = FastAPI(title="B2B Sales Leads API")
api_router = APIRouter(prefix="/api")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

scheduler = AsyncIOScheduler()

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- PyObjectId helper ---
def validate_object_id(v: Any) -> str:
    if isinstance(v, ObjectId):
        return str(v)
    if isinstance(v, str) and ObjectId.is_valid(v):
        return str(ObjectId(v))
    raise ValueError(f"Invalid ObjectId: {v}")

PyObjectId = Annotated[str, BeforeValidator(validate_object_id)]

ADMIN_EMAIL = "kasimrahim@gmail.com"

# --- Auth helpers ---
security = HTTPBearer()

def create_token(user_id: str, email: str) -> str:
    payload = {
        "sub": user_id,
        "email": email,
        "exp": datetime.now(timezone.utc) + timedelta(hours=JWT_EXPIRY_HOURS)
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)

def verify_token(token: str) -> Dict:
    try:
        return jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid or expired token")

async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    payload = verify_token(credentials.credentials)
    user = await db.users.find_one({"_id": ObjectId(payload["sub"])})
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    return user

async def require_admin(current_user=Depends(get_current_user)):
    if current_user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return current_user

# --- Request Models ---
class RegisterRequest(BaseModel):
    email: EmailStr
    password: str
    full_name: str

class LoginRequest(BaseModel):
    email: EmailStr
    password: str

class UserSettingsRequest(BaseModel):
    apollo_api_key: Optional[str] = None
    hunter_api_key: Optional[str] = None
    sendgrid_api_key: Optional[str] = None
    sendgrid_sender_email: Optional[str] = None

class ApolloSearchRequest(BaseModel):
    country: Optional[str] = None
    employee_range: Optional[str] = None
    job_titles: Optional[List[str]] = []
    sector: Optional[str] = None
    page: int = 1
    per_page: int = 25

class HunterSearchRequest(BaseModel):
    domain: Optional[str] = None
    company: Optional[str] = None
    job_title: Optional[str] = None

class SaveLeadRequest(BaseModel):
    first_name: str
    last_name: str
    email: Optional[str] = None
    phone: Optional[str] = None
    linkedin_url: Optional[str] = None
    title: Optional[str] = None
    company: Optional[str] = None
    country: Optional[str] = None
    industry: Optional[str] = None
    source: str = "manual"

class SequenceStep(BaseModel):
    step_number: int
    subject: str
    body: str
    delay_days: int = 0

class SequenceRequest(BaseModel):
    name: str
    steps: List[SequenceStep]

class AIGenerateRequest(BaseModel):
    sector: str
    job_title: str
    num_steps: int = 3

class CampaignRequest(BaseModel):
    name: str
    sequence_id: str
    lead_ids: List[str]

# --- Title & Sector Mappings ---
JOB_TITLE_MAP = {
    "CEO": ["CEO", "Chief Executive Officer"],
    "CFO": ["CFO", "Chief Financial Officer"],
    "Founder": ["Founder"],
    "Co-founder": ["Co-Founder", "Cofounder"],
    "HR": ["HR Manager", "HR Director", "Head of HR", "Chief People Officer", "VP Human Resources", "CHRO"],
    "Procurement Head": ["Procurement Manager", "Head of Procurement", "Director of Procurement", "VP Procurement", "CPO"],
    "Travel Head": ["Travel Manager", "Corporate Travel Manager", "Head of Corporate Travel", "Global Travel Manager"],
}

SECTOR_MAP = {
    "IT / Technology": ["Information Technology and Services", "Computer Software", "Internet"],
    "Automobiles": ["Automotive", "Motor Vehicles"],
    "Pharma": ["Pharmaceuticals", "Biotechnology", "Medical Devices"],
    "Banking / Finance": ["Financial Services", "Banking", "Investment Banking"],
    "Healthcare": ["Hospital & Health Care", "Health, Wellness and Fitness"],
    "Manufacturing": ["Manufacturing", "Industrial Automation"],
    "Retail": ["Retail", "Consumer Goods"],
    "Real Estate": ["Real Estate", "Construction"],
    "Telecom": ["Telecommunications", "Wireless"],
    "Energy": ["Oil & Energy", "Renewables & Environment", "Utilities"],
    "Education": ["Education Management", "Higher Education", "E-Learning"],
    "Logistics": ["Logistics and Supply Chain", "Transportation/Trucking/Railroad"],
    "Media": ["Media Production", "Entertainment", "Broadcasting"],
    "Food & Beverage": ["Food & Beverages", "Restaurants"],
}

# ========== AUTH ==========
@api_router.post("/auth/register")
async def register(req: RegisterRequest):
    existing = await db.users.find_one({"email": req.email})
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")
    hashed = bcrypt.hashpw(req.password.encode(), bcrypt.gensalt())
    role = "admin" if req.email.lower() == ADMIN_EMAIL else "user"
    user = {
        "email": req.email,
        "full_name": req.full_name,
        "password_hash": hashed.decode(),
        "role": role,
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    result = await db.users.insert_one(user)
    user_id = str(result.inserted_id)
    token = create_token(user_id, req.email)
    return {"token": token, "user": {"id": user_id, "email": req.email, "full_name": req.full_name, "role": role}}

@api_router.post("/auth/login")
async def login(req: LoginRequest):
    user = await db.users.find_one({"email": req.email})
    if not user or not bcrypt.checkpw(req.password.encode(), user["password_hash"].encode()):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    user_id = str(user["_id"])
    role = user.get("role", "user")
    # Auto-promote admin email if role wasn't set
    if req.email.lower() == ADMIN_EMAIL and role != "admin":
        await db.users.update_one({"_id": user["_id"]}, {"$set": {"role": "admin"}})
        role = "admin"
    token = create_token(user_id, req.email)
    return {"token": token, "user": {"id": user_id, "email": req.email, "full_name": user.get("full_name", ""), "role": role}}

@api_router.get("/auth/me")
async def get_me(current_user=Depends(get_current_user)):
    return {"id": str(current_user["_id"]), "email": current_user["email"], "full_name": current_user.get("full_name", ""), "role": current_user.get("role", "user")}

# ========== SETTINGS ==========
@api_router.get("/settings")
async def get_settings(current_user=Depends(get_current_user)):
    user_id = str(current_user["_id"])
    s = await db.user_settings.find_one({"user_id": user_id}) or {}

    def mask(key):
        if not key: return ""
        return key[:4] + "***" + key[-4:] if len(key) > 8 else "***"

    return {
        "apollo_api_key_masked": mask(s.get("apollo_api_key", "")),
        "hunter_api_key_masked": mask(s.get("hunter_api_key", "")),
        "sendgrid_api_key_masked": mask(s.get("sendgrid_api_key", "")),
        "sendgrid_sender_email": s.get("sendgrid_sender_email", ""),
        "has_apollo": bool(s.get("apollo_api_key")),
        "has_hunter": bool(s.get("hunter_api_key")),
        "has_sendgrid": bool(s.get("sendgrid_api_key")),
    }

@api_router.put("/settings")
async def update_settings(req: UserSettingsRequest, current_user=Depends(get_current_user)):
    user_id = str(current_user["_id"])
    existing = await db.user_settings.find_one({"user_id": user_id}) or {}

    update_data = {"user_id": user_id}
    update_data["apollo_api_key"] = req.apollo_api_key if req.apollo_api_key else existing.get("apollo_api_key", "")
    update_data["hunter_api_key"] = req.hunter_api_key if req.hunter_api_key else existing.get("hunter_api_key", "")
    update_data["sendgrid_api_key"] = req.sendgrid_api_key if req.sendgrid_api_key else existing.get("sendgrid_api_key", "")
    update_data["sendgrid_sender_email"] = req.sendgrid_sender_email if req.sendgrid_sender_email else existing.get("sendgrid_sender_email", "")

    await db.user_settings.update_one({"user_id": user_id}, {"$set": update_data}, upsert=True)
    return {"message": "Settings updated successfully"}

# ========== LEAD SEARCH ==========
@api_router.post("/leads/search/apollo")
async def search_apollo(req: ApolloSearchRequest, current_user=Depends(get_current_user)):
    user_id = str(current_user["_id"])
    s = await db.user_settings.find_one({"user_id": user_id})
    if not s or not s.get("apollo_api_key"):
        raise HTTPException(status_code=400, detail="Apollo.io API key not configured. Go to Settings.")

    body: Dict = {"page": req.page, "per_page": min(req.per_page, 25)}

    if req.country:
        body["person_locations"] = [req.country]
    if req.employee_range:
        body["organization_num_employees_ranges"] = [req.employee_range]
    if req.job_titles:
        titles = []
        for t in req.job_titles:
            titles.extend(JOB_TITLE_MAP.get(t, [t]))
        body["person_titles"] = titles
    if req.sector:
        body["q_organization_keyword_tags"] = SECTOR_MAP.get(req.sector, [req.sector])

    try:
        async with httpx.AsyncClient(timeout=30.0) as hc:
            resp = await hc.post(
                "https://api.apollo.io/v1/mixed_people/search",
                json=body,
                headers={"X-Api-Key": s["apollo_api_key"], "Content-Type": "application/json", "Cache-Control": "no-cache"}
            )
            if resp.status_code == 401:
                raise HTTPException(status_code=400, detail="Invalid Apollo.io API key")
            if resp.status_code == 429:
                raise HTTPException(status_code=429, detail="Apollo.io rate limit exceeded. Please wait.")
            resp.raise_for_status()
            data = resp.json()

        leads = []
        for p in data.get("people", []):
            phones = p.get("phone_numbers", [])
            phone = phones[0].get("sanitized_number") or phones[0].get("raw_number") if phones else None
            org = p.get("organization") or {}
            leads.append({
                "id": p.get("id", str(uuid.uuid4())),
                "first_name": p.get("first_name", ""),
                "last_name": p.get("last_name", ""),
                "name": p.get("name", f"{p.get('first_name','')} {p.get('last_name','')}".strip()),
                "email": p.get("email"),
                "phone": phone,
                "linkedin_url": p.get("linkedin_url"),
                "title": p.get("title", ""),
                "company": org.get("name", ""),
                "country": p.get("country", ""),
                "industry": org.get("industry", ""),
                "source": "apollo",
            })

        pag = data.get("pagination", {})
        return {"leads": leads, "total": pag.get("total_entries", len(leads)), "page": pag.get("page", req.page)}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Apollo error: {e}")
        raise HTTPException(status_code=500, detail=f"Apollo search failed: {str(e)}")

@api_router.post("/leads/search/hunter")
async def search_hunter(req: HunterSearchRequest, current_user=Depends(get_current_user)):
    user_id = str(current_user["_id"])
    s = await db.user_settings.find_one({"user_id": user_id})
    if not s or not s.get("hunter_api_key"):
        raise HTTPException(status_code=400, detail="Hunter.io API key not configured. Go to Settings.")
    if not req.domain and not req.company:
        raise HTTPException(status_code=400, detail="Provide a company domain or company name")

    params: Dict = {"api_key": s["hunter_api_key"]}
    if req.domain:
        params["domain"] = req.domain
    elif req.company:
        params["company"] = req.company
    if req.job_title:
        params["position"] = req.job_title

    try:
        async with httpx.AsyncClient(timeout=30.0) as hc:
            resp = await hc.get("https://api.hunter.io/v2/domain-search", params=params)
            if resp.status_code == 401:
                raise HTTPException(status_code=400, detail="Invalid Hunter.io API key")
            if resp.status_code == 429:
                raise HTTPException(status_code=429, detail="Hunter.io rate limit exceeded")
            resp.raise_for_status()
            data = resp.json()

        emails = data.get("data", {}).get("emails", [])
        org = data.get("data", {}).get("organization", req.company or req.domain or "")

        leads = []
        for e in emails:
            leads.append({
                "id": str(uuid.uuid4()),
                "first_name": e.get("first_name", ""),
                "last_name": e.get("last_name", ""),
                "name": f"{e.get('first_name','')} {e.get('last_name','')}".strip(),
                "email": e.get("value"),
                "phone": e.get("phone_number"),
                "linkedin_url": e.get("linkedin"),
                "title": e.get("position", ""),
                "company": org,
                "country": "",
                "industry": "",
                "source": "hunter",
                "confidence": e.get("confidence"),
            })

        return {"leads": leads, "total": len(leads), "domain": data.get("data", {}).get("domain", "")}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Hunter error: {e}")
        raise HTTPException(status_code=500, detail=f"Hunter search failed: {str(e)}")

# ========== SAVED LEADS ==========
@api_router.get("/leads")
async def get_leads(current_user=Depends(get_current_user)):
    user_id = str(current_user["_id"])
    leads = await db.saved_leads.find({"user_id": user_id}).sort("created_at", -1).to_list(1000)
    return [{**l, "_id": str(l["_id"])} for l in leads]

@api_router.post("/leads")
async def save_lead(req: SaveLeadRequest, current_user=Depends(get_current_user)):
    user_id = str(current_user["_id"])
    doc = {**req.model_dump(), "user_id": user_id, "created_at": datetime.now(timezone.utc).isoformat()}
    result = await db.saved_leads.insert_one(doc)
    return {**doc, "_id": str(result.inserted_id)}

@api_router.post("/leads/bulk-save")
async def bulk_save_leads(leads: List[SaveLeadRequest], current_user=Depends(get_current_user)):
    user_id = str(current_user["_id"])
    docs = [{**l.model_dump(), "user_id": user_id, "created_at": datetime.now(timezone.utc).isoformat()} for l in leads]
    if docs:
        await db.saved_leads.insert_many(docs)
    return {"message": f"{len(docs)} leads saved", "count": len(docs)}

@api_router.delete("/leads/{lead_id}")
async def delete_lead(lead_id: str, current_user=Depends(get_current_user)):
    user_id = str(current_user["_id"])
    if not ObjectId.is_valid(lead_id):
        raise HTTPException(status_code=400, detail="Invalid lead ID")
    result = await db.saved_leads.delete_one({"_id": ObjectId(lead_id), "user_id": user_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Lead not found")
    return {"message": "Lead deleted"}

@api_router.get("/leads/export/csv")
async def export_leads_csv(current_user=Depends(get_current_user)):
    user_id = str(current_user["_id"])
    leads = await db.saved_leads.find({"user_id": user_id}).to_list(10000)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Name", "Title", "Company", "Email", "Phone", "LinkedIn URL", "Country", "Industry", "Source"])
    for l in leads:
        writer.writerow([
            f"{l.get('first_name','')} {l.get('last_name','')}".strip(),
            l.get("title", ""), l.get("company", ""), l.get("email", ""),
            l.get("phone", ""), l.get("linkedin_url", ""), l.get("country", ""),
            l.get("industry", ""), l.get("source", ""),
        ])
    output.seek(0)
    return StreamingResponse(
        io.BytesIO(output.getvalue().encode()),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=leads.csv"}
    )

# ========== SEQUENCES ==========
@api_router.get("/sequences")
async def get_sequences(current_user=Depends(get_current_user)):
    user_id = str(current_user["_id"])
    seqs = await db.sequences.find({"user_id": user_id}).sort("created_at", -1).to_list(100)
    return [{**s, "_id": str(s["_id"])} for s in seqs]

@api_router.post("/sequences")
async def create_sequence(req: SequenceRequest, current_user=Depends(get_current_user)):
    user_id = str(current_user["_id"])
    doc = {
        "user_id": user_id, "name": req.name,
        "steps": [s.model_dump() for s in req.steps],
        "created_at": datetime.now(timezone.utc).isoformat(),
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    result = await db.sequences.insert_one(doc)
    return {**doc, "_id": str(result.inserted_id)}

@api_router.put("/sequences/{seq_id}")
async def update_sequence(seq_id: str, req: SequenceRequest, current_user=Depends(get_current_user)):
    user_id = str(current_user["_id"])
    if not ObjectId.is_valid(seq_id):
        raise HTTPException(status_code=400, detail="Invalid sequence ID")
    result = await db.sequences.update_one(
        {"_id": ObjectId(seq_id), "user_id": user_id},
        {"$set": {"name": req.name, "steps": [s.model_dump() for s in req.steps], "updated_at": datetime.now(timezone.utc).isoformat()}}
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Sequence not found")
    updated = await db.sequences.find_one({"_id": ObjectId(seq_id)})
    return {**updated, "_id": str(updated["_id"])}

@api_router.delete("/sequences/{seq_id}")
async def delete_sequence(seq_id: str, current_user=Depends(get_current_user)):
    user_id = str(current_user["_id"])
    if not ObjectId.is_valid(seq_id):
        raise HTTPException(status_code=400, detail="Invalid sequence ID")
    result = await db.sequences.delete_one({"_id": ObjectId(seq_id), "user_id": user_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Sequence not found")
    return {"message": "Sequence deleted"}

@api_router.post("/sequences/ai-generate")
async def ai_generate_sequence(req: AIGenerateRequest, current_user=Depends(get_current_user)):
    if not EMERGENT_LLM_KEY:
        raise HTTPException(status_code=500, detail="AI service not configured")
    try:
        chat = LlmChat(
            api_key=EMERGENT_LLM_KEY,
            session_id=f"seqgen-{uuid.uuid4()}",
            system_message="You are an expert B2B sales copywriter. Generate cold email sequences. Return ONLY valid JSON, no markdown."
        ).with_model("gemini", "gemini-2.5-flash")

        prompt = f"""Generate a {req.num_steps}-step cold email sequence for a {req.job_title} in the {req.sector} industry.

Return ONLY this JSON format, nothing else:
{{
  "steps": [
    {{
      "step_number": 1,
      "subject": "subject line here",
      "body": "email body here",
      "delay_days": 0
    }}
  ]
}}

Rules: Step 1 delay=0, subsequent steps delay=3-5 days. Keep emails 100-200 words. Professional, concise. No HTML."""

        response = await chat.send_message(UserMessage(text=prompt))
        json_match = re_module.search(r'\{.*\}', response, re_module.DOTALL)
        if json_match:
            return json.loads(json_match.group())
        raise HTTPException(status_code=500, detail="Could not parse AI response")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"AI generate error: {e}")
        raise HTTPException(status_code=500, detail=f"AI generation failed: {str(e)}")

# ========== CAMPAIGNS ==========
@api_router.get("/campaigns")
async def get_campaigns(current_user=Depends(get_current_user)):
    user_id = str(current_user["_id"])
    campaigns = await db.campaigns.find({"user_id": user_id}).sort("created_at", -1).to_list(100)
    campaign_ids = [str(c["_id"]) for c in campaigns]
    stats_map: Dict = {}
    if campaign_ids:
        pipeline = [
            {"$match": {"campaign_id": {"$in": campaign_ids}}},
            {"$group": {
                "_id": "$campaign_id",
                "leads_count": {"$sum": 1},
                "positive_count": {"$sum": {"$cond": ["$is_positive_response", 1, 0]}},
                "sent_count": {"$sum": {"$cond": [{"$gt": ["$current_step", 0]}, 1, 0]}}
            }}
        ]
        stats = await db.campaign_leads.aggregate(pipeline).to_list(None)
        stats_map = {s["_id"]: s for s in stats}

    result = []
    for c in campaigns:
        c_id = str(c["_id"])
        s = stats_map.get(c_id, {})
        result.append({**c, "_id": c_id,
            "leads_count": s.get("leads_count", 0),
            "positive_count": s.get("positive_count", 0),
            "sent_count": s.get("sent_count", 0)})
    return result

@api_router.post("/campaigns")
async def create_campaign(req: CampaignRequest, current_user=Depends(get_current_user)):
    user_id = str(current_user["_id"])
    if not ObjectId.is_valid(req.sequence_id):
        raise HTTPException(status_code=400, detail="Invalid sequence ID")
    seq = await db.sequences.find_one({"_id": ObjectId(req.sequence_id), "user_id": user_id})
    if not seq:
        raise HTTPException(status_code=404, detail="Sequence not found")

    campaign = {
        "user_id": user_id, "name": req.name, "sequence_id": req.sequence_id,
        "sequence_name": seq["name"], "status": "draft",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    result = await db.campaigns.insert_one(campaign)
    campaign_id = str(result.inserted_id)

    # Batch fetch all leads at once (fixes N+1 query)
    valid_oids = [ObjectId(lid) for lid in req.lead_ids if ObjectId.is_valid(lid)]
    leads_cursor = db.saved_leads.find({"_id": {"$in": valid_oids}, "user_id": user_id})
    leads_by_id = {str(l["_id"]): l async for l in leads_cursor}

    lead_docs = []
    for lid in req.lead_ids:
        lead_data = leads_by_id.get(lid, {})
        lead_docs.append({
            "campaign_id": campaign_id,
            "lead_id": lid,
            "lead_email": lead_data.get("email", ""),
            "lead_name": f"{lead_data.get('first_name','')} {lead_data.get('last_name','')}".strip(),
            "lead_title": lead_data.get("title", ""),
            "lead_company": lead_data.get("company", ""),
            "current_step": 0, "sent_steps": [],
            "is_positive_response": False, "positive_marked_at": None,
            "email_events": [], "open_count": 0, "click_count": 0,
            "last_opened_at": None, "last_clicked_at": None,
            "delivered": False, "delivery_failed": False,
            "created_at": datetime.now(timezone.utc).isoformat(),
        })

    if lead_docs:
        await db.campaign_leads.insert_many(lead_docs)

    return {**campaign, "_id": campaign_id, "leads_count": len(lead_docs)}

@api_router.delete("/campaigns/{campaign_id}")
async def delete_campaign(campaign_id: str, current_user=Depends(get_current_user)):
    user_id = str(current_user["_id"])
    if not ObjectId.is_valid(campaign_id):
        raise HTTPException(status_code=400, detail="Invalid campaign ID")
    result = await db.campaigns.delete_one({"_id": ObjectId(campaign_id), "user_id": user_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Campaign not found")
    await db.campaign_leads.delete_many({"campaign_id": campaign_id})
    return {"message": "Campaign deleted"}

@api_router.get("/campaigns/{campaign_id}/leads")
async def get_campaign_leads(campaign_id: str, current_user=Depends(get_current_user)):
    user_id = str(current_user["_id"])
    if not ObjectId.is_valid(campaign_id):
        raise HTTPException(status_code=400, detail="Invalid campaign ID")
    campaign = await db.campaigns.find_one({"_id": ObjectId(campaign_id), "user_id": user_id})
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")
    leads = await db.campaign_leads.find({"campaign_id": campaign_id}).to_list(500)
    return [{**l, "_id": str(l["_id"])} for l in leads]

@api_router.post("/campaigns/{campaign_id}/send")
async def send_campaign(campaign_id: str, current_user=Depends(get_current_user)):
    user_id = str(current_user["_id"])
    s = await db.user_settings.find_one({"user_id": user_id})
    if not s or not s.get("sendgrid_api_key"):
        raise HTTPException(status_code=400, detail="SendGrid API key not configured. Go to Settings.")
    if not s.get("sendgrid_sender_email"):
        raise HTTPException(status_code=400, detail="SendGrid sender email not configured. Go to Settings.")
    if not ObjectId.is_valid(campaign_id):
        raise HTTPException(status_code=400, detail="Invalid campaign ID")

    campaign = await db.campaigns.find_one({"_id": ObjectId(campaign_id), "user_id": user_id})
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")
    seq = await db.sequences.find_one({"_id": ObjectId(campaign["sequence_id"])})
    if not seq:
        raise HTTPException(status_code=404, detail="Sequence not found")

    campaign_leads = await db.campaign_leads.find({"campaign_id": campaign_id}).to_list(500)
    steps = seq["steps"]
    sent_count = 0
    errors = []

    for lead in campaign_leads:
        current_step = lead.get("current_step", 0)
        if current_step >= len(steps):
            continue
        step = steps[current_step]
        lead_email = lead.get("lead_email", "")
        if not lead_email:
            continue

        try:
            sg = sendgrid.SendGridAPIClient(api_key=s["sendgrid_api_key"])
            message = Mail(
                from_email=(s["sendgrid_sender_email"], current_user.get("full_name", "")),
                to_emails=lead_email,
                subject=step["subject"],
                plain_text_content=step["body"]
            )
            message.custom_arg = [
                CustomArg(key='campaign_id', value=campaign_id),
                CustomArg(key='lead_tracking_id', value=str(lead["_id"]))
            ]
            resp = sg.send(message)
            if resp.status_code in [200, 202]:
                await db.campaign_leads.update_one(
                    {"_id": lead["_id"]},
                    {"$set": {"current_step": current_step + 1},
                     "$push": {"sent_steps": {"step_number": current_step + 1, "sent_at": datetime.now(timezone.utc).isoformat(), "status": "sent"}}}
                )
                sent_count += 1
        except Exception as e:
            errors.append(str(e))
            logger.error(f"Send error to {lead_email}: {e}")

    await db.campaigns.update_one(
        {"_id": ObjectId(campaign_id)},
        {"$set": {"status": "running", "last_sent_at": datetime.now(timezone.utc).isoformat()}}
    )
    return {"message": f"Sent {sent_count} emails", "sent_count": sent_count, "errors": errors[:5]}

@api_router.post("/campaigns/{campaign_id}/leads/{tracking_id}/mark-positive")
async def mark_positive(campaign_id: str, tracking_id: str, current_user=Depends(get_current_user)):
    user_id = str(current_user["_id"])
    if not ObjectId.is_valid(campaign_id) or not ObjectId.is_valid(tracking_id):
        raise HTTPException(status_code=400, detail="Invalid ID")
    campaign = await db.campaigns.find_one({"_id": ObjectId(campaign_id), "user_id": user_id})
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")
    await db.campaign_leads.update_one(
        {"_id": ObjectId(tracking_id), "campaign_id": campaign_id},
        {"$set": {"is_positive_response": True, "positive_marked_at": datetime.now(timezone.utc).isoformat()}}
    )
    return {"message": "Marked as positive response"}

@api_router.post("/campaigns/{campaign_id}/leads/{tracking_id}/unmark-positive")
async def unmark_positive(campaign_id: str, tracking_id: str, current_user=Depends(get_current_user)):
    user_id = str(current_user["_id"])
    if not ObjectId.is_valid(campaign_id) or not ObjectId.is_valid(tracking_id):
        raise HTTPException(status_code=400, detail="Invalid ID")
    campaign = await db.campaigns.find_one({"_id": ObjectId(campaign_id), "user_id": user_id})
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")
    await db.campaign_leads.update_one(
        {"_id": ObjectId(tracking_id), "campaign_id": campaign_id},
        {"$set": {"is_positive_response": False, "positive_marked_at": None}}
    )
    return {"message": "Unmarked positive response"}

# ========== DASHBOARD ==========
@api_router.get("/dashboard/stats")
async def dashboard_stats(current_user=Depends(get_current_user)):
    user_id = str(current_user["_id"])
    total_leads = await db.saved_leads.count_documents({"user_id": user_id})
    total_seqs = await db.sequences.count_documents({"user_id": user_id})
    total_campaigns = await db.campaigns.count_documents({"user_id": user_id})

    campaigns = await db.campaigns.find({"user_id": user_id}, {"_id": 1}).to_list(100)
    campaign_ids = [str(c["_id"]) for c in campaigns]

    emails_sent = 0
    positive_responses = 0
    if campaign_ids:
        pipeline = [
            {"$match": {"campaign_id": {"$in": campaign_ids}}},
            {"$group": {
                "_id": None,
                "total_sent": {"$sum": {"$size": {"$ifNull": ["$sent_steps", []]}}},
                "total_positive": {"$sum": {"$cond": ["$is_positive_response", 1, 0]}}
            }}
        ]
        agg = await db.campaign_leads.aggregate(pipeline).to_list(1)
        if agg:
            emails_sent = agg[0].get("total_sent", 0)
            positive_responses = agg[0].get("total_positive", 0)

    return {
        "total_leads": total_leads,
        "total_sequences": total_seqs,
        "total_campaigns": total_campaigns,
        "emails_sent": emails_sent,
        "positive_responses": positive_responses,
    }

# ========== SCHEDULED AUTO-SEND ==========
async def _do_send_email(sg_key: str, sender_email: str, sender_name: str,
                          to_email: str, subject: str, body: str,
                          campaign_id: str, lead_tracking_id: str) -> bool:
    """Helper: send a single email with tracking args."""
    sg = sendgrid.SendGridAPIClient(api_key=sg_key)
    message = Mail(
        from_email=(sender_email, sender_name),
        to_emails=to_email,
        subject=subject,
        plain_text_content=body
    )
    message.custom_arg = [
        CustomArg(key='campaign_id', value=campaign_id),
        CustomArg(key='lead_tracking_id', value=lead_tracking_id)
    ]
    resp = sg.send(message)
    return resp.status_code in [200, 202]

async def auto_send_scheduled_emails():
    """APScheduler job: send follow-up emails when delay windows have elapsed."""
    logger.info("Auto-send: checking campaigns...")
    running_campaigns = await db.campaigns.find({"status": "running"}).to_list(500)
    if not running_campaigns:
        return

    # Batch fetch all needed users, settings, and sequences (fixes N+1)
    user_ids = list({c["user_id"] for c in running_campaigns})
    seq_ids = list({ObjectId(c["sequence_id"]) for c in running_campaigns if ObjectId.is_valid(c.get("sequence_id", ""))})
    user_oids = [ObjectId(uid) for uid in user_ids if ObjectId.is_valid(uid)]

    all_settings = {s["user_id"]: s async for s in db.user_settings.find({"user_id": {"$in": user_ids}})}
    all_users = {str(u["_id"]): u async for u in db.users.find({"_id": {"$in": user_oids}})}
    all_seqs = {str(s["_id"]): s async for s in db.sequences.find({"_id": {"$in": seq_ids}})}

    for campaign in running_campaigns:
        try:
            user_id = campaign["user_id"]
            campaign_id = str(campaign["_id"])
            settings = all_settings.get(user_id)
            if not settings or not settings.get("sendgrid_api_key") or not settings.get("sendgrid_sender_email"):
                continue

            user = all_users.get(user_id)
            seq = all_seqs.get(campaign.get("sequence_id", ""))
            if not seq:
                continue

            steps = seq["steps"]
            # Only leads that have started (step>0) but not finished all steps
            pending_leads = await db.campaign_leads.find({
                "campaign_id": campaign_id,
                "current_step": {"$gt": 0, "$lt": len(steps)},
                "delivery_failed": {"$ne": True},
            }).to_list(500)

            sent_count = 0
            for lead in pending_leads:
                current_step = lead.get("current_step", 0)
                next_step = steps[current_step]
                delay_days = next_step.get("delay_days", 3)
                sent_steps = lead.get("sent_steps", [])
                if not sent_steps:
                    continue

                last_sent_iso = sent_steps[-1].get("sent_at", "")
                if not last_sent_iso:
                    continue
                last_sent_dt = datetime.fromisoformat(last_sent_iso.replace("Z", "+00:00"))
                if datetime.now(timezone.utc) < last_sent_dt + timedelta(days=delay_days):
                    continue  # Not time yet

                lead_email = lead.get("lead_email", "")
                if not lead_email:
                    continue

                try:
                    ok = await asyncio.get_event_loop().run_in_executor(
                        None, lambda: _do_send_email_sync(
                            settings["sendgrid_api_key"],
                            settings["sendgrid_sender_email"],
                            (user or {}).get("full_name", ""),
                            lead_email,
                            next_step["subject"],
                            next_step["body"],
                            campaign_id,
                            str(lead["_id"])
                        )
                    )
                    if ok:
                        await db.campaign_leads.update_one(
                            {"_id": lead["_id"]},
                            {
                                "$set": {"current_step": current_step + 1},
                                "$push": {"sent_steps": {
                                    "step_number": current_step + 1,
                                    "sent_at": datetime.now(timezone.utc).isoformat(),
                                    "status": "sent", "auto": True
                                }}
                            }
                        )
                        sent_count += 1
                except Exception as e:
                    logger.error(f"Auto-send error to {lead_email}: {e}")

            if sent_count > 0:
                logger.info(f"Auto-sent {sent_count} emails for campaign {campaign_id}")
                await db.campaigns.update_one(
                    {"_id": campaign["_id"]},
                    {"$set": {"last_sent_at": datetime.now(timezone.utc).isoformat()}}
                )
        except Exception as e:
            logger.error(f"Auto-send error for campaign {campaign.get('_id')}: {e}")

def _do_send_email_sync(sg_key, sender_email, sender_name, to_email, subject, body, campaign_id, lead_tracking_id):
    sg = sendgrid.SendGridAPIClient(api_key=sg_key)
    message = Mail(
        from_email=(sender_email, sender_name),
        to_emails=to_email,
        subject=subject,
        plain_text_content=body
    )
    message.custom_arg = [
        CustomArg(key='campaign_id', value=campaign_id),
        CustomArg(key='lead_tracking_id', value=lead_tracking_id)
    ]
    resp = sg.send(message)
    return resp.status_code in [200, 202]

# ========== CSV IMPORT ==========
@api_router.post("/leads/import/csv")
async def import_leads_csv(file: UploadFile = File(...), current_user=Depends(get_current_user)):
    user_id = str(current_user["_id"])
    if not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="File must be a CSV")

    FIELD_MAP = {
        "first name": "first_name", "firstname": "first_name", "first_name": "first_name",
        "last name": "last_name", "lastname": "last_name", "last_name": "last_name",
        "name": "name", "full name": "name", "fullname": "name",
        "email": "email", "email address": "email", "e-mail": "email",
        "phone": "phone", "mobile": "phone", "phone number": "phone", "mobile number": "phone",
        "linkedin": "linkedin_url", "linkedin url": "linkedin_url", "linkedin_url": "linkedin_url",
        "title": "title", "job title": "title", "position": "title", "role": "title", "job_title": "title",
        "company": "company", "organization": "company", "company name": "company",
        "country": "country", "location": "country",
        "industry": "industry", "sector": "industry",
    }

    try:
        content = await file.read()
        text = content.decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(text))

        docs = []
        for row in reader:
            lead: Dict = {}
            for col, val in row.items():
                field = FIELD_MAP.get(col.lower().strip())
                if field and val:
                    lead[field] = val.strip()

            # Handle full name splitting
            if "name" in lead and "first_name" not in lead:
                parts = lead.pop("name", "").split(" ", 1)
                lead["first_name"] = parts[0]
                lead["last_name"] = parts[1] if len(parts) > 1 else ""

            lead.setdefault("first_name", "")
            lead.setdefault("last_name", "")
            lead["user_id"] = user_id
            lead["source"] = "csv_import"
            lead["created_at"] = datetime.now(timezone.utc).isoformat()

            if lead.get("first_name") or lead.get("email") or lead.get("company"):
                docs.append(lead)

        if docs:
            await db.saved_leads.insert_many(docs)

        return {"message": f"{len(docs)} leads imported successfully", "count": len(docs)}
    except Exception as e:
        logger.error(f"CSV import error: {e}")
        raise HTTPException(status_code=400, detail=f"Import failed: {str(e)}")

@api_router.get("/leads/csv-template")
async def download_csv_template(current_user=Depends(get_current_user)):
    """Download a CSV template with the correct column headers."""
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["First Name", "Last Name", "Email", "Phone", "LinkedIn URL", "Title", "Company", "Country", "Industry"])
    writer.writerow(["John", "Doe", "john@example.com", "+1234567890", "https://linkedin.com/in/johndoe", "CEO", "Acme Corp", "United States", "IT / Technology"])
    output.seek(0)
    return StreamingResponse(
        io.BytesIO(output.getvalue().encode()),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=leads_template.csv"}
    )

# ========== XLSX IMPORT ==========
@api_router.post("/leads/import/xlsx")
async def import_leads_xlsx(
    file: UploadFile = File(...), 
    sequence_id: Optional[str] = None,
    campaign_name: Optional[str] = None,
    current_user=Depends(get_current_user)
):
    """Import leads from an XLSX file and optionally create a campaign immediately.
    Expected columns: Name (or First Name/Last Name), Email, Phone (optional), Country Code (optional).
    If sequence_id is provided, a campaign will be created with the imported leads."""
    user_id = str(current_user["_id"])
    if not file.filename.lower().endswith((".xlsx", ".xls")):
        raise HTTPException(status_code=400, detail="File must be an Excel file (.xlsx or .xls)")

    FIELD_MAP = {
        "first name": "first_name", "firstname": "first_name", "first_name": "first_name",
        "last name": "last_name", "lastname": "last_name", "last_name": "last_name",
        "name": "name", "full name": "name", "fullname": "name",
        "email": "email", "email address": "email", "e-mail": "email",
        "phone": "phone", "mobile": "phone", "phone number": "phone", "mobile number": "phone",
        "country code": "country_code", "countrycode": "country_code", "country_code": "country_code",
        "linkedin": "linkedin_url", "linkedin url": "linkedin_url", "linkedin_url": "linkedin_url",
        "title": "title", "job title": "title", "position": "title", "role": "title", "job_title": "title",
        "company": "company", "organization": "company", "company name": "company",
        "country": "country", "location": "country",
        "industry": "industry", "sector": "industry",
    }

    try:
        content = await file.read()
        wb = openpyxl.load_workbook(BytesIO(content), data_only=True)
        ws = wb.active

        # Get headers from first row
        headers = []
        for cell in ws[1]:
            headers.append(str(cell.value).lower().strip() if cell.value else "")

        docs = []
        for row in ws.iter_rows(min_row=2, values_only=True):
            lead: Dict = {}
            for idx, val in enumerate(row):
                if idx >= len(headers):
                    continue
                col_name = headers[idx]
                field = FIELD_MAP.get(col_name)
                if field and val:
                    lead[field] = str(val).strip()

            # Handle full name splitting
            if "name" in lead and "first_name" not in lead:
                parts = lead.pop("name", "").split(" ", 1)
                lead["first_name"] = parts[0]
                lead["last_name"] = parts[1] if len(parts) > 1 else ""

            # Combine country code with phone if both present
            if lead.get("country_code") and lead.get("phone"):
                phone = lead["phone"]
                country_code = lead.pop("country_code")
                if not phone.startswith("+") and not phone.startswith(country_code):
                    lead["phone"] = f"{country_code}{phone}"
            elif "country_code" in lead:
                lead.pop("country_code", None)

            lead.setdefault("first_name", "")
            lead.setdefault("last_name", "")
            lead["user_id"] = user_id
            lead["source"] = "xlsx_import"
            lead["created_at"] = datetime.now(timezone.utc).isoformat()

            # Only add if we have at least name, email, or company
            if lead.get("first_name") or lead.get("email") or lead.get("company"):
                docs.append(lead)

        if docs:
            result = await db.saved_leads.insert_many(docs)
            inserted_ids = [str(id) for id in result.inserted_ids]
        else:
            inserted_ids = []

        response = {"message": f"{len(docs)} leads imported successfully from Excel", "count": len(docs), "lead_ids": inserted_ids}

        # If sequence_id provided, create a quick campaign
        if sequence_id and inserted_ids:
            if not ObjectId.is_valid(sequence_id):
                response["campaign_error"] = "Invalid sequence ID"
            else:
                seq = await db.sequences.find_one({"_id": ObjectId(sequence_id), "user_id": user_id})
                if not seq:
                    response["campaign_error"] = "Sequence not found"
                else:
                    # Filter leads with email only
                    leads_with_email = [doc for doc in docs if doc.get("email")]
                    if not leads_with_email:
                        response["campaign_error"] = "No leads with email addresses found"
                    else:
                        # Create campaign
                        auto_name = campaign_name or f"Quick Campaign - {seq['name']} - {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M')}"
                        campaign = {
                            "user_id": user_id,
                            "name": auto_name,
                            "sequence_id": sequence_id,
                            "sequence_name": seq["name"],
                            "status": "draft",
                            "created_at": datetime.now(timezone.utc).isoformat(),
                        }
                        camp_result = await db.campaigns.insert_one(campaign)
                        campaign_id = str(camp_result.inserted_id)

                        # Get the inserted leads that have emails
                        lead_docs = []
                        for i, doc in enumerate(docs):
                            if doc.get("email") and i < len(inserted_ids):
                                lead_docs.append({
                                    "campaign_id": campaign_id,
                                    "lead_id": inserted_ids[i],
                                    "lead_email": doc.get("email", ""),
                                    "lead_name": f"{doc.get('first_name', '')} {doc.get('last_name', '')}".strip(),
                                    "lead_title": doc.get("title", ""),
                                    "lead_company": doc.get("company", ""),
                                    "current_step": 0,
                                    "sent_steps": [],
                                    "is_positive_response": False,
                                    "positive_marked_at": None,
                                    "email_events": [],
                                    "open_count": 0,
                                    "click_count": 0,
                                    "last_opened_at": None,
                                    "last_clicked_at": None,
                                    "delivered": False,
                                    "delivery_failed": False,
                                    "created_at": datetime.now(timezone.utc).isoformat(),
                                })

                        if lead_docs:
                            await db.campaign_leads.insert_many(lead_docs)

                        response["campaign"] = {
                            "id": campaign_id,
                            "name": auto_name,
                            "leads_count": len(lead_docs),
                            "sequence_name": seq["name"],
                            "status": "draft"
                        }
                        response["message"] = f"{len(docs)} leads imported and campaign '{auto_name}' created with {len(lead_docs)} leads"

        return response
    except Exception as e:
        logger.error(f"XLSX import error: {e}")
        raise HTTPException(status_code=400, detail=f"Import failed: {str(e)}")

@api_router.get("/leads/xlsx-template")
async def download_xlsx_template(current_user=Depends(get_current_user)):
    """Download an XLSX template with the correct column headers."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Leads Template"
    
    # Headers
    headers = ["Name", "Email", "Phone", "Country Code", "Title", "Company", "Country", "Industry"]
    for col, header in enumerate(headers, 1):
        ws.cell(row=1, column=col, value=header)
        ws.column_dimensions[openpyxl.utils.get_column_letter(col)].width = 18
    
    # Sample row
    sample = ["John Doe", "john@example.com", "1234567890", "+1", "CEO", "Acme Corp", "United States", "IT / Technology"]
    for col, val in enumerate(sample, 1):
        ws.cell(row=2, column=col, value=val)
    
    output = BytesIO()
    wb.save(output)
    output.seek(0)
    
    return StreamingResponse(
        output,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=leads_template.xlsx"}
    )

# ========== SENDGRID WEBHOOK ==========
@api_router.post("/webhooks/sendgrid")
async def sendgrid_webhook(request: Request):
    """Receive SendGrid event webhooks for email tracking."""
    try:
        body = await request.body()
        events = json.loads(body)
        if not isinstance(events, list):
            events = [events]

        processed = 0
        for event in events:
            event_type = event.get("event", "")
            campaign_id = event.get("campaign_id", "")
            lead_tracking_id = event.get("lead_tracking_id", "")
            timestamp = event.get("timestamp", 0)

            if not campaign_id or not lead_tracking_id:
                continue
            if not ObjectId.is_valid(lead_tracking_id):
                continue

            event_doc = {
                "type": event_type,
                "timestamp": datetime.fromtimestamp(timestamp, tz=timezone.utc).isoformat() if timestamp else datetime.now(timezone.utc).isoformat(),
                "url": event.get("url", ""),
                "user_agent": event.get("useragent", ""),
            }

            update: Dict = {"$push": {"email_events": event_doc}}

            if event_type == "open":
                update["$inc"] = {"open_count": 1}
                update.setdefault("$set", {})["last_opened_at"] = event_doc["timestamp"]
            elif event_type == "click":
                update.setdefault("$inc", {})["click_count"] = 1
                update.setdefault("$set", {})["last_clicked_at"] = event_doc["timestamp"]
            elif event_type == "delivered":
                update.setdefault("$set", {})["delivered"] = True
            elif event_type in ["bounce", "blocked", "spamreport", "unsubscribe"]:
                update.setdefault("$set", {})["delivery_failed"] = True
                update["$set"]["failure_reason"] = event_type

            await db.campaign_leads.update_one(
                {"_id": ObjectId(lead_tracking_id), "campaign_id": campaign_id},
                update
            )
            processed += 1

        return {"received": len(events), "processed": processed}
    except Exception as e:
        logger.error(f"Webhook error: {e}")
        return {"error": str(e)}

@api_router.get("/scheduler/status")
async def scheduler_status(current_user=Depends(get_current_user)):
    jobs = []
    for job in scheduler.get_jobs():
        next_run = job.next_run_time.isoformat() if job.next_run_time else None
        jobs.append({"id": job.id, "name": job.name, "next_run": next_run})
    return {"running": scheduler.running, "jobs": jobs}

# ========== ADMIN ==========
@api_router.get("/admin/users")
async def admin_get_users(admin=Depends(require_admin)):
    users = await db.users.find({}, {"password_hash": 0}).to_list(500)
    user_ids = [str(u["_id"]) for u in users]

    # Batch: count leads, sequences, campaigns per user
    lead_pipeline = [{"$match": {"user_id": {"$in": user_ids}}}, {"$group": {"_id": "$user_id", "count": {"$sum": 1}}}]
    seq_pipeline = [{"$match": {"user_id": {"$in": user_ids}}}, {"$group": {"_id": "$user_id", "count": {"$sum": 1}}}]
    camp_pipeline = [{"$match": {"user_id": {"$in": user_ids}}}, {"$group": {"_id": "$user_id", "count": {"$sum": 1}}}]

    lead_counts = {r["_id"]: r["count"] async for r in db.saved_leads.aggregate(lead_pipeline)}
    seq_counts = {r["_id"]: r["count"] async for r in db.sequences.aggregate(seq_pipeline)}
    camp_counts = {r["_id"]: r["count"] async for r in db.campaigns.aggregate(camp_pipeline)}

    # Check which users have API keys configured
    settings_list = await db.user_settings.find({"user_id": {"$in": user_ids}}).to_list(500)
    settings_map = {s["user_id"]: s for s in settings_list}

    result = []
    for u in users:
        uid = str(u["_id"])
        s = settings_map.get(uid, {})
        result.append({
            "id": uid,
            "email": u.get("email", ""),
            "full_name": u.get("full_name", ""),
            "role": u.get("role", "user"),
            "created_at": u.get("created_at", ""),
            "leads_count": lead_counts.get(uid, 0),
            "sequences_count": seq_counts.get(uid, 0),
            "campaigns_count": camp_counts.get(uid, 0),
            "has_apollo": bool(s.get("apollo_api_key")),
            "has_hunter": bool(s.get("hunter_api_key")),
            "has_sendgrid": bool(s.get("sendgrid_api_key")),
        })
    return result

@api_router.get("/admin/users/{user_id}/activity")
async def admin_user_activity(user_id: str, admin=Depends(require_admin)):
    if not ObjectId.is_valid(user_id):
        raise HTTPException(status_code=400, detail="Invalid user ID")
    user = await db.users.find_one({"_id": ObjectId(user_id)}, {"password_hash": 0})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    leads = await db.saved_leads.find({"user_id": user_id}).sort("created_at", -1).to_list(50)
    sequences = await db.sequences.find({"user_id": user_id}).sort("created_at", -1).to_list(50)
    campaigns = await db.campaigns.find({"user_id": user_id}).sort("created_at", -1).to_list(50)

    # Get campaign stats in batch
    campaign_ids = [str(c["_id"]) for c in campaigns]
    stats_map = {}
    if campaign_ids:
        pipeline = [
            {"$match": {"campaign_id": {"$in": campaign_ids}}},
            {"$group": {
                "_id": "$campaign_id",
                "leads_count": {"$sum": 1},
                "sent_count": {"$sum": {"$cond": [{"$gt": ["$current_step", 0]}, 1, 0]}},
                "positive_count": {"$sum": {"$cond": ["$is_positive_response", 1, 0]}},
                "total_emails": {"$sum": {"$size": {"$ifNull": ["$sent_steps", []]}}}
            }}
        ]
        stats = await db.campaign_leads.aggregate(pipeline).to_list(None)
        stats_map = {s["_id"]: s for s in stats}

    return {
        "user": {"id": str(user["_id"]), "email": user["email"], "full_name": user.get("full_name", ""), "role": user.get("role", "user"), "created_at": user.get("created_at", "")},
        "recent_leads": [{"id": str(l["_id"]), "name": f"{l.get('first_name','')} {l.get('last_name','')}".strip(), "email": l.get("email", ""), "company": l.get("company", ""), "source": l.get("source", ""), "created_at": l.get("created_at", "")} for l in leads[:20]],
        "sequences": [{"id": str(s["_id"]), "name": s["name"], "steps_count": len(s.get("steps", [])), "created_at": s.get("created_at", "")} for s in sequences],
        "campaigns": [{
            "id": str(c["_id"]), "name": c["name"], "status": c.get("status", "draft"),
            "sequence_name": c.get("sequence_name", ""), "created_at": c.get("created_at", ""),
            "leads_count": stats_map.get(str(c["_id"]), {}).get("leads_count", 0),
            "sent_count": stats_map.get(str(c["_id"]), {}).get("sent_count", 0),
            "positive_count": stats_map.get(str(c["_id"]), {}).get("positive_count", 0),
            "total_emails": stats_map.get(str(c["_id"]), {}).get("total_emails", 0),
        } for c in campaigns],
    }

@api_router.get("/admin/stats")
async def admin_stats(admin=Depends(require_admin)):
    total_users = await db.users.count_documents({})
    total_leads = await db.saved_leads.count_documents({})
    total_campaigns = await db.campaigns.count_documents({})
    total_sequences = await db.sequences.count_documents({})

    # Aggregate email sends
    email_pipeline = [{"$group": {"_id": None, "total": {"$sum": {"$size": {"$ifNull": ["$sent_steps", []]}}}}}]
    email_agg = await db.campaign_leads.aggregate(email_pipeline).to_list(1)
    total_emails_sent = email_agg[0]["total"] if email_agg else 0

    return {
        "total_users": total_users,
        "total_leads": total_leads,
        "total_campaigns": total_campaigns,
        "total_sequences": total_sequences,
        "total_emails_sent": total_emails_sent,
    }

app.include_router(api_router)

@app.on_event("startup")
async def startup():
    scheduler.add_job(auto_send_scheduled_emails, 'interval', minutes=30, id='auto_send', replace_existing=True)
    scheduler.start()
    logger.info("Auto-send scheduler started (runs every 30 minutes)")

@app.on_event("shutdown")
async def shutdown_db_client():
    scheduler.shutdown(wait=False)
    client.close()
