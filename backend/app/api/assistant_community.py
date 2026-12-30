import math
import re
from collections import Counter
from typing import Any, Dict, List, Optional

import httpx
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import get_current_user, require_roles
from app.database.session import get_db
from app.models.models import (
    AgriculturalConsultation,
    AgriInputProduct,
    ChatMessage,
    ChatSession,
    CommunityPost,
    ExpertProfile,
    FarmingExpense,
    FarmingMemory,
    Field,
    GovernmentScheme,
    HarvestRecord,
    SoilReport,
    User,
)
from app.services.notification_service import create_notification

router = APIRouter(prefix="/api", tags=["AI Assistant, RAG Memory, Community, Experts & Schemes"])

# Trusted Agricultural RAG Corpus (ICAR / Govt Schemes / Agronomy Reference)
AGRI_RAG_DOCS: List[Dict[str, str]] = [
    {"id": "doc_soil_npk", "title": "ICAR Soil Health & NPK Balance", "text": "Balanced soil fertilization begins with laboratory testing for Nitrogen, Phosphorus, Potassium, pH, and Organic Carbon. Maintain soil pH between 6.0 and 7.5 for optimal nutrient uptake. Apply Farmyard Manure (FYM) or vermicompost to raise organic carbon above 0.5%."},
    {"id": "doc_groundnut", "title": "Groundnut Cultivation & Water Budget", "text": "Groundnut thrives in well-drained sandy loam or red loam soils (pH 6.0-7.0), requiring 400-500 mm water over 105-115 days. Suitable for farmers with limited water and ₹18,000-₹22,000/acre cultivation budget. Gypsum at pegging stage boosts pod filling."},
    {"id": "doc_blight", "title": "Tomato & Potato Blight Management", "text": "Early blight causes concentric rings on older leaves while late blight causes rapid water-soaked lesions in cool humid weather. Avoid evening overhead irrigation, remove infected lower foliage, and consult a KVK expert for protective fungicide timing."},
    {"id": "doc_irrigation", "title": "Drip Irrigation & Moisture Conservation", "text": "Drip irrigation achieves up to 90% application efficiency compared to 55% in flood irrigation, cutting water usage by 35-45%. Pair drip scheduling with mulching and pause irrigation when 72-hour rainfall forecast exceeds 10 mm."},
    {"id": "doc_mandi", "title": "AGMARKNET Mandi Pricing & Group Selling", "text": "Farmers can compare modal prices and arrival quantities across nearby APMC mandis before transport. Combining smaller harvests via Group Selling pools attracts bulk supermarket and food-processor buyers at better margins."},
    {"id": "doc_schemes", "title": "PM-KISAN, PMFBY, Soil Health Card & eNAM", "text": "PM-KISAN provides ₹6,000 annual income support in three installments. PMFBY offers crop insurance at 2% Kharif and 1.5% Rabi farmer premium caps. eNAM enables transparent online mandi bidding, and Soil Health Card subsidizes periodic soil testing."},
]

LANG_GREETINGS = {
    "en": "AgroMind Assistant (English)",
    "hi": "एग्रोमाइंड सहायक (हिन्दी)",
    "kn": "ಆಗ್ರೋಮೈಂಡ್ ಸಹಾಯಕ (ಕನ್ನಡ)",
    "mr": "अॅग्रोमाइंड सहाय्यक (मराठी)",
}

LANG_STATIC_PREFIX = {
    "en": "",
    "hi": "कृषि सलाह (हिन्दी सारांश): ",
    "kn": "ಕೃಷಿ ಸಲಹೆ (ಕನ್ನಡ ಸಾರಾಂಶ): ",
    "mr": "कृषी सल्ला (मराठी सारांश): ",
}

LANG_TERMS = {
    "hi": {
        "soil": "मिट्टी जांच (Soil Report) के अनुसार संतुलित NPK और जैविक खाद का उपयोग करें।",
        "water": "सिंचाई के लिए ड्रिप तकनीक अपनाएं और वर्षा पूर्वानुमान देखकर पानी दें।",
        "crop": "कम पानी व ₹40,000 बजट में 2 एकड़ के लिए मूंगफली (Groundnut) या मक्का उपयुक्त विकल्प हैं।",
        "market": "मंडी भाव (AGMARKNET) की तुलना करके खरीदारों से सीधी बोली या ग्रुप सेलिंग करें।",
        "disease": "पत्ती पर धब्बे दिखने पर रोग मॉडल से जांच करें और हवा का संचार बढ़ाएं।",
    },
    "kn": {
        "soil": "ಮಣ್ಣು ಪರೀಕ್ಷಾ ವರದಿಯ (NPK & pH) ಆಧಾರದ ಮೇಲೆ ಸಮತೋಲಿತ ಗೊಬ್ಬರ ಮತ್ತು ಸಾವಯವ ಗೊಬ್ಬರ ಬಳಸಿ.",
        "water": "ಹನಿ ನೀರಾವರಿ (Drip) ಬಳಸಿ ನೀರು ಉಳಿಸಿ ಮತ್ತು ಮಳೆ ಮುನ್ಸೂಚನೆ ನೋಡಿ ನೀರು ಕೊಡಿ.",
        "crop": "ಕಡಿಮೆ ನೀರು ಮತ್ತು ₹40,000 ಬಜೆಟ್‌ನಲ್ಲಿ 2 ಎಕರೆಗೆ ಶೇಂಗಾ (Groundnut) ಅಥವಾ ಮೆಕ್ಕೆಜೋಳ ಉತ್ತಮ ಆಯ್ಕೆ.",
        "market": "ಮಂಡಿ ಬೆಲೆಗಳನ್ನು ಹೋಲಿಸಿ ನೇರ ಖರೀದಿದಾರರಿಗೆ ಅಥವಾ ಗುಂಪು ಮಾರಾಟದ ಮೂಲಕ ಮಾರಾಟ ಮಾಡಿ.",
        "disease": "ಎಲೆಗಳ ಮೇಲೆ ಚುಕ್ಕೆ ಕಂಡರೆ ಎಐ ರೋಗ ಪತ್ತೆ ಪರೀಕ್ಷೆ ಮಾಡಿ ತಜ್ಞರ ಸಲಹೆ ಪಡೆಯಿರಿ.",
    },
    "mr": {
        "soil": "माती परीक्षण अहवालानुसार (NPK व pH) संतुलित खते आणि सेंद्रिय कंपोस्ट वापरा.",
        "water": "ठिबक सिंचनाचा वापर करून पाण्याची बचत करा आणि पावसाचा अंदाज तपासून पाणी द्या.",
        "crop": "कमी पाणी आणि ₹40,000 बजेटमध्ये 2 एकरांसाठी भुईमूग (Groundnut) किंवा मका फायदेशीर पर्याय आहेत.",
        "market": "बाजारभावाची तुलना करून थेट खरेदीदारांशी वाटाघाटी किंवा गट विक्री करा.",
        "disease": "पानांवर डाग दिसल्यास AI रोग तपासणी करा आणि तज्ञांचा सल्ला घ्या.",
    },
}


class ChatPrompt(BaseModel):
    session_id: Optional[int] = None
    message: str
    language: str = "en"  # en, hi, kn, mr
    use_personal_memory: bool = True


class MemoryCreate(BaseModel):
    memory_key: str
    memory_value: str


class ConsultationRequest(BaseModel):
    expert_id: int
    topic: str
    description: str
    scheduled_slot: str


class CommunityPostCreate(BaseModel):
    title: str
    body: str
    category: str = "Question"
    crop_tag: Optional[str] = None
    district: Optional[str] = None


def _cosine_rag_search(query: str, top_k: int = 2) -> List[Dict[str, str]]:
    tokens_q = Counter(re.findall(r"[a-z0-9]+", query.lower()))
    scored = []
    for doc in AGRI_RAG_DOCS:
        tokens_d = Counter(re.findall(r"[a-z0-9]+", (doc["title"] + " " + doc["text"]).lower()))
        common = set(tokens_q.keys()) & set(tokens_d.keys())
        num = sum(tokens_q[w] * tokens_d[w] for w in common)
        den = math.sqrt(sum(v * v for v in tokens_q.values()) or 1) * math.sqrt(sum(v * v for v in tokens_d.values()) or 1)
        score = num / den if den > 0 else 0.0
        scored.append((score, doc))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [d for _, d in scored[:top_k]]


def _gather_personal_memory(db: Session, user: User) -> List[str]:
    if not user.memory_consent:
        return []
    snippets = []
    fields = db.query(Field).filter(Field.farmer_id == user.id).all()
    if fields:
        snippets.append("Registered Fields: " + "; ".join(f"{f.name} ({f.area_acres} ac, {f.district}, crop={f.current_crop or 'unassigned'}, soil_src={f.soil_data_source})" for f in fields))
    rep = db.query(SoilReport).filter(SoilReport.farmer_id == user.id).order_by(SoilReport.id.desc()).first()
    if rep:
        snippets.append(f"Latest Lab Soil Report: N={rep.nitrogen}, P={rep.phosphorus}, K={rep.potassium}, pH={rep.ph}, Score={rep.health_score}/100")
    exps = db.query(FarmingExpense).filter(FarmingExpense.farmer_id == user.id).all()
    if exps:
        snippets.append(f"Recorded Total Farming Expenses: ₹{round(sum(e.amount_inr for e in exps), 2)} across {len(exps)} entries")
    harvests = db.query(HarvestRecord).filter(HarvestRecord.farmer_id == user.id).all()
    if harvests:
        snippets.append(f"Recorded Harvests: {len(harvests)} batches totaling {sum(h.quantity_kg for h in harvests)} kg")
    custom = db.query(FarmingMemory).filter(FarmingMemory.farmer_id == user.id).all()
    for c in custom:
        snippets.append(f"{c.memory_key}: {c.memory_value}")
    return snippets


@router.post("/assistant/chat")
def assistant_chat(
    payload: ChatPrompt,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    lang = payload.language if payload.language in {"en", "hi", "kn", "mr"} else "en"
    if payload.session_id:
        sess = db.query(ChatSession).filter(ChatSession.id == payload.session_id, ChatSession.user_id == current_user.id).first()
    else:
        sess = None
    if not sess:
        sess = ChatSession(user_id=current_user.id, title=payload.message[:60], language=lang)
        db.add(sess)
        db.flush()

    db.add(ChatMessage(session_id=sess.id, sender="user", content=payload.message, language=lang))
    docs = _cosine_rag_search(payload.message, top_k=2)
    memory_items = _gather_personal_memory(db, current_user) if payload.use_personal_memory else []

    # Optional external LLM synthesis when OPENAI_API_KEY or GEMINI_API_KEY is explicitly configured
    llm_answer = None
    context_blob = "\n".join([f"- [{d['title']}]: {d['text']}" for d in docs] + [f"- [Personal Memory]: {m}" for m in memory_items])
    if settings.GEMINI_API_KEY:
        try:
            g_url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={settings.GEMINI_API_KEY}"
            prompt_text = f"You are AgroMind AI, an Indian agricultural expert. Respond in language code '{lang}'. Use ONLY verified facts from context:\n{context_blob}\n\nFarmer question: {payload.message}"
            r = httpx.post(g_url, json={"contents": [{"parts": [{"text": prompt_text}]}]}, timeout=12.0)
            if r.ok:
                llm_answer = r.json()["candidates"][0]["content"]["parts"][0]["text"]
        except Exception:
            llm_answer = None

    if not llm_answer:
        q_low = payload.message.lower()
        base_parts = [d["text"] for d in docs]
        if lang in LANG_TERMS:
            matched_local = [v for k, v in LANG_TERMS[lang].items() if k in q_low]
            if not matched_local:
                matched_local = list(LANG_TERMS[lang].values())[:2]
            mem_note = f"\n\n[Personal Context]: {memory_items[0]}" if memory_items else ""
            llm_answer = f"{LANG_STATIC_PREFIX[lang]}" + " ".join(matched_local) + f"\n\nReference: {base_parts[0]}{mem_note}"
        else:
            mem_section = ("\n\nYour Farm Context:\n• " + "\n• ".join(memory_items)) if memory_items else ""
            llm_answer = (
                f"Based on AgroMind AI agricultural guidance ({docs[0]['title']}):\n\n"
                + "\n\n".join(base_parts)
                + mem_section
            )

    citations = [{"doc_id": d["id"], "title": d["title"]} for d in docs]
    db.add(ChatMessage(session_id=sess.id, sender="assistant", content=llm_answer, language=lang, citations=citations))
    db.commit()

    return {
        "session_id": sess.id,
        "language": lang,
        "assistant_label": LANG_GREETINGS[lang],
        "reply": llm_answer,
        "citations": citations,
        "memory_used": bool(memory_items),
        "memory_items": memory_items,
    }


@router.get("/assistant/sessions")
def list_chat_sessions(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    sessions = db.query(ChatSession).filter(ChatSession.user_id == current_user.id).order_by(ChatSession.id.desc()).limit(15).all()
    out = []
    for s in sessions:
        msgs = db.query(ChatMessage).filter(ChatMessage.session_id == s.id).order_by(ChatMessage.id.asc()).all()
        out.append({
            "id": s.id,
            "title": s.title,
            "language": s.language,
            "messages": [{"id": m.id, "sender": m.sender, "content": m.content, "citations": m.citations} for m in msgs],
        })
    return out


@router.get("/assistant/memory")
def get_personal_memory(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    custom = db.query(FarmingMemory).filter(FarmingMemory.farmer_id == current_user.id).all()
    return {
        "memory_consent": current_user.memory_consent,
        "derived_context": _gather_personal_memory(db, current_user),
        "saved_memories": [{"id": m.id, "key": m.memory_key, "value": m.memory_value} for m in custom],
    }


@router.post("/assistant/memory")
def add_personal_memory(payload: MemoryCreate, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not current_user.memory_consent:
        raise HTTPException(status_code=403, detail="Enable personal farming memory consent first")
    mem = FarmingMemory(farmer_id=current_user.id, memory_key=payload.memory_key, memory_value=payload.memory_value, source_module="user")
    db.add(mem)
    db.commit()
    db.refresh(mem)
    return {"id": mem.id, "key": mem.memory_key, "value": mem.memory_value}


@router.delete("/assistant/memory/{memory_id}")
def delete_personal_memory(memory_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    mem = db.query(FarmingMemory).filter(FarmingMemory.id == memory_id, FarmingMemory.farmer_id == current_user.id).first()
    if not mem:
        raise HTTPException(status_code=404, detail="Memory item not found")
    db.delete(mem)
    db.commit()
    return {"deleted": memory_id}


@router.get("/schemes")
def list_government_schemes(category: Optional[str] = None, db: Session = Depends(get_db)):
    q = db.query(GovernmentScheme)
    if category:
        q = q.filter(GovernmentScheme.category.ilike(f"%{category}%"))
    rows = q.order_by(GovernmentScheme.id).all()
    return [
        {
            "id": s.id,
            "code": s.code,
            "name": s.name,
            "ministry": s.ministry,
            "category": s.category,
            "eligibility": s.eligibility,
            "benefits": s.benefits,
            "required_documents": s.required_documents,
            "application_process": s.application_process,
            "official_url": s.official_url,
            "states_applicable": s.states_applicable,
        }
        for s in rows
    ]


@router.get("/experts")
def list_experts(db: Session = Depends(get_db)):
    rows = db.query(ExpertProfile).all()
    out = []
    for e in rows:
        u = db.query(User).filter(User.id == e.user_id).first()
        out.append({
            "expert_id": e.id,
            "user_id": e.user_id,
            "full_name": u.full_name if u else "Expert",
            "district": u.district if u else "",
            "specialization": e.specialization,
            "qualification": e.qualification,
            "experience_years": e.experience_years,
            "languages": e.languages,
            "consultation_fee_inr": e.consultation_fee_inr,
            "availability_slots": e.availability_slots,
            "rating": e.rating,
        })
    return out


@router.post("/experts/consultations", status_code=status.HTTP_201_CREATED)
def book_consultation(
    payload: ConsultationRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    exp = db.query(ExpertProfile).filter(ExpertProfile.id == payload.expert_id).first()
    if not exp:
        raise HTTPException(status_code=404, detail="Expert not found")
    con = AgriculturalConsultation(
        farmer_id=current_user.id,
        expert_id=exp.id,
        topic=payload.topic,
        description=payload.description,
        scheduled_slot=payload.scheduled_slot,
        status="Requested",
    )
    db.add(con)
    db.commit()
    db.refresh(con)
    create_notification(
        db,
        user_id=exp.user_id,
        title=f"New Expert Consultation Request: {payload.topic}",
        message=f"Farmer {current_user.full_name} requested slot {payload.scheduled_slot}.",
        category="advisory",
    )
    return {"id": con.id, "status": con.status}


@router.get("/experts/consultations")
def list_consultations(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    q = db.query(AgriculturalConsultation)
    if current_user.role == "farmer":
        q = q.filter(AgriculturalConsultation.farmer_id == current_user.id)
    elif current_user.role == "expert":
        ep = db.query(ExpertProfile).filter(ExpertProfile.user_id == current_user.id).first()
        if ep:
            q = q.filter(AgriculturalConsultation.expert_id == ep.id)
    rows = q.order_by(AgriculturalConsultation.id.desc()).all()
    return [
        {
            "id": c.id,
            "topic": c.topic,
            "description": c.description,
            "scheduled_slot": c.scheduled_slot,
            "status": c.status,
            "expert_response": c.expert_response,
            "created_at": c.created_at.isoformat(),
        }
        for c in rows
    ]


@router.post("/experts/consultations/{consultation_id}/respond")
def respond_consultation(
    consultation_id: int,
    response_text: str,
    current_user: User = Depends(require_roles("expert", "admin")),
    db: Session = Depends(get_db),
):
    con = db.query(AgriculturalConsultation).filter(AgriculturalConsultation.id == consultation_id).first()
    if not con:
        raise HTTPException(status_code=404, detail="Consultation not found")
    con.expert_response = response_text
    con.status = "Completed"
    db.commit()
    create_notification(
        db,
        user_id=con.farmer_id,
        title=f"Expert Advisory Ready: {con.topic}",
        message=response_text[:180],
        category="advisory",
    )
    return {"id": con.id, "status": con.status}


@router.get("/community/posts")
def list_community_posts(db: Session = Depends(get_db)):
    rows = db.query(CommunityPost).filter(CommunityPost.moderation_status != "Removed").order_by(CommunityPost.id.desc()).limit(50).all()
    out = []
    for p in rows:
        author = db.query(User).filter(User.id == p.author_id).first()
        out.append({
            "id": p.id,
            "author_name": author.full_name if author else "Farmer",
            "author_role": author.role if author else "farmer",
            "title": p.title,
            "body": p.body,
            "category": p.category,
            "crop_tag": p.crop_tag,
            "district": p.district,
            "is_reported": p.is_reported,
            "replies": p.replies or [],
            "created_at": p.created_at.isoformat(),
        })
    return out


@router.post("/community/posts", status_code=status.HTTP_201_CREATED)
def create_community_post(payload: CommunityPostCreate, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    p = CommunityPost(author_id=current_user.id, **payload.model_dump())
    db.add(p)
    db.commit()
    db.refresh(p)
    return {"id": p.id, "title": p.title}


@router.post("/community/posts/{post_id}/reply")
def reply_community_post(post_id: int, reply_text: str, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    p = db.query(CommunityPost).filter(CommunityPost.id == post_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Post not found")
    reps = list(p.replies or [])
    reps.append({"author": current_user.full_name, "role": current_user.role, "text": reply_text})
    p.replies = reps
    db.commit()
    return {"id": p.id, "replies": p.replies}


@router.post("/community/posts/{post_id}/report")
def report_community_post(post_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    p = db.query(CommunityPost).filter(CommunityPost.id == post_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Post not found")
    p.is_reported = True
    db.commit()
    return {"id": p.id, "is_reported": True}


@router.get("/inputs")
def list_agri_inputs(category: Optional[str] = None, db: Session = Depends(get_db)):
    q = db.query(AgriInputProduct)
    if category:
        q = q.filter(AgriInputProduct.category.ilike(f"%{category}%"))
    rows = q.order_by(AgriInputProduct.price_inr.asc()).all()
    return [
        {
            "id": r.id,
            "supplier_name": r.supplier_name,
            "category": r.category,
            "product_name": r.product_name,
            "unit": r.unit,
            "price_inr": r.price_inr,
            "district": r.district,
            "in_stock": r.in_stock,
            "description": r.description,
        }
        for r in rows
    ]
