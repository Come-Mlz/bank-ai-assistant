import numpy as np
import faiss
import streamlit as st

class KnowledgeManager:
    def __init__(self, documents, mistral_client):
        # We pass the client here so the class is self-contained
        self.client = mistral_client
        self.documents = documents
        self.index = None
        self._build_index()

    def _get_embedding(self, text):
        # Uses the client passed during initialization
        res = self.client.embeddings.create(model="mistral-embed", inputs=[text])
        return np.array(res.data[0].embedding).astype('float32')

    def _build_index(self):
        doc_texts = [f"TITRE: {d['title']}\n{d['content']}" for d in self.documents]

        # Vectorize everything at once
        embeddings_res = self.client.embeddings.create(model="mistral-embed", inputs=doc_texts)
        embeddings = np.array([e.embedding for e in embeddings_res.data]).astype('float32')

        self.index = faiss.IndexFlatL2(embeddings.shape[1])
        self.index.add(embeddings)

    def retrieve(self, query, k=1):
        query_vec = self._get_embedding(query).reshape(1, -1)
        distances, indices = self.index.search(query_vec, k)
        return [self.documents[i] for i in indices[0]]