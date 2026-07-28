import os
import shutil
import subprocess
import tempfile
from typing import List, Dict, Any, Tuple, Optional
from dataclasses import dataclass
from langchain_core.tools import tool, BaseTool
from langchain_core.messages import ToolMessage
from langgraph.types import Command
from langchain_core.runnables import RunnableConfig

from codepilot.guardrails.validation import validate_command, validate_file_path

@dataclass
class Permission:
    path: str
    access: str  # "read_write" or "read_only"

class CoderAgent:
    """
    CoderAgent manages sandboxed execution and the edit-verify loop.
    It syncs the DeepAgents virtual filesystem to a local sandboxed directory
    before executing commands, and syncs modifications back.
    """
    def __init__(self, repo_path: str, sandbox_path: Optional[str] = None):
        self.repo_path = os.path.abspath(repo_path)
        if not sandbox_path:
            self.sandbox_path = os.path.join(self.repo_path, "sandbox")
        else:
            self.sandbox_path = os.path.abspath(sandbox_path)
        
        # Configure filesystem permissions declaratively
        self.permissions = [
            Permission(path="/sandbox/", access="read_write"),
            Permission(path="/", access="read_only"),
        ]
        
        # Prepare sandbox directory
        self.reset_sandbox()

    def reset_sandbox(self):
        """Prepare/clean the sandbox directory with a fresh copy of the repo."""
        if os.path.exists(self.sandbox_path):
            try:
                shutil.rmtree(self.sandbox_path)
            except Exception:
                pass
        os.makedirs(self.sandbox_path, exist_ok=True)
        
        # Copy repository files (excluding venv, .git, and sandbox itself)
        ignored_names = {".git", "venv", ".venv", "__pycache__", "sandbox", "chromadb_store"}
        for item in os.listdir(self.repo_path):
            if item in ignored_names:
                continue
            src = os.path.join(self.repo_path, item)
            dst = os.path.join(self.sandbox_path, item)
            try:
                if os.path.isdir(src):
                    shutil.copytree(src, dst)
                else:
                    shutil.copy2(src, dst)
            except Exception as e:
                print(f"[CoderAgent] Sandbox copy failed for {item}: {e}")

    def sync_virtual_to_sandbox(self, virtual_files: Dict[str, str]):
        """Write all virtual files from agent state to the physical sandbox disk."""
        for rel_path, content in virtual_files.items():
            # Validate path first (prevent directory traversal)
            is_safe, err = validate_file_path(rel_path, self.sandbox_path)
            if not is_safe:
                print(f"[CoderAgent] Blocked writing to sandbox: {err}")
                continue
                
            abs_path = os.path.abspath(os.path.join(self.sandbox_path, rel_path))
            os.makedirs(os.path.dirname(abs_path), exist_ok=True)
            try:
                with open(abs_path, "w") as f:
                    f.write(content)
            except Exception as e:
                print(f"[CoderAgent] Sync to sandbox failed for {rel_path}: {e}")

    def sync_sandbox_to_virtual(self, virtual_files: Dict[str, str]):
        """Read modified files from the sandbox disk back into the virtual files state."""
        for root, _, files in os.walk(self.sandbox_path):
            for file in files:
                abs_path = os.path.join(root, file)
                rel_path = os.path.relpath(abs_path, self.sandbox_path)
                
                # Verify read path is safe
                is_safe, _ = validate_file_path(rel_path, self.sandbox_path)
                if not is_safe:
                    continue
                
                try:
                    with open(abs_path, "r", errors="ignore") as f:
                        content = f.read()
                    
                    # Update if changed
                    if rel_path not in virtual_files or virtual_files[rel_path] != content:
                        virtual_files[rel_path] = content
                except Exception:
                    pass

    def get_execute_tool(self) -> BaseTool:
        """Create the execution tool with access to sandbox and guardrails."""
        
        @tool(name="execute")
        def execute(command: str, config: RunnableConfig) -> str:
            """
            Execute a shell command in the sandbox environment.
            Use this tool to run tests (e.g. `pytest`, `npm test`) or run code.
            """
            # 1. Validate guardrails
            is_safe, err = validate_command(command, self.sandbox_path)
            if not is_safe:
                return f"Guardrail Error: {err}. Command execution blocked."

            # 2. Get current state to sync virtual files to sandbox disk
            # LangGraph allows accessing state in tool via config
            # But since state may not be directly in config under simple runs, we can handle it.
            state = config.get("configurable", {}).get("state", {})
            virtual_files = state.get("files", {})
            
            # Sync virtual -> sandbox disk
            self.sync_virtual_to_sandbox(virtual_files)

            # 3. Execute in the sandbox directory
            try:
                # Run command in sandbox
                result = subprocess.run(
                    command,
                    shell=True,
                    cwd=self.sandbox_path,
                    capture_output=True,
                    text=True,
                    timeout=30  # Prevent infinite loops in tests
                )
                
                output = f"STDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"
                if result.returncode != 0:
                    output += f"\nCommand failed with exit code: {result.returncode}"
                
                # Sync sandbox disk -> virtual
                self.sync_sandbox_to_virtual(virtual_files)
                
                return output
            except subprocess.TimeoutExpired:
                return "Error: Command timed out after 30 seconds."
            except Exception as e:
                return f"Error executing command: {str(e)}"
                
        return execute

    def generate_unified_diff(self, original_files: Dict[str, str], current_files: Dict[str, str]) -> str:
        """Generate a unified diff representation of modifications."""
        import difflib
        diff_lines = []
        
        # Compare all files
        all_keys = set(original_files.keys()).union(set(current_files.keys()))
        for key in sorted(all_keys):
            orig = original_files.get(key, "").splitlines(keepends=True)
            curr = current_files.get(key, "").splitlines(keepends=True)
            
            diff = difflib.unified_diff(orig, curr, fromfile=f"a/{key}", tofile=f"b/{key}")
            diff_lines.extend(diff)
            
        return "".join(diff_lines)
