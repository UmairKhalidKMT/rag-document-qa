import os
from dotenv import load_dotenv
from google import genai

load_dotenv()
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

emb = client.models.embed_content(model="gemini-embedding-001", contents="hello rag")
reply = client.models.generate_content(model="gemini-3.8-flash", contents="Say OK")

embedding_values = emb.embeddings[0].values if emb.embeddings else None
if embedding_values is None:
    raise ValueError("Embedding response did not contain values")

print("Dims:", len(embedding_values), "| Reply:", (reply.text or "").strip())