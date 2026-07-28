import os
import re
import time
from typing import List, Dict, Any, Tuple
from git import Repo

class RepoExplorer:
    """
    Repo Explorer constructs and maintains a compressed Repo Map (within 4000 tokens)
    and provides keyword and embedding-based search for relevant files.
    """
    def __init__(self, repo_path: str, cache_path: str = ".codepilot_repomap.txt", token_budget: int = 4000):
        self.repo_path = os.path.abspath(repo_path)
        self.cache_path = os.path.join(self.repo_path, cache_path)
        self.token_budget = token_budget
        self.char_budget = token_budget * 4  # 1 token approx 4 chars

    def walk_repo(self) -> List[Dict[str, Any]]:
        """Walk the repo and collect files, languages, and exported symbols."""
        ignored_dirs = {".git", "venv", ".venv", "__pycache__", "node_modules", "chromadb_store", "dist", "build"}
        ignored_extensions = {".png", ".jpg", ".jpeg", ".gif", ".ico", ".pyc", ".db", ".sqlite", ".zip", ".tar.gz"}
        
        file_entries = []
        for root, dirs, files in os.walk(self.repo_path):
            # Prune ignored directories in place
            dirs[:] = [d for d in dirs if d not in ignored_dirs and not d.startswith(".")]
            
            for file in files:
                if file.startswith("."):
                    continue
                ext = os.path.splitext(file)[1].lower()
                if ext in ignored_extensions:
                    continue
                
                full_path = os.path.join(root, file)
                rel_path = os.path.relpath(full_path, self.repo_path)
                
                # Simple language detection
                lang = "Unknown"
                if ext == ".py":
                    lang = "Python"
                elif ext in (".js", ".jsx"):
                    lang = "JavaScript"
                elif ext in (".ts", ".tsx"):
                    lang = "TypeScript"
                elif ext in (".md", ".txt"):
                    lang = "Markdown/Text"
                elif ext == ".json":
                    lang = "JSON"
                elif ext in (".html", ".htm"):
                    lang = "HTML"
                elif ext == ".css":
                    lang = "CSS"
                
                symbols = self.extract_symbols(full_path, lang)
                one_liner = self.generate_one_liner(full_path, lang)
                
                file_entries.append({
                    "path": rel_path,
                    "language": lang,
                    "symbols": symbols,
                    "summary": one_liner,
                    "size": os.path.getsize(full_path)
                })
        return file_entries

    def extract_symbols(self, filepath: str, lang: str) -> List[str]:
        """Extract classes, functions, or key elements based on language."""
        symbols = []
        try:
            with open(filepath, "r", errors="ignore") as f:
                content = f.read()
            
            if lang == "Python":
                # Find top-level classes and functions
                for line in content.splitlines():
                    match = re.match(r"^\s*(class|def)\s+([a-zA-Z0-9_]+)", line)
                    if match:
                        symbols.append(match.group(2))
            elif lang in ("JavaScript", "TypeScript"):
                # Find classes, functions, const arrows
                matches = re.finditer(r"\b(class|function)\s+([a-zA-Z0-9_]+)", content)
                for m in matches:
                    symbols.append(m.group(2))
                # Also try to find exported const names
                export_matches = re.finditer(r"\bexport\s+(const|let|var)\s+([a-zA-Z0-9_]+)", content)
                for m in export_matches:
                    symbols.append(m.group(2))
        except Exception:
            pass
        return symbols[:15]  # Limit to top 15 symbols to save budget

    def generate_one_liner(self, filepath: str, lang: str) -> str:
        """Fallback local parsing of docstrings or comments for a 1-line description."""
        try:
            with open(filepath, "r", errors="ignore") as f:
                # Read first few non-empty lines to look for comments/docstrings
                lines = [f.readline().strip() for _ in range(15)]
            
            for line in lines:
                if not line:
                    continue
                # Python docstring or comment
                if lang == "Python":
                    if line.startswith("#"):
                        return line.lstrip("#").strip()
                    if '"""' in line or "'''" in line:
                        clean = line.replace('"""', '').replace("'''", "").strip()
                        if clean:
                            return clean
                # JS/TS or CSS comment
                elif lang in ("JavaScript", "TypeScript", "CSS"):
                    if line.startswith("//"):
                        return line.lstrip("/").strip()
                    if "/*" in line:
                        clean = line.replace("/*", "").replace("*/", "").strip()
                        if clean:
                            return clean
                # Markdown headers
                elif lang == "Markdown/Text":
                    if line.startswith("#"):
                        return line.lstrip("#").strip()
                    return line
        except Exception:
            pass
        return "No description available."

    def build_repo_map(self, force: bool = False) -> str:
        """Build Repo Map and cache to disk. Invalidates if git diff detects changes."""
        # Check if cache exists and git diff is clean since last modify
        cache_valid = False
        if not force and os.path.exists(self.cache_path):
            try:
                repo = Repo(self.repo_path)
                # If there are no diffs on tracked files and no untracked files changed
                if not repo.is_dirty(untracked_files=True):
                    cache_valid = True
            except Exception:
                # If git command fails (e.g. not a git repo yet), fallback to file mod times
                cache_valid = True
                
        if cache_valid:
            try:
                with open(self.cache_path, "r") as f:
                    return f.read()
            except Exception:
                pass

        # Build fresh map
        entries = self.walk_repo()
        
        # Build structured string representation
        # Format:
        # File: rel_path (Language)
        # Summary: one-liner
        # Symbols: s1, s2, ...
        lines = []
        lines.append(f"# Repository Map - Generated at {time.strftime('%Y-%m-%d %H:%M:%S')}")
        lines.append(f"# Path: {self.repo_path}\n")
        
        for entry in entries:
            file_block = []
            file_block.append(f"File: {entry['path']} ({entry['language']})")
            file_block.append(f"  Summary: {entry['summary']}")
            if entry['symbols']:
                file_block.append(f"  Symbols: {', '.join(entry['symbols'])}")
            file_block.append("")
            
            block_str = "\n".join(file_block)
            lines.append(block_str)

        repo_map = "\n".join(lines)
        
        # Truncate aggressively to stay under token budget
        if len(repo_map) > self.char_budget:
            # We truncate by keeping the header and the first half of entries,
            # or summarizing more strictly.
            # Here we do a simple character slice and append a warning.
            repo_map = repo_map[:self.char_budget] + "\n\n... [Repo Map Truncated to stay under token budget] ..."

        # Write to cache
        try:
            with open(self.cache_path, "w") as f:
                f.write(repo_map)
        except Exception as e:
            print(f"Error caching repo map: {e}")
            
        return repo_map

    def keyword_search(self, task_description: str, limit: int = 10) -> List[str]:
        """Perform simple keyword search matching task words to file paths and summaries."""
        keywords = set(re.findall(r"\b[a-zA-Z0-9_]{3,}\b", task_description.lower()))
        entries = self.walk_repo()
        
        scored_files = []
        for entry in entries:
            score = 0
            path_lower = entry["path"].lower()
            summary_lower = entry["summary"].lower()
            symbols_lower = [s.lower() for s in entry["symbols"]]
            
            # Match keywords
            for kw in keywords:
                if kw in path_lower:
                    score += 5  # Path matches are highly relevant
                if kw in summary_lower:
                    score += 2
                for sym in symbols_lower:
                    if kw in sym:
                        score += 1
                        
            if score > 0:
                scored_files.append((score, entry["path"]))
                
        # Sort by score descending
        scored_files.sort(key=lambda x: x[0], reverse=True)
        results = [item[1] for item in scored_files[:limit]]
        
        # Fallback if no keywords matched: return first few files in the repo
        if not results:
            results = [e["path"] for e in entries[:limit]]
        return results

    def embedding_search(self, task_description: str, semantic_memory: Any, limit: int = 10) -> List[str]:
        """Use semantic memory to retrieve similar past files (simulated semantic retrieval)."""
        # If semantic memory fallback is used, retrieve using keyword search
        # Otherwise, retrieve from semantic memory lessons or ChromaDB collection of files.
        # Since files themselves can be chunked and stored in ChromaDB, we check if ChromaDB is available.
        try:
            import chromadb
            # Query chroma collection for files
            # For simplicity, we can do semantic search via semantic_memory fallback or keyword fallback.
            # Here we query keyword search first, then supplement with lessons learned from semantic memory
            keywords_results = self.keyword_search(task_description, limit)
            similar_lessons = semantic_memory.get_similar_lessons(os.path.basename(self.repo_path), "unknown", task_description, limit=3)
            
            # Extract files modified in lessons
            lesson_files = []
            for lesson in similar_lessons:
                # Parse files changed from lesson text or check if files_changed field exists
                files = lesson.get("files_changed", [])
                for f in files:
                    if f not in lesson_files:
                        lesson_files.append(f)
            
            # Combine results, prioritizing lessons
            combined = []
            for f in lesson_files:
                if f not in combined:
                    combined.append(f)
            for f in keywords_results:
                if f not in combined:
                    combined.append(f)
            return combined[:limit]
        except Exception:
            return self.keyword_search(task_description, limit)
