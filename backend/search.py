import re
from functools import lru_cache

import numpy as np
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize

VOCABULARY = {
    r"\b(?:stepwells?|baolis?|baoris?|baodis?|vavs?|kuvos?|jhalras?)\b": "stepwell",
    r"\b(?:tanks?|reservoirs?|lakes?|hauz|water storage)\b": "reservoir",
    r"\b(?:renovat\w*|restor\w*|rebuild\w*|remodell?\w*|reconstruct\w*)\b": "restoration",
    r"\b(?:stair\w*|stepped|steps|landings?)\b": "stairs",
    r"\b(?:rainfall|rainwater|surface runoff|seasonal water)\b": "rainwater",
    r"\b(?:canals?|channels?|conveyance)\b": "channel",
    r"\b(?:drains?|drainage|sanitation)\b": "drainage",
    r"\b(?:rock.cut|rock hewn|hewn out of rock|excavated directly into hard rock)\b": "rockcut",
    r"\b(?:watering|irrigat\w*)\b": "irrigation",
}


def concepts(text):
    text = text.lower()
    for pattern, replacement in VOCABULARY.items():
        text = re.sub(pattern, replacement, text)
    return text


@lru_cache(maxsize=2)
def model(documents):
    vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), sublinear_tf=True)
    vectors = vectorizer.fit_transform([concepts(doc) for doc in documents])
    projection = TruncatedSVD(n_components=min(32, vectors.shape[0] - 1, vectors.shape[1] - 1), random_state=7)
    dense = normalize(projection.fit_transform(vectors))
    return vectorizer, vectors, projection, dense


def similarity(query, documents, keyword=False):
    if not documents:
        return []
    if keyword or len(documents) < 3:
        terms = set(re.findall(r"[a-z0-9]+", query.lower())) - set("a an is in of by the for on are which what who where was were do how".split())
        return [len(terms & set(re.findall(r"[a-z0-9]+", doc.lower()))) for doc in documents]
    vectorizer, vectors, projection, dense = model(tuple(documents))
    vector = vectorizer.transform([concepts(query)])
    exact = (vectors @ vector.T).toarray().ravel()
    latent = dense @ normalize(projection.transform(vector))[0]
    return np.where(exact > 0, 0.8 * exact + 0.2 * np.maximum(latent, 0), 0).tolist()

