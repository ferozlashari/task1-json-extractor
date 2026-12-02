"""
Core logic: Pydantic schemas -> parameterized few-shot prompt -> LLM call -> strict validation + retry.
Can also run on its own:  python extractor.py invoice gemini
"""
import json
import os
import sys
from typing import List, Optional

from dotenv import load_dotenv
from pydantic import BaseModel, Field, ValidationError

load_dotenv()


class MissingKeyError(Exception):
    pass


class ExtractionError(Exception):
    pass


# ---------------- 1. Schemas: the strict rules the JSON must follow ----------------
class LineItem(BaseModel):
    description: str
    quantity: float = Field(ge=0)
    unit_price: float = Field(ge=0)
    total: float = Field(ge=0)


class Invoice(BaseModel):
    invoice_number: str
    invoice_date: str = Field(description="YYYY-MM-DD")
    vendor_name: str
    customer_name: Optional[str] = None
    currency: str = Field(min_length=3, max_length=3, description="ISO code, e.g. USD")
    line_items: List[LineItem]
    subtotal: float = Field(ge=0)
    tax: float = Field(ge=0)
    total_amount: float = Field(ge=0)


class Education(BaseModel):
    institution: str
    degree: str
    year: Optional[str] = None


class Experience(BaseModel):
    company: str
    role: str
    duration: Optional[str] = None
    highlights: List[str] = []


class Resume(BaseModel):
    full_name: str
    email: Optional[str] = None
    phone: Optional[str] = None
    skills: List[str]
    education: List[Education]
    experience: List[Experience]
    summary: Optional[str] = None


SCHEMAS = {"invoice": Invoice, "resume": Resume}

# ---------------- 2. Few-shot examples + parameterized template ----------------
FEW_SHOT = {
    "invoice": {
        "input": "INVOICE #A-17 dated 3 March 2026. From Blue Sky Ltd to Ali Traders. "
                 "2 x Keyboard @ 15.00 = 30.00. Tax 3.00. Total due 33.00 USD.",
        "output": {
            "invoice_number": "A-17", "invoice_date": "2026-03-03", "vendor_name": "Blue Sky Ltd",
            "customer_name": "Ali Traders", "currency": "USD",
            "line_items": [{"description": "Keyboard", "quantity": 2, "unit_price": 15.0, "total": 30.0}],
            "subtotal": 30.0, "tax": 3.0, "total_amount": 33.0,
        },
    },
    "resume": {
        "input": "Sara Khan | sara@mail.com | 0300-1234567. BS Computer Science, University of Sindh, 2024. "
                 "Intern at TechCo (Jun-Aug 2023): built a REST API. Skills: Python, SQL, Django.",
        "output": {
            "full_name": "Sara Khan", "email": "sara@mail.com", "phone": "0300-1234567",
            "skills": ["Python", "SQL", "Django"],
            "education": [{"institution": "University of Sindh", "degree": "BS Computer Science", "year": "2024"}],
            "experience": [{"company": "TechCo", "role": "Intern", "duration": "Jun-Aug 2023",
                            "highlights": ["Built a REST API"]}],
            "summary": None,
        },
    },
}

SAMPLES = {
    "invoice": "Invoice No: INV-2026-044\nDate: 12/10/2026\nFrom: Indus Supplies Pvt Ltd\nBill To: Karachi Cafe\n"
               "3 x Coffee Beans 1kg @ 25.00 = 75.00\n1 x Grinder @ 120.00 = 120.00\n"
               "Subtotal 195.00\nTax (10%) 19.50\nTOTAL: 214.50 USD",
    "resume": "Feroz Lashari\nferoz@example.com | 0300-0000000\nBS Computer Science, University of Sindh (2023-2027)\n"
              "Final Year Project: University Management System built with Django.\n"
              "Intern, Ezitech - built a FastAPI backend with PostgreSQL.\n"
              "Skills: Python, Django, FastAPI, SQL, Git, Docker",
}

PROMPT_TEMPLATE = """You are a precise data-extraction engine.
Task: extract the information from the {doc_type} text below.

Rules:
- Return ONLY one JSON object. No markdown, no commentary.
- Follow this JSON schema exactly:
{schema}
- If a field is missing in the text, use null (or [] for lists). Never invent data.
- Dates must be YYYY-MM-DD where possible.

Example input:
{ex_in}

Example output:
{ex_out}

Now extract from this {doc_type}:
\"\"\"
{text}
\"\"\"
"""


def build_prompt(doc_type: str, text: str, error_hint: str = "") -> str:
    prompt = PROMPT_TEMPLATE.format(
        doc_type=doc_type,
        schema=json.dumps(SCHEMAS[doc_type].model_json_schema(), indent=2),
        ex_in=FEW_SHOT[doc_type]["input"],
        ex_out=json.dumps(FEW_SHOT[doc_type]["output"], indent=2),
        text=text.strip(),
    )
    if error_hint:
        prompt += f"\nYour previous answer was rejected: {error_hint}\nFix it and return valid JSON only.\n"
    return prompt


# ---------------- 3. LLM providers ----------------
def call_gemini(prompt: str) -> str:
    import google.generativeai as genai
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        raise MissingKeyError("GEMINI_API_KEY is missing in backend/.env")
    genai.configure(api_key=key)
    model = genai.GenerativeModel(
        os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
        generation_config={"response_mime_type": "application/json", "temperature": 0},
    )
    return model.generate_content(prompt).text


def call_openai(prompt: str) -> str:
    from openai import OpenAI
    if not os.getenv("OPENAI_API_KEY"):
        raise MissingKeyError("OPENAI_API_KEY is missing in backend/.env")
    resp = OpenAI().chat.completions.create(
        model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"},
        temperature=0,
    )
    return resp.choices[0].message.content


PROVIDERS = {"gemini": call_gemini, "openai": call_openai}


# ---------------- 4. Extract + validate, retry with the error message ----------------
def clean_json(raw: str) -> str:
    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.strip("`")
        if raw.lower().startswith("json"):
            raw = raw[4:]
    return raw.strip()


def extract(doc_type: str, text: str, provider: str, max_retries: int = 3):
    """Returns (validated pydantic model, number of attempts used)."""
    error_hint = ""
    for attempt in range(1, max_retries + 1):
        raw = PROVIDERS[provider](build_prompt(doc_type, text, error_hint))
        try:
            return SCHEMAS[doc_type].model_validate(json.loads(clean_json(raw))), attempt
        except (json.JSONDecodeError, ValidationError) as e:
            error_hint = str(e)[:500]
    raise ExtractionError(f"No valid JSON after {max_retries} attempts. Last error: {error_hint}")


if __name__ == "__main__":
    doc = sys.argv[1] if len(sys.argv) > 1 else "invoice"
    prov = sys.argv[2] if len(sys.argv) > 2 else "gemini"
    result, tries = extract(doc, SAMPLES[doc], prov)
    print(result.model_dump_json(indent=2), f"\n(valid after {tries} attempt(s))")
