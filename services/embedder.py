import os
import uuid


def create_vector_store(chunks):
    from langchain_community.embeddings import HuggingFaceEmbeddings


    # Add unique IDs to every chunk
    for chunk in chunks:
        chunk.id = str(uuid.uuid4())

    embeddings = HuggingFaceEmbeddings(
        model_name="sentence-transformers/all-MiniLM-L6-v2"
    )

    provider = os.getenv("VECTOR_DB_PROVIDER", "faiss").strip().lower()
    if provider == "pinecone":
        from pinecone import Pinecone, ServerlessSpec
        from langchain_pinecone import PineconeVectorStore

        api_key = os.getenv("PINECONE_API_KEY", "").strip()
        index_name = os.getenv("PINECONE_INDEX_NAME", "enterprise-chatbot")
        cloud = os.getenv("PINECONE_CLOUD", "aws")
        region = os.getenv("PINECONE_REGION", "us-east-1")
        if not api_key:
            raise ValueError("PINECONE_API_KEY is required when VECTOR_DB_PROVIDER=pinecone")

        pc = Pinecone(api_key=api_key)
        existing_indexes = [item["name"] for item in pc.list_indexes()]
        if index_name not in existing_indexes:
            pc.create_index(
                name=index_name,
                dimension=384,
                metric="cosine",
                spec=ServerlessSpec(cloud=cloud, region=region),
            )

        index = pc.Index(index_name)
        vectorstore = PineconeVectorStore(index=index, embedding=embeddings)
        vectorstore.add_documents(chunks)
        return vectorstore

    from langchain_community.vectorstores import FAISS

    vectorstore = FAISS.from_documents(chunks, embeddings)
    vectorstore.save_local("vectorstore/faiss_index")
    return vectorstore
