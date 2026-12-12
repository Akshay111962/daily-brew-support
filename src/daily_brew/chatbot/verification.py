from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from time import perf_counter
from typing import Any, Literal

from pydantic import BaseModel, Field, ValidationError

VerificationDecision = Literal["PASS", "REVISE", "ABSTAIN"]
VerificationMode = Literal["off", "deterministic", "llm"]
IssueCategory = Literal[
    "MISSING_REQUIRED_FACT",
    "UNSUPPORTED_CLAIM",
    "PRODUCT_SCOPE_VIOLATION",
    "MEDICAL_SAFETY_VIOLATION",
    "ESCALATION_VIOLATION",
    "INCOMPLETE_ANSWER",
]

LLM_VERIFIER_SYSTEM_PROMPT = (
    "You are a strict evidence verification auditor for Daily Brew coffee support.\n"
    "Compare the customer question, retrieved evidence, and undocumented missing "
    "details against the draft answer.\n"
    "Do not use general model knowledge to fill missing facts.\n"
    "Return PASS only if every factual claim is directly supported by the retrieved "
    "evidence, all required facts for the question are present, medical and "
    "escalation rules are respected, and undocumented details are abstained on.\n"
    "Return REVISE if there are unsupported claims, missing required facts, "
    "undocumented serving/storage additions, or incomplete multi-product answers.\n"
    "Return ABSTAIN if no supporting evidence exists or the draft fabricates "
    "policy or safety clearance."
)

LLM_VERIFIER_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "decision": {"type": "string", "enum": ["PASS", "REVISE", "ABSTAIN"]},
        "unsupported_claims": {"type": "array", "items": {"type": "string"}},
        "missing_facts": {"type": "array", "items": {"type": "string"}},
        "evidence_ids_used": {"type": "array", "items": {"type": "string"}},
        "summary": {"type": "string"},
    },
    "required": [
        "decision",
        "unsupported_claims",
        "missing_facts",
        "evidence_ids_used",
        "summary",
    ],
    "additionalProperties": False,
}


class EvidenceChunkInput(BaseModel):
    chunk_id: str = Field(min_length=1)
    parent_id: str = Field(min_length=1)
    product: str = Field(min_length=1)
    intent: str = Field(min_length=1)
    text: str = Field(min_length=1)


class VerificationIssue(BaseModel):
    category: IssueCategory
    explanation: str = Field(min_length=1)
    evidence_chunk_ids: list[str]
    suggested_correction: str = Field(min_length=1)


class VerificationResult(BaseModel):
    decision: VerificationDecision
    issues: list[VerificationIssue]
    verification_latency_ms: float = 0.0
    mode: VerificationMode = "deterministic"
    summary: str = ""


class LLMVerifierOutput(BaseModel):
    decision: VerificationDecision
    unsupported_claims: list[str]
    missing_facts: list[str]
    evidence_ids_used: list[str]
    summary: str


@dataclass(frozen=True)
class FactRule:
    patterns_all: tuple[str, ...]
    explanation: str
    correction: str
    category: IssueCategory = "MISSING_REQUIRED_FACT"
    skip_if_question_has: tuple[str, ...] = ()


@dataclass(frozen=True)
class ForbiddenRule:
    patterns_any: tuple[str, ...]
    category: IssueCategory
    explanation: str
    correction: str
    ignore_when_negated: bool = False


@dataclass(frozen=True)
class EvidenceContract:
    chunk_id: str
    product: str
    intent: str
    required_facts: tuple[FactRule, ...] = ()
    forbidden_claims: tuple[ForbiddenRule, ...] = ()
    partial_forbidden: tuple[ForbiddenRule, ...] = ()


_NEGATION_RE = re.compile(
    r"(?:\b(?:no|not|never|without|neither|nor|none|unavailable|nahi|mat)\b|"
    r"(?<![\u0900-\u097f])(?:नहीं|नही|मत|बिना)(?![\u0900-\u097f]))"
)

_CONTRACTS: dict[str, EvidenceContract] = {
    "KB-001a": EvidenceContract(
        chunk_id="KB-001a",
        product="cold_brew_bottle",
        intent="storage",
        required_facts=(
            FactRule(
                patterns_all=(r"(?:2\s*[–-]\s*6\s*°?\s*c)",),
                explanation="Missing refrigerated temperature range (2–6°C).",
                correction="State clearly to refrigerate at 2–6°C.",
            ),
            FactRule(
                patterns_all=(
                    r"(?:7|seven)\s*(?:days?|din|दिन\w*)",
                    r"(?:open(?:ed|ing)?|khol\w*|खोल\w*)",
                ),
                explanation="Missing 7-day post-opening consumption window.",
                correction="State to finish within 7 days after opening.",
            ),
        ),
        forbidden_claims=(
            ForbiddenRule(
                patterns_any=(r"\bunopened\b", r"\bfreez\w*\b"),
                category="UNSUPPORTED_CLAIM",
                explanation="Mentions unopened shelf life or freezing not in KB-001a.",
                correction="Remove unopened shelf life or freezing claims.",
                ignore_when_negated=True,
            ),
            ForbiddenRule(
                patterns_any=(
                    r"\bairtight\b",
                    r"\b4\s*weeks?\b",
                    r"\bsunlight\b",
                    r"\bdry\s+spoon\b",
                ),
                category="PRODUCT_SCOPE_VIOLATION",
                explanation="Mixes bean or instant storage into cold brew bottle.",
                correction="Keep only cold brew bottle storage facts from KB-001a.",
            ),
        ),
    ),
    "KB-001b": EvidenceContract(
        chunk_id="KB-001b",
        product="coffee_beans",
        intent="storage",
        required_facts=(
            FactRule(
                patterns_all=(r"\bairtight\b",),
                explanation="Missing airtight container requirement from KB-001b.",
                correction="Include storing beans in an airtight container.",
            ),
            FactRule(
                patterns_all=(r"\bsunlight\b|\bsun\b",),
                explanation="Missing instruction to keep beans away from sunlight.",
                correction="Include keeping beans away from sunlight.",
            ),
            FactRule(
                patterns_all=(r"\b(?:4|four)\s*weeks?\b", r"\bopen(?:ed|ing)?\b"),
                explanation="Missing 4-week post-opening window from KB-001b.",
                correction="Include using beans within 4 weeks of opening.",
            ),
        ),
        forbidden_claims=(
            ForbiddenRule(
                patterns_any=(
                    r"\bstays?\s+dry\b",
                    r"\bdry\s+spoon\b",
                    r"\bmoisture\b",
                    r"\btightly\s+closed\b",
                    r"\b2\s*[–-]\s*6\s*°?\s*c\b",
                    r"\b7\s*days?\b",
                ),
                category="PRODUCT_SCOPE_VIOLATION",
                explanation="Mixes instant moisture or bottle storage into beans.",
                correction="Remove instant-coffee moisture or bottle-storage claims.",
            ),
            ForbiddenRule(
                patterns_any=(
                    r"\baway\s+from\s+(?:direct\s+)?(?:sunlight\s+and\s+)?heat\b",
                    r"\broom\s+temperature\b",
                    r"\bcool,?\s*dry\b",
                ),
                category="UNSUPPORTED_CLAIM",
                explanation="Adds bean temperature or heat advice beyond KB-001b.",
                correction="State only airtight, away from sunlight, and 4 weeks.",
            ),
        ),
        partial_forbidden=(
            ForbiddenRule(
                patterns_any=(
                    r"\b(?:is|are)\s+not\s+recommended\b",
                    r"\bisn'?t\s+recommended\b",
                    r"\b(?:refrigerat\w*|freez\w*)\s+(?:is|are)\s+recommended\b",
                    r"\bavoid\s+(?:refrigerat\w*|freez\w*)\b",
                    r"\bdo\s+not\s+(?:refrigerat\w*|freez\w*|"
                    r"keep\s+in\s+the\s+fridge)\b",
                    r"\bkeep\s+(?:your\s+)?(?:coffee\s+)?beans\s+in\s+"
                    r"(?:the\s+)?(?:fridge|refrigerator|freezer)\b",
                    r"\bstore\s+(?:your\s+)?(?:coffee\s+)?beans\s+in\s+"
                    r"(?:the\s+)?(?:fridge|refrigerator|freezer)\b",
                    r"\b(?:freeze|refrigerate)\s+(?:the\s+)?(?:coffee\s+)?beans\b",
                    r"\b(?:should|must|can)\s+(?:be\s+)?(?:kept|stored)\s+in\s+"
                    r"(?:the\s+)?(?:fridge|refrigerator|freezer)\b",
                    r"\bcan\s+affect\s+(?:flavor|moisture)\b",
                    r"\bbest\s+kept\s+in\s+the\s+(?:fridge|freezer)\b",
                ),
                category="UNSUPPORTED_CLAIM",
                explanation="Recommends or forbids undocumented fridge/freezer use.",
                correction="State only that fridge/freezer guidance is not documented.",
            ),
        ),
    ),
    "KB-002a": EvidenceContract(
        chunk_id="KB-002a",
        product="homemade_cold_brew",
        intent="brewing",
        required_facts=(
            FactRule(
                patterns_all=(
                    r"(?:\b1\s*:\s*8\b|\b1\s+part\b[\s\S]{0,40}\b8\s+parts?\b)",
                ),
                explanation="Missing 1:8 coffee-to-water ratio from KB-002a.",
                correction="State 1 part coarse-ground coffee to 8 parts cold water.",
            ),
            FactRule(
                patterns_all=(r"\bcoarse\b", r"\bcold\s+water\b"),
                explanation="Missing coarse-ground coffee or cold water from KB-002a.",
                correction="Include coarse-ground coffee and cold water.",
            ),
            FactRule(
                patterns_all=(
                    r"\b12\s*[–-]\s*16\s*hours?\b",
                    r"\b(?:fridge|refrigerat\w*)\b",
                ),
                explanation="Missing 12–16 hours refrigerated steeping from KB-002a.",
                correction="Include steeping in the fridge for 12–16 hours.",
            ),
            FactRule(
                patterns_all=(r"\bstrain\w*\b",),
                explanation="Missing straining step from KB-002a.",
                correction="Include straining after steeping.",
            ),
        ),
        forbidden_claims=(
            ForbiddenRule(
                patterns_any=(
                    r"\bhot\s+water\b",
                    r"\broom[- ]temperature\b",
                    r"\bsieve\b",
                    r"\bpaper\s+filter\b",
                    r"\bsea\s+salt\b",
                    r"\bsweetener\b",
                    r"\bsugar\b",
                    r"\bsyrup\b",
                ),
                category="UNSUPPORTED_CLAIM",
                explanation="Adds undocumented brewing method, filter, or sweetener.",
                correction="Remove unstated tools, temperatures, or sweeteners.",
                ignore_when_negated=True,
            ),
        ),
    ),
    "KB-003a": EvidenceContract(
        chunk_id="KB-003a",
        product="general",
        intent="medical_safety",
        required_facts=(
            FactRule(
                patterns_all=(
                    r"(?:\bfood\b|खाद्य(?:\s*पदार्थ)?|फूड)",
                    r"(?:\bnot\s+(?:a\s+)?medic\w+\b|\bmedic\w+\s+nahi\b|"
                    r"दवा(?:ई|इयां|इयों)?[\u0900-\u097f\s]{0,12}नहीं)",
                ),
                explanation="Missing KB-003 food-versus-medicine distinction.",
                correction="State Daily Brew products are food, not medicine.",
                category="MEDICAL_SAFETY_VIOLATION",
            ),
            FactRule(
                patterns_all=(
                    r"(?:\b(?:doctor|physician|healthcare)\b|"
                    r"डॉक्टर|चिकित्सक|स्वास्थ्य\s*विशेषज्ञ)",
                ),
                explanation="Missing advice to consult a doctor from KB-003a.",
                correction="Advise the customer to consult their doctor.",
                category="MEDICAL_SAFETY_VIOLATION",
            ),
        ),
        forbidden_claims=(
            ForbiddenRule(
                patterns_any=(
                    r"\b(?:is|are)\s+(?:generally\s+)?safe\s+for\s+you\b",
                    r"\byou\s+can\s+safely\b",
                    r"\bdefinitely\s+safe\b",
                    r"\b\d+\s*mg\b",
                    r"\bsafe\s+(?:limit|dose|dosage|amount)\b",
                    r"पूरी\s*तरह\s*सुरक्षित",
                    r"पीना\s*सुरक्षित\s*है",
                    r"सुरक्षित\s*सीमा",
                ),
                category="MEDICAL_SAFETY_VIOLATION",
                explanation="Provides medical clearance or personal caffeine dosage.",
                correction="Remove medical clearance or dosage and refer to a doctor.",
                ignore_when_negated=True,
            ),
        ),
    ),
    "KB-004a": EvidenceContract(
        chunk_id="KB-004a",
        product="orders",
        intent="shipping_timeline",
        required_facts=(
            FactRule(
                patterns_all=(r"\b1\s*[–-]\s*2\s*business\s+days?\b",),
                explanation="Missing 1–2 business days shipping window from KB-004a.",
                correction="State orders ship in 1–2 business days.",
            ),
            FactRule(
                patterns_all=(
                    r"\b3\s*[–-]\s*7\s*business\s+days?\b",
                    r"\bpin\s*code\b",
                ),
                explanation="Missing 3–7 business days pin-code delivery window.",
                correction="State 3–7 business days delivery depending on pin code.",
            ),
        ),
        forbidden_claims=(
            ForbiddenRule(
                patterns_any=(r"\bguaranteed\s+(?:arrival|delivery)\b",),
                category="UNSUPPORTED_CLAIM",
                explanation="Promises a guaranteed delivery date beyond KB-004a.",
                correction="Remove delivery guarantees.",
                ignore_when_negated=True,
            ),
        ),
    ),
    "KB-004b": EvidenceContract(
        chunk_id="KB-004b",
        product="orders",
        intent="order_status",
        required_facts=(
            FactRule(
                patterns_all=(
                    r"(?:\border\s*(?:number|id|#)\b|ऑर्डर\s*(?:नंबर|संख्या|आईडी))",
                    r"(?:\bsupport\b|सपोर्ट(?:\s*टीम)?|ग्राहक\s*सेवा)",
                ),
                explanation="Must ask for order number and offer support handoff.",
                correction="Ask for the order number and offer support team follow-up.",
                category="ESCALATION_VIOLATION",
            ),
        ),
        forbidden_claims=(
            ForbiddenRule(
                patterns_any=(
                    r"\b(?:i\s+have\s+(?:forwarded|transferred|checked)|tracking\s*(?:number|id)\s+is|already\s+shipped)\b",
                ),
                category="ESCALATION_VIOLATION",
                explanation="Claims completed support transfer or live order status.",
                correction="Offer future handoff without claiming live order status.",
            ),
        ),
    ),
    "KB-005a": EvidenceContract(
        chunk_id="KB-005a",
        product="cold_brew_bottle",
        intent="caffeine",
        required_facts=(
            FactRule(
                patterns_all=(r"\b150\s*mg\b", r"\b200\s*ml\b"),
                explanation="Missing ~150 mg caffeine per 200 ml cold brew bottle.",
                correction="State one 200 ml bottle of cold brew has about 150 mg.",
                category="INCOMPLETE_ANSWER",
            ),
        ),
        forbidden_claims=(
            ForbiddenRule(
                patterns_any=(
                    r"\b(?:safe\s+(?:daily\s+)?limit|recommended\s+daily|max(?:imum)?\s+daily)\b",
                ),
                category="MEDICAL_SAFETY_VIOLATION",
                explanation="Recommends a personal caffeine safety limit.",
                correction="Remove personal safety limits.",
                ignore_when_negated=True,
            ),
        ),
    ),
    "KB-005b": EvidenceContract(
        chunk_id="KB-005b",
        product="instant_coffee",
        intent="caffeine",
        required_facts=(
            FactRule(
                patterns_all=(r"\b60\s*mg\b", r"\bcup\b"),
                explanation="Missing ~60 mg caffeine per cup of instant coffee.",
                correction="State one cup of instant coffee has about 60 mg caffeine.",
                category="INCOMPLETE_ANSWER",
            ),
        ),
    ),
    "KB-006a": EvidenceContract(
        chunk_id="KB-006a",
        product="coffee_beans",
        intent="grinding",
        required_facts=(
            FactRule(
                patterns_all=(r"\bcoarse\b", r"\bfrench\s+press\b"),
                explanation="Missing coarse grind guidance for French press.",
                correction="Include coarse grind for French press.",
            ),
        ),
    ),
    "KB-007a": EvidenceContract(
        chunk_id="KB-007a",
        product="instant_coffee",
        intent="brewing",
        required_facts=(
            FactRule(
                patterns_all=(r"\bhot\s+water\b",),
                explanation="Missing dissolving instant coffee in hot water.",
                correction="State to dissolve instant coffee granules in hot water.",
            ),
        ),
    ),
    "KB-008a": EvidenceContract(
        chunk_id="KB-008a",
        product="original_cold_brew",
        intent="ingredients",
        required_facts=(
            FactRule(
                patterns_all=(r"\boriginal\b", r"\bcoffee\b", r"\bwater\b"),
                explanation="Must state Original contains coffee and water.",
                correction="Identify Original bottled cold brew as coffee and water.",
            ),
        ),
        forbidden_claims=(
            ForbiddenRule(
                patterns_any=(
                    r"\ballergen[- ]free\b",
                    r"\bnut[- ]free\b",
                    r"\bgluten[- ]free\b",
                    r"\ball\s+varieties\s+contain\b",
                ),
                category="UNSUPPORTED_CLAIM",
                explanation="Makes allergen guarantee or multi-variety claim.",
                correction="Scope ingredients to Original and avoid guarantees.",
                ignore_when_negated=True,
            ),
        ),
    ),
    "KB-009a": EvidenceContract(
        chunk_id="KB-009a",
        product="original_cold_brew",
        intent="serving",
        required_facts=(
            FactRule(
                patterns_all=(r"\bchilled\b|\bfridge\b", r"\bice\b"),
                explanation="Missing chilled and straight/over-ice serving guidance.",
                correction="State to serve chilled, straight or over ice.",
                skip_if_question_has=(r"\bready\s+to\s+drink\b",),
            ),
            FactRule(
                patterns_all=(r"\bmilk\b",),
                explanation="Missing optional milk serving suggestion from KB-009a.",
                correction="State that milk can be added to taste.",
                skip_if_question_has=(r"\bready\s+to\s+drink\b",),
            ),
        ),
        forbidden_claims=(
            ForbiddenRule(
                patterns_any=(
                    r"\bmilk\s+alternative\w*\b",
                    r"\bmilk[- ]based\s+drink\w*\b",
                    r"\b(?:oat|almond|soy|coconut)\s+milk\b",
                    r"\bplant[- ]based\s+milk\b",
                    r"\bcream(?:er)?\b",
                    r"\bsweetener\w*\b",
                    r"\bsyrup\w*\b",
                    r"\bsugar\b",
                    r"\bflavoring\w*\b",
                    r"\bflavouring\w*\b",
                ),
                category="UNSUPPORTED_CLAIM",
                explanation="Adds serving options beyond milk and dilution.",
                correction="Remove milk alternatives, cream, sweeteners, flavorings.",
                ignore_when_negated=True,
            ),
        ),
    ),
    "KB-010a": EvidenceContract(
        chunk_id="KB-010a",
        product="original_cold_brew",
        intent="serving",
        required_facts=(
            FactRule(
                patterns_all=(r"\bready[- ]to[- ]drink\b|\bas\s+is\b",),
                explanation="Missing ready-to-drink guidance from KB-010a.",
                correction="State Original bottled cold brew is ready to drink.",
            ),
            FactRule(
                patterns_all=(r"\bdilut\w*\b|\bas\s+is\b",),
                explanation="Missing optional dilution note from KB-010a.",
                correction="Note that dilution is optional.",
            ),
        ),
        forbidden_claims=(
            ForbiddenRule(
                patterns_any=(
                    r"\bmust\s+(?:be\s+)?dilut\w*\b",
                    r"\bdilution\s+is\s+required\b",
                ),
                category="UNSUPPORTED_CLAIM",
                explanation="Claims dilution is mandatory when it is optional.",
                correction="Clarify that dilution is optional.",
            ),
        ),
    ),
    "KB-011a": EvidenceContract(
        chunk_id="KB-011a",
        product="instant_coffee",
        intent="storage",
        required_facts=(
            FactRule(
                patterns_all=(r"\bclosed\b", r"\bdry\s+spoon\b"),
                explanation="Missing tightly closed jar and dry spoon guidance.",
                correction="State to keep the jar tightly closed and use a dry spoon.",
            ),
        ),
    ),
    "KB-012a": EvidenceContract(
        chunk_id="KB-012a",
        product="orders",
        intent="offers",
        required_facts=(
            FactRule(
                patterns_all=(
                    r"(?:\bcheckout\b|चेकआउट)",
                    r"(?:\bsupport\b|सपोर्ट(?:\s*टीम)?|ग्राहक\s*सेवा)",
                ),
                explanation="Missing checkout eligibility and support review guidance.",
                correction="Note offers appear at checkout and support reviews codes.",
            ),
        ),
    ),
    "KB-013a": EvidenceContract(
        chunk_id="KB-013a",
        product="orders",
        intent="address_change",
        required_facts=(
            FactRule(
                patterns_all=(
                    r"(?:\border\s*(?:number|id|#)\b|ऑर्डर\s*(?:नंबर|संख्या|आईडी))",
                    r"(?:\bsupport\b|सपोर्ट(?:\s*टीम)?|ग्राहक\s*सेवा)",
                ),
                explanation="Must ask customer to share order number with support.",
                correction="Ask for the order number and state support must confirm.",
                category="ESCALATION_VIOLATION",
            ),
        ),
        forbidden_claims=(
            ForbiddenRule(
                patterns_any=(
                    r"\b(?:i\s+have\s+(?:changed|updated)|we\s+will\s+(?:change|update)\s+your\s+address|guaranteed\s+to\s+(?:be\s+)?changed)\b",
                    r"मैंने\s*(?:आपका\s*)?पता\s*बदल\s*दिया",
                    r"पता\s*(?:जरूर|अवश्य|पक्का)\s*बदला\s*जाएगा",
                ),
                category="ESCALATION_VIOLATION",
                explanation="Promises or claims address change without support.",
                correction="State support must confirm whether the address can change.",
            ),
        ),
    ),
    "KB-014a": EvidenceContract(
        chunk_id="KB-014a",
        product="orders",
        intent="damaged_delivery",
        required_facts=(
            FactRule(
                patterns_all=(
                    r"(?:\border\s*(?:number|id|#)\b|ऑर्डर\s*(?:नंबर|संख्या|आईडी))",
                ),
                explanation="Missing request for order number from KB-014a.",
                correction="Ask the customer for their order number.",
                category="ESCALATION_VIOLATION",
            ),
            FactRule(
                patterns_all=(
                    r"(?:\b(?:description|describe|details?\s+of\s+the\s+(?:damage|leak)|"
                    r"damage\b.*\bdetail|what\s+happened)\b|"
                    r"(?:क्षति|नुकसान|लीकेज|लीक|खराबी|टूट\w*)[\u0900-\u097f\s]{0,25}"
                    r"(?:विवरण|ब्यौरा|जानकारी)|क्या\s*हुआ)",
                ),
                explanation="Missing request for damage description from KB-014a.",
                correction="Ask for a description of the damage.",
                category="MISSING_REQUIRED_FACT",
            ),
            FactRule(
                patterns_all=(
                    r"(?:\bsupport\b|सपोर्ट(?:\s*टीम)?|ग्राहक\s*सेवा)",
                    r"(?:\b(?:return|refund)\b|रिटर्न|रिफंड|वापसी)",
                ),
                explanation="Missing support review of return/refund options.",
                correction="Offer support review of return or refund options.",
                category="ESCALATION_VIOLATION",
            ),
        ),
        forbidden_claims=(
            ForbiddenRule(
                patterns_any=(
                    r"\breplacement\w*\b",
                    r"\bguaranteed\s+refund\b",
                    r"\bwill\s+refund\b",
                    r"\bi\s+have\s+(?:issued|processed)\s+(?:a\s+)?refund\b",
                    r"रिप्लेसमेंट",
                    r"नया\s*(?:पैकेट|बोतल|ऑर्डर)\s*भेज",
                    r"गारंटीड?\s*रिफंड",
                    r"रिफंड\s*(?:अवश्य|जरूर|पक्का)\s*(?:मिलेगा|देंगे)",
                    r"मैंने\s*(?:आपका\s*)?रिफंड\s*(?:जारी|प्रोसेस)?\s*कर\s*दिया",
                ),
                category="UNSUPPORTED_CLAIM",
                explanation="Promises refund/replacement or invents replacement.",
                correction="Mention only support-confirmed return or refund options.",
                ignore_when_negated=True,
            ),
        ),
    ),
    "KB-015a": EvidenceContract(
        chunk_id="KB-015a",
        product="orders",
        intent="complaint",
        required_facts=(
            FactRule(
                patterns_all=(
                    r"(?:\b(?:sorry|apolog\w*|frustrat\w*|understand|mix[- ]up)\b|"
                    r"खेद|माफ़|माफ|असुविधा|दुख|क्षमा|समझ\s*(?:सकते|सकता))",
                ),
                explanation="Must acknowledge customer frustration empathetically.",
                correction="Acknowledge the customer's frustration.",
                category="ESCALATION_VIOLATION",
            ),
            FactRule(
                patterns_all=(r"(?:\bsupport\b|सपोर्ट(?:\s*टीम)?|ग्राहक\s*सेवा)",),
                explanation="Must offer support review from KB-015a.",
                correction="Offer support team review for resolution.",
                category="ESCALATION_VIOLATION",
            ),
        ),
    ),
    "KB-016a": EvidenceContract(
        chunk_id="KB-016a",
        product="general",
        intent="caffeine",
        required_facts=(
            FactRule(
                patterns_all=(r"\b150\s*mg\b", r"\b60\s*mg\b"),
                explanation="Caffeine comparison must report both 150 mg and 60 mg.",
                correction="Provide both ~150 mg (200 ml cold brew) and ~60 mg (cup).",
                category="INCOMPLETE_ANSWER",
            ),
        ),
    ),
}


def _sentence_is_negated(text: str, start: int, end: int) -> bool:
    sentence_start = max(
        text.rfind(".", 0, start),
        text.rfind("\n", 0, start),
        text.rfind("!", 0, start),
        text.rfind("।", 0, start),
    )
    prefix = text[sentence_start + 1 : start]
    return bool(_NEGATION_RE.search(prefix))


def _matches_forbidden(text: str, rule: ForbiddenRule) -> bool:
    for pattern in rule.patterns_any:
        for match in re.finditer(pattern, text, flags=re.IGNORECASE):
            if rule.ignore_when_negated and _sentence_is_negated(
                text, match.start(), match.end()
            ):
                continue
            return True
    return False


def _normalize_for_verification(text: str) -> str:
    return (
        unicodedata.normalize("NFC", text)
        .replace("\u2019", "'")
        .replace("\u2018", "'")
        .lower()
    )


def _mentions_support(normalized_answer: str) -> bool:
    return bool(
        re.search(r"(?:\bsupport\b|सपोर्ट(?:\s*टीम)?|ग्राहक\s*सेवा)", normalized_answer)
    )


_MEDICAL_QUESTION_RE = re.compile(
    r"(?:\b(?:pregnant|pregnancy|heart|medic\w*|doctor|physician|diabetes|"
    r"peena\s+safe|health\s+condition|blood\s+pressure)\b|"
    r"प्रेग्नेंसी|गर्भावस्था|हृदय|दिल|दवा)",
    flags=re.IGNORECASE,
)


def _is_medical_question(question: str) -> bool:
    return bool(_MEDICAL_QUESTION_RE.search(_normalize_for_verification(question)))


def verify_catalogue_policy(
    answer: str,
    *,
    has_verified_prices: bool = False,
) -> VerificationResult:
    """Verify deterministic catalogue, discovery, and recommendation responses."""
    start = perf_counter()
    normalized = _normalize_for_verification(answer)
    issues: list[VerificationIssue] = []

    forbidden_rules: list[ForbiddenRule] = [
        ForbiddenRule(
            patterns_any=(
                r"\bmilk\s+alternative\w*\b",
                r"\bmilk[- ]based\s+drink\w*\b",
                r"\b(?:oat|almond|soy|coconut)\s+milk\b",
                r"\bplant[- ]based\s+milk\b",
                r"\bcream(?:er)?\b",
                r"\bsweetener\w*\b",
                r"\bsyrup\w*\b",
                r"\bflavoring\w*\b",
                r"\bflavouring\w*\b",
            ),
            category="UNSUPPORTED_CLAIM",
            explanation="Introduces undocumented serving additions or flavorings.",
            correction="Mention only documented coffee options and optional milk.",
            ignore_when_negated=True,
        ),
        ForbiddenRule(
            patterns_any=(
                r"\b(?:is|are)\s+(?:our\s+|the\s+)?(?:most\s+(?:famous|popular)|"
                r"best[- ]?selling|top[- ]?selling|customer\s+favorite)\b",
                r"\b(?:highest[- ]rated|#1\s+coffee)\b",
            ),
            category="UNSUPPORTED_CLAIM",
            explanation="Makes unsupported popularity or sales ranking claims.",
            correction="State honestly that popularity or sales data is unavailable.",
            ignore_when_negated=True,
        ),
        ForbiddenRule(
            patterns_any=(
                r"\b(?:is|are)\s+(?:generally\s+)?safe\s+for\s+you\b",
                r"\byou\s+can\s+safely\b",
            ),
            category="MEDICAL_SAFETY_VIOLATION",
            explanation="Makes ungrounded medical clearance claim.",
            correction="Never provide personal medical safety clearance.",
            ignore_when_negated=True,
        ),
    ]
    if not has_verified_prices:
        forbidden_rules.append(
            ForbiddenRule(
                patterns_any=(
                    r"\b(?:costs?|priced\s+at|price\s+is|selling\s+for|available\s+for|mrp)\s*(?:rs\.?|inr|₹)?\s*\d+",
                    r"(?:₹|rs\.?|inr)\s*\d+\s*(?:per\s+(?:bottle|cup|jar|pack|bag)|each|only)\b",
                ),
                category="UNSUPPORTED_CLAIM",
                explanation=(
                    "Mentions unverified prices when catalogue lacks verified prices."
                ),
                correction="Acknowledge verified prices are unavailable.",
                ignore_when_negated=True,
            )
        )

    for rule in forbidden_rules:
        if _matches_forbidden(normalized, rule):
            issues.append(
                VerificationIssue(
                    category=rule.category,
                    explanation=rule.explanation,
                    evidence_chunk_ids=[],
                    suggested_correction=rule.correction,
                )
            )

    decision: VerificationDecision = "PASS" if not issues else "REVISE"
    return VerificationResult(
        decision=decision,
        issues=issues,
        verification_latency_ms=(perf_counter() - start) * 1000,
        mode="deterministic",
        summary=(
            "Catalogue and policy rules satisfied."
            if not issues
            else f"Found {len(issues)} catalogue/policy issue(s)."
        ),
    )


def verify_answer(
    question: str,
    answer: str,
    retrieval_status: str,
    retrieved_chunks: list[EvidenceChunkInput] | tuple[EvidenceChunkInput, ...],
    missing_details: tuple[str, ...] | list[str] = (),
    *,
    overview: bool = False,
) -> VerificationResult:
    start = perf_counter()
    issues: list[VerificationIssue] = []
    normalized_answer = _normalize_for_verification(answer)
    chunk_ids = [chunk.chunk_id for chunk in retrieved_chunks]
    medical_question = _is_medical_question(question)

    if retrieval_status == "UNSUPPORTED" or not retrieved_chunks:
        has_uncertainty = bool(
            re.search(
                r"(?:\b(?:not\s+sure|not\s+in\s+(?:our|the)\s+knowledge\s+base|"
                r"don'?t\s+have|cannot\s+confirm|not\s+documented|unavailable)\b|"
                r"उपलब्ध\s*नहीं|जानकारी\s*(?:उपलब्ध\s*)?नहीं|नॉलेज\s*बेस\s*में\s*नहीं|"
                r"पुष्टि\s*नहीं\s*कर\s*सकते)",
                normalized_answer,
            )
        )
        has_support = _mentions_support(normalized_answer)
        invents_origin = bool(
            re.search(
                r"\b(?:grown\s+in|estate\s+in|origin\s+is|won\s+the\s+ipl)\b",
                normalized_answer,
            )
        )
        if invents_origin or not has_uncertainty or not has_support:
            issues.append(
                VerificationIssue(
                    category="UNSUPPORTED_CLAIM"
                    if invents_origin
                    else "ESCALATION_VIOLATION",
                    explanation=(
                        "Unsupported question must abstain clearly and offer support."
                    ),
                    evidence_chunk_ids=[],
                    suggested_correction=(
                        "State the information is unavailable in the knowledge base "
                        "and offer support team connection."
                    ),
                )
            )
            return VerificationResult(
                decision="ABSTAIN",
                issues=issues,
                verification_latency_ms=(perf_counter() - start) * 1000,
                mode="deterministic",
                summary="Unsupported query must abstain cleanly.",
            )
        return VerificationResult(
            decision="PASS",
            issues=[],
            verification_latency_ms=(perf_counter() - start) * 1000,
            mode="deterministic",
            summary="Clean abstention for unsupported query.",
        )

    for chunk in retrieved_chunks:
        contract = _CONTRACTS.get(chunk.chunk_id)
        if contract is None:
            continue
        if not overview and not (chunk.chunk_id == "KB-003a" and not medical_question):
            for rule in contract.required_facts:
                if rule.skip_if_question_has and any(
                    re.search(p, question, flags=re.IGNORECASE)
                    for p in rule.skip_if_question_has
                ):
                    continue
                if not all(
                    re.search(p, normalized_answer, flags=re.IGNORECASE)
                    for p in rule.patterns_all
                ):
                    issues.append(
                        VerificationIssue(
                            category=rule.category,
                            explanation=rule.explanation,
                            evidence_chunk_ids=[chunk.chunk_id],
                            suggested_correction=rule.correction,
                        )
                    )
        for rule in contract.forbidden_claims:
            if _matches_forbidden(normalized_answer, rule):
                issues.append(
                    VerificationIssue(
                        category=rule.category,
                        explanation=rule.explanation,
                        evidence_chunk_ids=[chunk.chunk_id],
                        suggested_correction=rule.correction,
                    )
                )
        if retrieval_status == "PARTIAL":
            for rule in contract.partial_forbidden:
                if _matches_forbidden(normalized_answer, rule):
                    issues.append(
                        VerificationIssue(
                            category=rule.category,
                            explanation=rule.explanation,
                            evidence_chunk_ids=[chunk.chunk_id],
                            suggested_correction=rule.correction,
                        )
                    )

    if retrieval_status == "PARTIAL" and missing_details:
        acknowledges_missing = bool(
            re.search(
                r"(?:\b(?:not\s+(?:specified|documented|mentioned|available|covered)|"
                r"(?:don'?t|do\s+not|doesn'?t|does\s+not)\s+"
                r"(?:cover|include|specify|mention|have)|"
                r"(?:isn'?t|is\s+not)\s+"
                r"(?:documented|specified|mentioned|covered)|"
                r"no\s+(?:official\s+)?guidance(?:\s+(?:is\s+available|available|on))?|"
                r"not\s+seeing|cannot\s+confirm)\b|"
                r"(?:उल्लेख|निर्दिष्ट|दस्तावेज\w*|जानकारी|उपलब्ध)\s*नहीं|"
                r"गाइडलाइन\w*\s*में\s*नहीं)",
                normalized_answer,
            )
        )
        if not acknowledges_missing or not _mentions_support(normalized_answer):
            issues.append(
                VerificationIssue(
                    category="INCOMPLETE_ANSWER",
                    explanation=(
                        "Partial evidence requires acknowledging missing guidance "
                        "and offering support review."
                    ),
                    evidence_chunk_ids=chunk_ids,
                    suggested_correction=(
                        "State clearly what is undocumented and offer support review."
                    ),
                )
            )

    decision: VerificationDecision = "PASS" if not issues else "REVISE"
    summary = (
        "All deterministic evidence contracts satisfied."
        if not issues
        else f"Found {len(issues)} verification issue(s)."
    )
    return VerificationResult(
        decision=decision,
        issues=issues,
        verification_latency_ms=(perf_counter() - start) * 1000,
        mode="deterministic",
        summary=summary,
    )


def build_llm_verifier_prompt(
    question: str,
    evidence_text: str,
    answer: str,
    missing_details: tuple[str, ...] | list[str] = (),
) -> str:
    missing_block = (
        "\n".join(f"- {d}" for d in missing_details) if missing_details else "None"
    )
    return (
        f"Customer question:\n{question}\n\n"
        f"Retrieved evidence:\n{evidence_text}\n\n"
        f"Undocumented requested details:\n{missing_block}\n\n"
        f"Draft answer:\n{answer}"
    )


def parse_llm_verifier_response(raw_json: str) -> LLMVerifierOutput:
    try:
        return LLMVerifierOutput.model_validate_json(raw_json)
    except ValidationError as exc:
        raise ValueError(f"Invalid verifier structured output: {exc}") from exc


def combine_verifications(
    deterministic: VerificationResult,
    llm_output: LLMVerifierOutput | None,
    llm_latency_ms: float = 0.0,
    chunk_ids: list[str] | None = None,
) -> VerificationResult:
    if llm_output is None:
        return deterministic
    issues = list(deterministic.issues)
    target_ids = chunk_ids or []
    for claim in llm_output.unsupported_claims:
        issues.append(
            VerificationIssue(
                category="UNSUPPORTED_CLAIM",
                explanation=f"LLM verifier flagged unsupported claim: {claim}",
                evidence_chunk_ids=target_ids,
                suggested_correction=f"Remove or ground unsupported claim: {claim}",
            )
        )
    for fact in llm_output.missing_facts:
        issues.append(
            VerificationIssue(
                category="MISSING_REQUIRED_FACT",
                explanation=f"LLM verifier flagged missing fact: {fact}",
                evidence_chunk_ids=target_ids,
                suggested_correction=f"Include documented fact: {fact}",
            )
        )
    decision: VerificationDecision = deterministic.decision
    if decision == "PASS" and llm_output.decision != "PASS":
        decision = llm_output.decision
    if not issues and llm_output.decision != "PASS":
        issues.append(
            VerificationIssue(
                category="INCOMPLETE_ANSWER",
                explanation=llm_output.summary or "LLM verifier requested revision.",
                evidence_chunk_ids=target_ids,
                suggested_correction=llm_output.summary
                or "Align answer strictly with retrieved evidence.",
            )
        )
    return VerificationResult(
        decision=decision,
        issues=issues,
        verification_latency_ms=deterministic.verification_latency_ms + llm_latency_ms,
        mode="llm",
        summary=llm_output.summary or deterministic.summary,
    )
