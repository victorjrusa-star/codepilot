import os
import json
from typing import List, Dict, Any

class SemanticMemory:
    """
    Semantic Memory stores lessons learned across sessions in ChromaDB.
    If ChromaDB is unavailable or API keys are missing, it falls back to
    a lightweight local file-based store with simple keyword similarity.
    """
    def __init__(self, db_path: str = "./chromadb_store"):
        self.db_path = db_path
        self.use_fallback = False
        self.fallback_file = os.path.join(db_path, "fallback_lessons.json")
        os.makedirs(db_path, exist_ok=True)
        
        try:
            import chromadb
            # Initialize chromadb locally (in-process, strictly bound to localhost/local files)
            # This satisfies TODO(security): binding only to 127.0.0.1 or local file database.
            self.client = chromadb.PersistentClient(path=self.db_path)
            self.collection = self.client.get_or_create_collection(
                name="codepilot_lessons",
                metadata={"hnsw:space": "cosine"}
            )
        except Exception as e:
            print(f"[SemanticMemory] ChromaDB init failed: {e}. Using local JSON fallback.")
            self.use_fallback = True
            if not os.path.exists(self.fallback_file):
                with open(self.fallback_file, "w") as f:
                    json.dump([], f)

    def add_lesson(self, repo: str, issue_type: str, issue_description: str, files_changed: List[str], approach: str):
        """Extract and store a lesson learned."""
        lesson_text = f"Repo: {repo}\nType: {issue_type}\nDescription: {issue_description}\nFiles Changed: {', '.join(files_changed)}\nApproach: {approach}"
        
        if self.use_fallback:
            try:
                lessons = []
                if os.path.exists(self.fallback_file):
                    with open(self.fallback_file, "r") as f:
                        lessons = json.load(f)
                lessons.append({
                    "repo": repo,
                    "issue_type": issue_type,
                    "lesson_text": lesson_text,
                    "files_changed": files_changed,
                    "approach": approach
                })
                with open(self.fallback_file, "w") as f:
                    json.dump(lessons, f, indent=2)
            except Exception as e:
                print(f"[SemanticMemory] Fallback add failed: {e}")
        else:
            try:
                # Add to ChromaDB collection
                doc_id = f"lesson_{repo.replace('/', '_')}_{issue_type}_{len(self.collection.get()['ids'])}"
                self.collection.add(
                    documents=[lesson_text],
                    metadatas=[{"repo": repo, "issue_type": issue_type}],
                    ids=[doc_id]
                )
            except Exception as e:
                print(f"[SemanticMemory] ChromaDB add failed: {e}. Trying fallback.")
                self.use_fallback = True
                self.add_lesson(repo, issue_type, issue_description, files_changed, approach)

    def get_similar_lessons(self, repo: str, issue_type: str, issue_description: str, limit: int = 3) -> List[Dict[str, Any]]:
        """Retrieve top-K most similar lessons."""
        query_text = f"Repo: {repo}\nType: {issue_type}\nDescription: {issue_description}"
        
        if self.use_fallback:
            try:
                if not os.path.exists(self.fallback_file):
                    return []
                with open(self.fallback_file, "r") as f:
                    lessons = json.load(f)
                
                # Simple keyword scoring based on intersection of words
                query_words = set(query_text.lower().split())
                scored_lessons = []
                for lesson in lessons:
                    lesson_words = set(lesson["lesson_text"].lower().split())
                    # Match score is intersection size
                    score = len(query_words.intersection(lesson_words))
                    # Boost score if repo or issue_type matches exactly
                    if lesson.get("repo") == repo:
                        score += 5
                    if lesson.get("issue_type") == issue_type:
                        score += 3
                    scored_lessons.append((score, lesson))
                
                # Sort descending by score
                scored_lessons.sort(key=lambda x: x[0], reverse=True)
                return [item[1] for item in scored_lessons[:limit]]
            except Exception as e:
                print(f"[SemanticMemory] Fallback retrieval failed: {e}")
                return []
        else:
            try:
                results = self.collection.query(
                    query_texts=[query_text],
                    n_results=limit,
                    where={"repo": repo}
                )
                lessons = []
                if results and "documents" in results and results["documents"]:
                    for doc, meta in zip(results["documents"][0], results["metadatas"][0]):
                        lessons.append({
                            "repo": meta.get("repo"),
                            "issue_type": meta.get("issue_type"),
                            "lesson_text": doc
                        })
                return lessons
            except Exception as e:
                print(f"[SemanticMemory] ChromaDB query failed: {e}. Trying fallback.")
                self.use_fallback = True
                return self.get_similar_lessons(repo, issue_type, issue_description, limit)
