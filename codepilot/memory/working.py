from typing import List, Dict, Any, Optional

class WorkingMemory:
    """
    Working Memory maintains task-scoped state: issue metadata, Repo Map,
    relevant files list, current diff, test results, and retry counts.
    """
    def __init__(self):
        self.issue_metadata: Dict[str, Any] = {}
        self.repo_map: Optional[str] = None
        self.relevant_files: List[str] = []
        self.current_diff: Optional[str] = None
        self.test_results: Dict[str, Any] = {}
        self.retry_count: int = 0
        self.state: str = "TRIAGED"

    def update_issue_metadata(self, metadata: Dict[str, Any]):
        self.issue_metadata = metadata

    def set_repo_map(self, repo_map: str):
        self.repo_map = repo_map

    def set_relevant_files(self, files: List[str]):
        self.relevant_files = files

    def set_diff(self, diff: str):
        self.current_diff = diff

    def set_test_results(self, results: Dict[str, Any]):
        self.test_results = results

    def increment_retry(self):
        self.retry_count += 1

    def set_state(self, state: str):
        self.state = state

    def clear(self):
        self.issue_metadata = {}
        self.repo_map = None
        self.relevant_files = []
        self.current_diff = None
        self.test_results = {}
        self.retry_count = 0
        self.state = "TRIAGED"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "issue_metadata": self.issue_metadata,
            "repo_map_length": len(self.repo_map) if self.repo_map else 0,
            "relevant_files": self.relevant_files,
            "has_diff": self.current_diff is not None,
            "test_results": self.test_results,
            "retry_count": self.retry_count,
            "state": self.state
        }
