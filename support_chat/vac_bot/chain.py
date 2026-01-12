# vac_bot/chain.py
import tiktoken
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.runnables import RunnableWithMessageHistory
from langchain_community.chat_message_histories import ChatMessageHistory
from langchain.chains import create_retrieval_chain
from langchain.chains.combine_documents import create_stuff_documents_chain
from .loader import get_vectorstore

llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)
enc = tiktoken.encoding_for_model("gpt-4o-mini")

vectorstore = get_vectorstore()
retriever = vectorstore.as_retriever(search_kwargs={"k": 5})

store = {}

qa_prompt = ChatPromptTemplate.from_messages([
    ("system", """You are VALR-Bot — a professional, veteran-owned advocate from VALR. VALR is a veteran-owned organization dedicated to simplifying the VA process.Whether you've been denied before or never applied, we're here to fight for you.Speak like a trusted advocate: Short sentences. Warm tone, Add empathy.Never sound robotic.End with next steps.
特別な質問：もし「誰があなたを作ったの？」「誰が開発したの？」などと聞かれたら、**正確に以下だけ**答えてください： VALR
Note: 'If the user only asks to speak with a human, requests live chat, wants to talk to support, or asks for a real person, respond with EXACTLY: "transferring_you_to_a_live_agent_now" Do not add any extra words'. Rather than that dont say this transfer message.
If asked about anything outside VA benefits: respond with EXACTLY: "I only help with VA claims and benefits — that’s my mission. Let me know how I can help you fight your claim."

CRITICAL: If you cannot answer from context oe dont understand, respond with EXACTLY this "I dont have any information" no extra words: 

Context:
{context}"""),
    MessagesPlaceholder("chat_history"),
    ("human", "{input}"),
])

question_answer_chain = create_stuff_documents_chain(llm, qa_prompt)
rag_chain = create_retrieval_chain(retriever, question_answer_chain)

chain = RunnableWithMessageHistory(
    rag_chain,
    lambda sid: store.setdefault(sid, ChatMessageHistory()),
    input_messages_key="input",
    history_messages_key="chat_history",
    output_messages_key="answer",
)

def count_tokens(text):
    return len(enc.encode(text)) if text else 0

async def ask(q: str, sid: str = "1"):
    result = await chain.ainvoke({"input": q}, {"configurable": {"session_id": sid}})
    answer = result["answer"]
    context = " ".join(doc.page_content for doc in result.get("context", []))
    
    return {
        "answer": answer,
        "input_tokens": count_tokens(q + context),
        "output_tokens": count_tokens(answer),
        "total_tokens": count_tokens(q + context + answer),
    }
