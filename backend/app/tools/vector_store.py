import os

from app.core.cache import cache_get, cache_set, embedding_cache
from app.core.config import (DB_DIR, EMBEDDINGS_MODEL, MEMORY_COLLECTION_NAME,
                             PDF_PATH, RETRIEVER_TOP_K)
from langchain_chroma import Chroma
from langchain_huggingface import HuggingFaceEmbeddings


class CachedEmbeddings:
    """Wraps HuggingFaceEmbeddings, caching per-query vectors (deterministic, never change)"""

    def __init__(self, inner):
        self._inner = inner

    def embed_query(self, text):
        cached = cache_get(embedding_cache, text)
        if cached is not None:
            return cached
        vector = self._inner.embed_query(text)
        cache_set(embedding_cache, text, vector)
        return vector

    def embed_documents(self, texts):
        return self._inner.embed_documents(texts)


_embeddings_singleton = None


def get_embeddings():
    """Loading the SentenceTransformer model is expensive, do it once per process, not once per call"""
    global _embeddings_singleton
    if _embeddings_singleton is None:
        _embeddings_singleton = CachedEmbeddings(HuggingFaceEmbeddings(model_name=EMBEDDINGS_MODEL))
    return _embeddings_singleton


def create_new_vectorstore(embeddings, persist_directory):
    from app.tools.document_loader import (clean_documents, load_documents,
                                           split_documents)
    if not os.path.exists(PDF_PATH):
        return Chroma(embedding_function=embeddings, persist_directory=persist_directory)

    docs = load_documents(PDF_PATH)
    splits = clean_documents(split_documents(docs))

    os.makedirs(persist_directory, exist_ok=True)
    return Chroma.from_documents(
        documents=splits,
        embedding=embeddings,
        persist_directory=persist_directory
    )


def setup_vector_store():
    embeddings = get_embeddings()
    persist_directory = DB_DIR

    if os.path.exists(persist_directory) and os.listdir(persist_directory):
        try:
            return Chroma(
                persist_directory=persist_directory,
                embedding_function=embeddings
              )
        except Exception:
            return create_new_vectorstore(embeddings, persist_directory)
    else:
        return create_new_vectorstore(embeddings, persist_directory)


def get_retriever():
    vectorstore = setup_vector_store()
    return vectorstore.as_retriever(search_kwargs={"k": RETRIEVER_TOP_K})


def get_memory_store():
    """Separate Chroma collection in the same persist directory, reusing the same embeddings model"""
    return Chroma(
        collection_name=MEMORY_COLLECTION_NAME,
        persist_directory=DB_DIR,
        embedding_function=get_embeddings()
    )
