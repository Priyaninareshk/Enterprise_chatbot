import os

from services.gemini_client import GeminiRAGChain


def load_chatbot(role):
    from langchain_community.embeddings import HuggingFaceEmbeddings

    model_name = "sentence-transformers/all-MiniLM-L6-v2"
    try:
        embeddings = HuggingFaceEmbeddings(
            model_name=model_name,
            model_kwargs={"local_files_only": True},
        )
    except Exception:
        embeddings = HuggingFaceEmbeddings(model_name=model_name)

    vector_provider = os.getenv("VECTOR_DB_PROVIDER", "faiss").strip().lower()
    if vector_provider == "pinecone":
        from pinecone import Pinecone
        from langchain_pinecone import PineconeVectorStore

        api_key = os.getenv("PINECONE_API_KEY", "").strip()
        index_name = os.getenv("PINECONE_INDEX_NAME", "enterprise-chatbot")
        if not api_key:
            raise ValueError("PINECONE_API_KEY is required when VECTOR_DB_PROVIDER=pinecone")
        pc = Pinecone(api_key=api_key)
        index = pc.Index(index_name)
        vectorstore = PineconeVectorStore(index=index, embedding=embeddings)
    else:
        from langchain_community.vectorstores import FAISS

        vectorstore = FAISS.load_local(
            "vectorstore/faiss_index",
            embeddings,
            allow_dangerous_deserialization=True
        )

    retriever = vectorstore.as_retriever(
        search_kwargs={
            "k": 3,
            "filter": {
                "department": role
            }
        }
    )

    provider = os.getenv("LLM_PROVIDER", "ollama").strip().lower()

    if provider == "gemini":
        model_name = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
        return GeminiRAGChain(retriever=retriever, model=model_name)

    from langchain_classic.chains import RetrievalQA
    from langchain_ollama import OllamaLLM

    llm = OllamaLLM(model=os.getenv("OLLAMA_MODEL", "tinyllama"))
    return RetrievalQA.from_chain_type(
        llm=llm,
        retriever=retriever,
        return_source_documents=True
    )
