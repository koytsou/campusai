from dotenv import load_dotenv
import os

load_dotenv()

class Settings:
    database_url: str = os.getenv("DATABASE_URL", "")

    jwt_secret: str = os.getenv("JWT_SECRET", "change_me")
    jwt_algorithm: str = os.getenv("JWT_ALGORITHM", "HS256")
    jwt_expires_minutes: int = int(os.getenv("JWT_EXPIRES_MINUTES", "60"))

    # ✅ OpenAI
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    openai_embed_model: str = os.getenv("OPENAI_EMBED_MODEL", "text-embedding-3-small")
    openai_embed_dim: int = int(os.getenv("OPENAI_EMBED_DIM", "1536"))

    openai_chat_model: str = os.getenv("OPENAI_CHAT_MODEL", "gpt-4o-mini")
    
settings = Settings()
