from openai import OpenAI
from app.core.config import settings

def embed_text_openai(text: str) -> list[float]:
    text = (text or "").strip()
    if not text:
        return [0.0] * settings.openai_embed_dim

    if not settings.openai_api_key:
        raise RuntimeError("OPENAI_API_KEY is missing from .env")

    client = OpenAI(api_key=settings.openai_api_key)

    res = client.embeddings.create(
        model=settings.openai_embed_model,
        input=text,
    )
    return res.data[0].embedding
