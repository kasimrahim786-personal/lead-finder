from fastapi import FastAPI, APIRouter, Depends, HTTPException, status, BackgroundTasks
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
import re
import logging
from pathlib import Path
from dotenv import load_dotenv
from emergentintegrations.llm.chat import LlmChat, UserMessage
import sendgrid
from sendgrid.helpers.mail import Mail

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
    user = {
        "email": req.email,
        "full_name": req.full_name,
        "password_hash": hashed.decode(),
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    result = await db.users.insert_one(user)
    user_id = str(result.inserted_id)
    token = create_token(user_id, req.email)
    return {"token": token, "user": {"id": user_id, "email": req.email, "full_name": req.full_name}}

@api_router.post("/auth/login")
async def login(req: LoginRequest):
    user = await db.users.find_one({"email": req.email})
    if not user or not bcrypt.checkpw(req.password.encode(), user["password_hash"].encode()):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    user_id = str(user["_id"])
    token = create_token(user_id, req.email)
    return {"token": token, "user": {"id": user_id, "email": req.email, "full_name": user.get("full_name", "")}}

@api_router.get("/auth/me")
async def get_me(current_user=Depends(get_current_user)):
    return {"id": str(current_user["_id"]), "email": current_user["email"], "full_name": current_user.get("full_name", "")}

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
        json_match = re.search(r'\{.*\}', response, re.DOTALL)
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
    result = []
    for c in campaigns:
        c_id = str(c["_id"])
        leads_count = await db.campaign_leads.count_documents({"campaign_id": c_id})
        positive_count = await db.campaign_leads.count_documents({"campaign_id": c_id, "is_positive_response": True})
        sent_count = await db.campaign_leads.count_documents({"campaign_id": c_id, "current_step": {"$gt": 0}})
        result.append({**c, "_id": c_id, "leads_count": leads_count, "positive_count": positive_count, "sent_count": sent_count})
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

    lead_docs = []
    for lid in req.lead_ids:
        lead_data = None
        if ObjectId.is_valid(lid):
            lead_data = await db.saved_leads.find_one({"_id": ObjectId(lid), "user_id": user_id})
        lead_docs.append({
            "campaign_id": campaign_id,
            "lead_id": lid,
            "lead_email": (lead_data or {}).get("email", ""),
            "lead_name": f"{(lead_data or {}).get('first_name','')} {(lead_data or {}).get('last_name','')}".strip(),
            "lead_title": (lead_data or {}).get("title", ""),
            "lead_company": (lead_data or {}).get("company", ""),
            "current_step": 0, "sent_steps": [],
            "is_positive_response": False, "positive_marked_at": None,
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

app.include_router(api_router)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
