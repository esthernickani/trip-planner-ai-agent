import requests
import streamlit as st
from bs4 import BeautifulSoup
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

HEADERS = {
    "User-Agent": "MyTripPlanner/1.0"
}

@st.cache_data(ttl=86400)
def fetch_wikivoyage_article(destination):
    url = "https://en.wikivoyage.org/w/api.php"

    params = {
        "action": "query",
        "prop": "extracts",
        "titles": destination,
        "explaintext": False,
        "format": "json"
    }

    response = requests.get(
        url,
        params=params,
        headers=HEADERS,
        timeout=20
    )

    response.raise_for_status()
    return response.json()

def clean_html(html):
    soup = BeautifulSoup(html, "html.parser")
    return soup.get_text(separator="\n")

def chunk_text(text, max_chars=900):
    paragraphs = text.split("\n")

    chunks = []
    current_chunk = ""

    for paragraph in paragraphs:

        if len(current_chunk) + len(paragraph) < max_chars:
            current_chunk += paragraph + "\n"

        else:
            chunks.append(current_chunk.strip())
            current_chunk = paragraph + "\n"
        
    if current_chunk:
        chunks.append(current_chunk.strip())
        
    return chunks

@st.cache_data(ttl=86400)
def build_index(chunks):

    vectorizer = TfidfVectorizer(stop_words="english")

    matrix = vectorizer.fit_transform(chunks)

    return vectorizer, matrix

def search_chunks(query, chunks, vectorizer, matrix, top_k=3):

    query_vector = vectorizer.transform([query])

    similarities = cosine_similarity(
        query_vector,
        matrix
    )[0]

    ranked_indices = similarities.argsort()[::-1][:top_k]

    results = []

    for idx in ranked_indices:

        results.append({
            "chunk_id": int(idx),
            "source": "Wikivoyage",
            "text": chunks[idx],
            "score": float(similarities[idx])
        })

    return results

def retrieve_guides(destination, query):
    data = fetch_wikivoyage_article(destination)
    
    pages = data["query"]["pages"]
    page = next(iter(pages.values()))

    html = page["extract"]
    text = clean_html(html)

    chunks = chunk_text(text)

    print(f"Number of chunks: {len(chunks)}")
    vectorizer, matrix = build_index(chunks)
    return search_chunks(
        query,
        chunks,
        vectorizer, 
        matrix
    )
