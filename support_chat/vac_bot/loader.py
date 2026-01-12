# vac_bot/loader.py
import asyncio
from pathlib import Path
import os
from dotenv import load_dotenv
load_dotenv()

os.environ.setdefault("USER_AGENT", "VAC-FAQ-Bot/1.0")

from langchain_community.document_loaders import WebBaseLoader
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_openai import OpenAIEmbeddings
from langchain_community.vectorstores import FAISS
from langchain.schema import Document
from .static_faq import STATIC_FAQ

BASE = Path(__file__).parent
FAISS_DIR = BASE / "faiss"
FAISS_DIR.mkdir(exist_ok=True)
LAST = BASE / "last_refresh.txt"

embeddings = OpenAIEmbeddings()
URLS = [
    "https://www.veterans.gc.ca/en/contact-us/help/faqs",
    "https://www.veterans.gc.ca/en/contact-us/my-vac-account/frequently-asked-questions",
]

async def build():
    if LAST.exists() and LAST.read_text().strip() == "2025":
        try:
            return FAISS.load_local(FAISS_DIR, embeddings, allow_dangerous_deserialization=True)
        except:
            pass

    print("Building VAC FAQ index...")
    try:
        loader = WebBaseLoader(URLS)
        docs = await loader.aload()
        splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)
        chunks = splitter.split_documents(docs)
        db = FAISS.from_documents(chunks, embeddings)
    except Exception as e:
        print("Web failed → using static")
        docs = [
            Document(page_content=f"Q: {x['question']}\nA: {x['answer']}", metadata={"source": "static"})
            for x in STATIC_FAQ
        ]
        db = FAISS.from_documents(docs, embeddings)

    db.save_local(FAISS_DIR)
    LAST.write_text("2025")
    print("Index saved")
    return db

_vectorstore = None
def get_vectorstore():
    global _vectorstore
    if _vectorstore is None:
        # If there's no running event loop in this thread we can call
        # asyncio.run(build()) directly. If an event loop is already
        # running (e.g. when uvicorn is active), run build() in a
        # separate thread where asyncio.run() can create its own loop.
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            # No running loop in this thread — safe to run directly.
            _vectorstore = asyncio.run(build())
        else:
            # Active loop in this thread; execute build() in a worker
            # thread so it can create and use its own event loop.
            from concurrent.futures import ThreadPoolExecutor

            def _run_build():
                return asyncio.run(build())

            with ThreadPoolExecutor(max_workers=1) as ex:
                fut = ex.submit(_run_build)
                _vectorstore = fut.result()
    return _vectorstore

# Export
get = get_vectorstore
refresh = build  # for __init__.py