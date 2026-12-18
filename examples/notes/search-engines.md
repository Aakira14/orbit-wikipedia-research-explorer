# How Search Engines Work

A search engine helps people find relevant information inside a large collection of documents. Many traditional text search systems use an inverted index: a structure that maps each term to the documents that contain it.

The indexing pipeline commonly includes document discovery, text extraction, tokenization, normalization, term counting, and persistence. At query time, the engine tokenizes the query, retrieves candidate documents, calculates relevance scores, and returns the strongest matches.

TF-IDF stands for term frequency–inverse document frequency. Term frequency measures how often a word appears in one document. Inverse document frequency reduces the influence of words that appear in nearly every document. A cosine similarity calculation can compare weighted document and query vectors.

Search quality is more than an algorithm. Good systems also need predictable updates, useful snippets, filters, duplicate detection, error handling, and tests.
