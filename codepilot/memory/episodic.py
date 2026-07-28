import json
import os
import time
from typing import List, Dict, Any

class EpisodicMemory:
    """
    Episodic Memory tracks tasks attempted in the current session.
    It persists session summaries to disk to allow the Orchestrator to read
    the last 3 session summaries at startup.
    """
    def __init__(self, persistence_path: str = ".codepilot_sessions.json"):
        self.persistence_path = persistence_path
        self.current_session_tasks: List[Dict[str, Any]] = []
        self.session_start_time = time.time()

    def track_task(self, issue_id: str, task_type: str, files_modified: List[str], outcome: str, duration: float):
        """Track a task attempted in the current session."""
        self.current_session_tasks.append({
            "issue_id": issue_id,
            "task_type": task_type,
            "files_modified": files_modified,
            "outcome": outcome,
            "duration": duration,
            "timestamp": time.time()
        })

    def save_session_summary(self):
        """At session end, save a structured summary of the session."""
        summary = {
            "session_id": int(self.session_start_time),
            "start_time": self.session_start_time,
            "end_time": time.time(),
            "tasks_attempted": self.current_session_tasks,
            "total_tasks": len(self.current_session_tasks),
            "successful_tasks": len([t for t in self.current_session_tasks if t["outcome"] == "SUCCESS"])
        }

        # Load existing sessions
        sessions = []
        if os.path.exists(self.persistence_path):
            try:
                with open(self.persistence_path, "r") as f:
                    sessions = json.load(f)
            except Exception:
                pass

        sessions.append(summary)
        # Keep only the last 10 sessions to prevent infinite growth
        sessions = sessions[-10:]

        try:
            with open(self.persistence_path, "w") as f:
                json.dump(sessions, f, indent=2)
        except Exception as e:
            print(f"Error saving session summary: {e}")

    def get_recent_failed_issues(self, limit: int = 3) -> List[str]:
        """Read recent session summaries to get recently failed issue IDs."""
        if not os.path.exists(self.persistence_path):
            return []

        try:
            with open(self.persistence_path, "r") as f:
                sessions = json.load(f)
        except Exception:
            return []

        failed_issues = []
        # Traverse sessions in reverse order (newest first)
        for session in reversed(sessions):
            tasks = session.get("tasks_attempted", [])
            for task in reversed(tasks):
                if task.get("outcome") == "FAILED":
                    issue_id = task.get("issue_id")
                    if issue_id and issue_id not in failed_issues:
                        failed_issues.append(issue_id)
                        if len(failed_issues) >= limit:
                            return failed_issues
        return failed_issues
