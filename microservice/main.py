from fastapi import FastAPI
from pydantic import BaseModel
import uuid, datetime

app = FastAPI(title="Document Analyst Metadata API")

class GeminiResult(BaseModel):
    classification: str
    sentiment: str
    confidence_score: float = 0.0
    entities: dict
    summary: str = ""
    action_items: list = []

class SensitivityRequest(BaseModel):
    text: str
    entities: dict = {}

def calculate_sensitivity(classification: str, entities: dict) -> str:
    # check values only (not keys) to avoid false positives from key name "amounts"
    values_str = str([v for v in entities.values() if isinstance(v, list)]).lower()
    currency_symbols = ["$", "€", "£", "₪", "usd", "eur", "gbp"]
    has_amounts = any(
        any(s in str(a).lower() for s in currency_symbols)
        for a in entities.get("amounts", [])
    )
    if has_amounts or any(k in values_str for k in ["salary", "confidential", "payment", "budget"]):
        return "confidential"
    if classification in ["invoice", "contract"]:
        return "internal"
    return "public"

def calculate_confidence(entities: dict) -> float:
    # 0.25 per filled category: people, organizations, dates, amounts
    filled = sum(1 for k in ["people", "organizations", "dates", "amounts"] if entities.get(k))
    return round(filled / 4, 2)

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/categories")
def get_categories():
    return {
        "categories": ["invoice", "contract", "report", "other"],
        "departments": {"invoice": "Finance", "contract": "Legal", "report": "Management", "other": "General"}
    }

@app.post("/enrich")
def enrich(data: GeminiResult):
    dept_map = {"invoice": "Finance", "contract": "Legal", "report": "Management", "other": "General"}
    adjusted_confidence = calculate_confidence(data.entities)
    routing_tag = "needs-review" if adjusted_confidence < 0.7 else "auto-approved"

    all_entities = [item for v in data.entities.values() if isinstance(v, list) for item in v]
    keyword_tags = list(dict.fromkeys([data.classification, dept_map.get(data.classification, "General")] + all_entities))

    return {
        "document_id": str(uuid.uuid4()),
        "processed_at": datetime.datetime.utcnow().isoformat(),
        "department": dept_map.get(data.classification, "General"),
        "sensitivity": calculate_sensitivity(data.classification, data.entities),
        "routing_tag": routing_tag,
        "classification": data.classification,
        "sentiment": data.sentiment,
        "confidence_score": adjusted_confidence,
        "summary": data.summary[:500],
        "action_items": ", ".join(data.action_items) if data.action_items else "",
        "keywords": keyword_tags,
        "entities": data.entities
    }

@app.post("/sensitivity")
def sensitivity(req: SensitivityRequest):
    text_lower = req.text.lower()
    if any(k in text_lower for k in ["confidential", "salary", "budget", "payment", "classified"]):
        level = "confidential"
    elif any(k in str(req.entities).lower() for k in ["amount", "price"]):
        level = "internal"
    else:
        level = "public"
    return {"sensitivity": level}
