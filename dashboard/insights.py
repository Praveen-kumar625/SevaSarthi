"""
LLM-powered insight engine for the analytics dashboard.

Analyzes conversation metrics + ElevenLabs docs RAG to generate
actionable, platform-aware optimization recommendations.

Three insight types:
1. RAG Performance — knowledge gaps and content recommendations
2. Node Performance — bottleneck detection and optimization tips
3. Proactive Patterns — escalation/failure pattern analysis
"""

import os

import pandas as pd
from dotenv import load_dotenv
from openai import OpenAI
from pinecone import Pinecone

from dashboard.metrics import count_auth_outcomes, format_rate

load_dotenv()

ELEVENLABS_INDEX = os.getenv("PINECONE_ELEVENLABS_INDEX", "elevenlabs-docs")
EMBEDDING_MODEL = "text-embedding-3-small"


def _get_platform_context(query: str, top_k: int = 3) -> str:
    """Retrieve relevant ElevenLabs documentation for context."""
    api_key = os.getenv("PINECONE_API_KEY")
    if not api_key:
        return ""

    try:
        pc = Pinecone(api_key=api_key)
        openai_client = OpenAI()

        resp = openai_client.embeddings.create(input=[query], model=EMBEDDING_MODEL)
        vector = resp.data[0].embedding

        index = pc.Index(ELEVENLABS_INDEX)
        results = index.query(vector=vector, top_k=top_k, include_metadata=True)

        if results.matches:
            contexts = []
            for m in results.matches:
                source = m.metadata.get("source", "unknown")
                text = m.metadata.get("text", "")[:500]
                contexts.append(f"[{source}]: {text}")
            return "\n\n".join(contexts)
    except Exception:
        pass

    return ""


def generate_insights(df: pd.DataFrame, auth_df: pd.DataFrame = None) -> list[dict]:
    """Generate LLM-powered insights from conversation metrics.

    Returns list of {"type": str, "title": str, "detail": str, "priority": str}
    """
    if df.empty:
        return []

    # Older schemas may lack newer analytics columns; treat a missing
    # column as no data for that metric instead of crashing the page.
    df = df.copy()
    for column in ("intent", "response_time_ms", "rag_query", "rag_score"):
        if column not in df.columns:
            df[column] = pd.NA

    # Build metrics summary. Every rate carries its n/denominator so
    # the model (and any reader) can see the sample behind it.
    total = len(df)
    escalated = int((df["intent"] == "escalate").sum())

    response_n = int(df["response_time_ms"].notna().sum())
    avg_response_str = (
        f"{df['response_time_ms'].mean():.0f}ms (n={response_n} of {total} requests)"
        if response_n
        else "N/A (0 timed requests)"
    )

    # RAG metrics
    rag_df = df[df["rag_query"].notna() & (df["rag_query"] != "")]
    low_rag = rag_df[rag_df["rag_score"].fillna(1) < 0.4] if not rag_df.empty else pd.DataFrame()

    # Intent distribution
    intent_counts = df["intent"].value_counts().to_dict()

    # Node timing
    classify_n = (
        int(df["intent_classify_ms"].notna().sum())
        if "intent_classify_ms" in df.columns
        else 0
    )
    classify_avg_str = (
        f"{df['intent_classify_ms'].mean():.0f}ms (n={classify_n} of {total} requests)"
        if classify_n
        else "N/A (0 timed requests)"
    )

    # Auth metrics: denominator is success + failure only. Handoff
    # rows (result 'transferred') share this table but are not auth
    # attempts; counting them would dilute the failure rate. This
    # matches dashboard/app.py. Auth rows are all-time, not limited
    # to the conversation date range selected in the sidebar.
    auth_success = auth_failures = auth_other = 0
    if auth_df is not None and not auth_df.empty and "result" in auth_df.columns:
        auth_success, auth_failures, auth_other = count_auth_outcomes(auth_df["result"])

    metrics_summary = f"""
CONVERSATION METRICS (sample: {total} logged requests from the demo database;
seed citizens are fictional, so do not generalise beyond this sample):
- Total requests: {total}
- Escalation rate: {format_rate(escalated, total)}
- Avg response time: {avg_response_str}
- Intent distribution (counts of {total}): {intent_counts}
- Intent classify avg: {classify_avg_str}
- RAG low-score rate (<0.4): {format_rate(len(low_rag), len(rag_df))} of RAG queries
- Auth failure rate (all-time audit rows): {format_rate(auth_failures, auth_success + auth_failures)}; {auth_other} non-auth row(s) such as handoffs excluded from the denominator
"""

    if not low_rag.empty:
        gap_queries = low_rag["rag_query"].tolist()[:5]
        metrics_summary += f"- Knowledge gap queries: {gap_queries}\n"

    # Get platform context from ElevenLabs docs
    platform_context = _get_platform_context(
        "voice agent optimization latency performance knowledge base workflow"
    )

    # Generate insights via LLM
    try:
        client = OpenAI()
        response = client.chat.completions.create(
            model="gpt-4o",
            temperature=0.3,
            messages=[
                {"role": "system", "content": """You are an expert Forward Deployed Engineer analyzing a voice agent system built on ElevenLabs + LangGraph.

Given conversation metrics and ElevenLabs platform documentation, generate 3-5 actionable recommendations.

Each recommendation must be:
- SPECIFIC: reference actual metrics with their n/denominator and thresholds; flag small samples instead of treating rates as population values
- ACTIONABLE: say exactly what to change
- PLATFORM-AWARE: leverage ElevenLabs features when relevant

Format each as JSON: {"type": "rag|performance|pattern", "title": "short title", "detail": "2-3 sentence recommendation", "priority": "high|medium|low"}

Return a JSON array of recommendations. No markdown, just valid JSON."""},
                {"role": "user", "content": f"""
{metrics_summary}

ELEVENLABS PLATFORM CONTEXT:
{platform_context}

Generate actionable recommendations based on these metrics and platform capabilities."""}
            ],
        )

        import json
        content = response.choices[0].message.content.strip()
        # Handle potential markdown wrapping
        if content.startswith("```"):
            content = content.split("\n", 1)[1].rsplit("```", 1)[0]
        insights = json.loads(content)
        return insights

    except Exception as e:
        return [{"type": "error", "title": "Insight generation failed", "detail": str(e), "priority": "low"}]
