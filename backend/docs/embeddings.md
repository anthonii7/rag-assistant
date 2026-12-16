# Embeddings and Vector Similarity

## What an Embedding Is

An embedding is a list of numbers that represents the meaning of a piece of text. A model like all-MiniLM-L6-v2 turns any sentence into a vector of 384 numbers. Texts with similar meaning end up with similar vectors, even if they do not share any words. For example, "How do I log in?" and "user authentication" land close together, while "chocolate cake recipe" lands far away.

## Keyword Search vs Semantic Search

Keyword search only finds documents that contain the exact words in the query. If the document says "automobile" and you search for "car", keyword search misses it. Semantic search compares meanings using embeddings, so it can find relevant text that uses different words. The tradeoff is that semantic search can also return results that are related but not exactly what you wanted.

## Cosine Similarity

Cosine similarity measures the angle between two vectors. A score close to 1 means they point in the same direction and have very similar meaning. A score near 0 means they are unrelated. For sentence embeddings, scores above about 0.6 are usually strong matches and scores below about 0.3 are usually unrelated, but the right cutoff depends on the model and the data.

## Distance

Vector databases often return distance instead of similarity. With cosine distance, distance equals one minus similarity, so lower distance means a better match. It is easy to mix these up, so it helps to convert distance back to similarity before showing it to users.

## Similarity Thresholds

A threshold is the minimum score a result needs to be shown. A low threshold returns more results, which improves recall but lets in more irrelevant ones. A high threshold returns fewer, more confident results, which improves precision but can miss useful documents. Testing a few thresholds against real queries is the best way to choose one.

## Using sentence-transformers

The sentence-transformers library loads the model with `SentenceTransformer("all-MiniLM-L6-v2")`. Calling `model.encode` on a string returns one vector, and calling it on a list returns one vector per item. The first time it runs, it downloads the model, which is around 90 MB. After that it loads from the local cache. `util.cos_sim` compares one vector against many and returns all the scores at once.

## Limits of Embeddings

Embedding models have a maximum input length, and text past that limit is cut off. They also struggle with exact facts like specific numbers, names, or code, where keyword search can do better. Many real systems combine both approaches.
