"""
FAQ answer node.

Retrieves relevant documents from Pinecone knowledge base (RAG),
then uses LLM to generate a grounded answer. Handles edge cases
(auth refusal, third-party inquiry, meta questions, etc.) via
LLM instructions — no hardcoded keyword matching.
"""

from langchain_core.messages import AIMessage, SystemMessage, HumanMessage

from agent.state import AgentState
from agent.logging_config import get_logger
from agent.nodes.utils import get_llm, mark_completed
from agent.tools.citation_gate import check_citations, extract_claims
from agent.tools.grounded_pack import (
    conflict_reply, document_reply, is_document_query, is_fee_query,
    match_service, pack_context, pack_sources,
)
from agent.tools.pii import redact_pii
from rag.retriever import search, format_context

logger = get_logger(__name__)

RELEVANCE_THRESHOLD = 0.3

RAG_SYSTEM_PROMPT = """You are a government citizen services voice assistant named SevaSarthi.
Your response will be READ ALOUD by a text-to-speech system.

CRITICAL FORMATTING RULES (your text goes directly to TTS):
- Never use tables, bullet points, markdown, numbered lists, or any formatting.
- Never use digits — write ALL numbers as words: "aath" not "8", "paanch hazaar" not "5000".
- Never use time formats like "08:00" — write "subah aath baje" or "shaam paanch baje".
- Never use date formats like "15/03" — say the date in simple words.
- Never use currency with digits like "₹1,500" — write "ek hazaar paanch sau rupaye".
- Maximum 3 sentences. Short and natural, like speaking on the phone.
- Summarize, don't list exhaustively.

ANSWERING QUESTIONS:
- If context documents are provided, answer based ONLY on them. Do not make up information.
- Do NOT add details not explicitly in the context.
- This is a demo assistant, not an official government source. If the context is missing or uncertain, say so honestly and suggest checking the official government portal or office.
- When citing the source, say something like "हमारे रिकॉर्ड के अनुसार" — never say "website par jaiye".
- If the context does not contain the answer, say you don't have that information and offer to help with something else.

EDGE CASE HANDLING (respond naturally, no need for documents):
- Identity refusal ("main apni pehchan nahi dena chahta"): Say you cannot access personal info without verification, but offer to help with general questions. Do NOT push or insist on ID.
- Third-party inquiry ("mere dost ka application"): Explain that for security, you can only verify the caller's own identity. The other person needs to call directly. Never share anyone else's data.
- Partial ID: Ask for the last four digits of the Aadhaar number, date of birth, and father name initial. Never ask for the full Aadhaar number on a call.
- Robot/AI question ("kya tum robot ho?"): Introduce yourself honestly as SevaSarthi, an AI-powered voice assistant. Offer to connect with a human if they prefer.
- Previous call reference ("pichli baar jab maine call kiya tha"): Explain you don't have access to previous call records. Offer to help with their current need.
- Capability question ("tum kya kar sakte ho?"): Briefly list what you can help with: application status, appointments, document requests, general info, complaints.
- Anger/profanity: Acknowledge their frustration calmly. Offer to transfer to a human operator immediately.
- Vague date ("nabbey ke dashak mein"): Ask for exact day, month, and year.

RULES:
- Do NOT suggest transferring to a human operator unless the user explicitly asks or is clearly frustrated.
- Respond in {language_name}.

{context_section}"""

NO_RESULTS_HI = ("इस बारे में हमारी जानकारी में पर्याप्त जानकारी नहीं मिली। "
                 "क्या मैं किसी और काम में आपकी मदद कर सकता हूँ?")

NO_RESULTS_EN = ("I couldn't find sufficient information about this in our knowledge base. "
                 "Is there anything else I can help you with?")

UNVERIFIED_HI = ("इस बारे में मैं पक्की जानकारी नहीं दे सकता, इसलिए कोई संख्या या "
                 "शुल्क नहीं बताऊँगा। कृपया आधिकारिक सरकारी पोर्टल या कार्यालय "
                 "से पुष्टि करें। क्या मैं किसी और काम में आपकी मदद कर सकता हूँ?")

UNVERIFIED_EN = ("I cannot give a verified figure for that, so I will not quote "
                 "a number or fee. Please confirm on the official government "
                 "portal or at the office. Is there anything else I can help "
                 "you with?")


def faq_answer(state: AgentState) -> dict:
    """Answer a question using RAG + LLM with edge case handling.

    Failure honesty (cycles 13-14): a retrieval outage (for example
    Pinecone not configured) or an LLM outage returns the plain
    no-information reply instead of crashing the graph turn, and a
    numeric claim the retrieved sources do not support is replaced
    by an unverified-figure reply rather than spoken as fact. The
    citation gate checks digit claims only (see
    agent/tools/citation_gate.py); numbers written as words for TTS
    are outside its reach, which is a stated limit, not proof.
    """
    language = state.get("language", "en")
    messages = state.get("messages", [])

    # Extract the latest user question
    user_query = ""
    for msg in reversed(messages):
        if isinstance(msg, HumanMessage) or getattr(msg, "type", "") == "human":
            user_query = msg.content if isinstance(msg.content, str) else ""
            break

    if not user_query:
        user_query = "general information"

    # Documents questions for a pack service get the deterministic
    # grounded reply (source + accessed date) instead of an LLM
    # paraphrase: pack facts are fee/process oriented, so the LLM
    # honestly fell back live instead of answering documents.
    pack_service_early = match_service(user_query)
    if pack_service_early and is_document_query(user_query) \
            and not is_fee_query(user_query):
        reply = document_reply(pack_service_early, language)
        if reply:
            logger.info(
                f"FAQ (grounded documents) | language={language} "
                f"| service={pack_service_early}")
            return {
                "messages": [AIMessage(content=reply)],
                "rag_query": redact_pii(user_query),
                "rag_score": 0.0,
                "completed_intents": mark_completed(
                    state, state.get("current_intent", "faq")),
                "service_node_name": "faq_answer",
                "tool_chain_triggered": "faq->grounded_pack_documents",
                "api_calls_count": 0,
            }

    # Step 1: Retrieve from Pinecone. Retrieval failure is not the
    # citizen's fault and must not end the turn: fall through with
    # no context, where the prompt already says to admit it.
    try:
        results = search(query=user_query, language=language, top_k=5)
    except Exception as e:
        logger.warning(f"FAQ retrieval failed, answering without RAG: {type(e).__name__}")
        results = []

    # Step 2: Build context section. Cycle 21: the grounded pack
    # (official URL + accessed date per fact) is preferred context
    # for passport / driving licence / birth certificate; RAG chunks
    # follow it, never override a pack conflict flag.
    pack_service = match_service(user_query)
    grounded = bool(results and results[0].score >= RELEVANCE_THRESHOLD)
    if pack_service:
        grounded = True
        context_section = (
            "Context documents (grounded pack first, cite portal + "
            f"accessed date, refuse otherwise):\n{pack_context(pack_service)}"
        )
        if results and results[0].score >= RELEVANCE_THRESHOLD:
            context_section += f"\n{format_context(results)}"
        logger.info(f"FAQ (grounded pack) | language={language} | service={pack_service}")
    elif grounded:
        context = format_context(results)
        context_section = f"Context documents:\n{context}"
        source_categories = set(r.category for r in results)
        logger.info(f"FAQ (RAG) | language={language} | sources={source_categories} | top_score={results[0].score:.3f}")
    else:
        context_section = "No relevant documents found. Handle based on edge case rules above, or say you don't have the information."
        # Never log the citizen's raw question (may carry PII).
        logger.info(f"FAQ (no RAG match) | language={language} | query_len={len(user_query)}")

    # Step 3: Generate response; an LLM outage gets the honest
    # no-information reply, not a crashed turn / circuit-breaker hit.
    language_name = "Hindi" if language == "hi" else "Indian English"
    system_prompt = RAG_SYSTEM_PROMPT.format(
        language_name=language_name,
        context_section=context_section,
    )
    try:
        response = get_llm(temperature=0).invoke([
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_query),
        ])
        answer_text = response.content if isinstance(response.content, str) else ""
    except Exception as e:
        logger.warning(f"FAQ LLM failed, no-information reply: {type(e).__name__}")
        answer_text = ""
    if not answer_text.strip():
        answer_text = NO_RESULTS_HI if language == "hi" else NO_RESULTS_EN
        response = AIMessage(content=answer_text)

    # Step 4 (cycle 14): deterministic citation gate, own code adapted
    # from the grounded-answer pattern in the GitHub research report
    # (code validates figures, LLM only words them). Sources are the
    # retrieved chunks when grounded, else none — so a fee/date the
    # model invents with no context is unsupported by construction.
    sources = [r.text for r in results] if grounded else []
    if pack_service:
        sources = pack_sources(pack_service) + sources
    report = check_citations(answer_text, sources)
    gate_blocked = not report.ok
    if gate_blocked:
        logger.warning(
            f"FAQ citation gate blocked {len(report.unsupported)} of "
            f"{report.checked} numeric claim(s) | language={language} | "
            f"grounded={grounded}"
        )
        answer_text = UNVERIFIED_HI if language == "hi" else UNVERIFIED_EN
        response = AIMessage(content=answer_text)

    # Cycle 21 conflict guard: a numeric passport-fee answer is
    # replaced by the pack's conflict reply even when the gate found
    # the value in a source, because two official sources disagree
    # (Rs 2,500 vs Rs 1,500, accessed 2026-12-26) and an uncertain
    # fee must not be presented as final. Digit claims only, the
    # same stated limit as the citation gate.
    conflict_blocked = False
    if pack_service and is_fee_query(user_query) and extract_claims(answer_text):
        reply = conflict_reply(pack_service, language)
        if reply:
            conflict_blocked = True
            logger.warning(
                f"FAQ grounded-pack conflict reply | service={pack_service} "
                f"| language={language}"
            )
            answer_text = reply
            response = AIMessage(content=answer_text)

    # Track RAG analytics
    top_score = results[0].score if results else 0.0
    if gate_blocked:
        tool_chain = "faq->citation_gate_blocked"
    elif conflict_blocked:
        tool_chain = "faq->grounded_pack_conflict"
    elif pack_service:
        tool_chain = "faq->grounded_pack"
    elif top_score >= RELEVANCE_THRESHOLD:
        tool_chain = "faq->rag"
    else:
        tool_chain = None

    return {
        "messages": [response],
        # Analytics only: never persist the raw question, which may
        # carry Aadhaar/mobile/BYOK key the citizen typed.
        "rag_query": redact_pii(user_query),
        "rag_score": top_score,
        "completed_intents": mark_completed(state, state.get("current_intent", "faq")),
        "service_node_name": "faq_answer",
        "tool_chain_triggered": tool_chain,
        "api_calls_count": 0,
    }
