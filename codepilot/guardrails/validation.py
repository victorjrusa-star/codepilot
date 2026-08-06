import os
import re
from typing import Tuple

# Forbidden terms in system commands
FORBIDDEN_COMMAND_PATTERNS = [
    r"\brm\s+-rf\b",
    r"\bcurl\b",
    r"\bwget\b",
    r"\bpip\s+install\b"
]

# Sensitive file patterns that must not be edited
FORBIDDEN_FILE_PATTERNS = [
    r"\.env$",
    r"\.secret$",
    r"\.pem$",
    r"\.key$",
    r"credentials"
]

def validate_command(cmd: str, sandbox_dir: str) -> Tuple[bool, str]:
    """
    Validate a system command against guardrails.
    Returns (is_safe, error_message).
    """
    # 1. Check for blocked command patterns
    for pattern in FORBIDDEN_COMMAND_PATTERNS:
        if re.search(pattern, cmd):
            return False, f"Command contains forbidden pattern: '{pattern}'"

    # 2. Check for commands targeting paths outside sandbox
    # Simple check for absolute paths outside the sandbox directory
    # Note: We need to ensure sandbox_dir has a trailing slash for safety.
    safe_sandbox = os.path.abspath(sandbox_dir)
    if not safe_sandbox.endswith(os.path.sep):
        safe_sandbox += os.path.sep

    # Regex to find absolute paths in the command (starts with / and preceded by space/quotes/start of string)
    paths = re.findall(r'(?:\s|^|[\'"])(/[^\s\'"]*)', cmd)
    for path in paths:
        try:
            resolved_path = os.path.abspath(path)
            # If path exists or looks like an absolute path, verify it is inside the sandbox
            if resolved_path.startswith("/") and not resolved_path.startswith(safe_sandbox):
                # Allow standard system bins like /bin, /usr/bin for execution
                if resolved_path.startswith(("/bin/", "/usr/bin/", "/sbin/", "/usr/sbin/")):
                    continue
                return False, f"Command references path outside sandbox: {path}"
        except Exception:
            pass

    return True, ""

def validate_file_path(file_path: str, sandbox_dir: str) -> Tuple[bool, str]:
    """
    Validate a file path to prevent directory traversal and access to sensitive files.
    Returns (is_safe, error_message).
    """
    # Ensure path doesn't contain forbidden file extension or name patterns
    basename = os.path.basename(file_path)
    for pattern in FORBIDDEN_FILE_PATTERNS:
        if re.search(pattern, basename, re.IGNORECASE):
            return False, f"Access to sensitive file pattern blocked: '{pattern}'"

    # Resolve paths fully to verify directory boundary
    try:
        safe_sandbox = os.path.abspath(sandbox_dir)
        if not safe_sandbox.endswith(os.path.sep):
            safe_sandbox += os.path.sep

        # Treat relative path as relative to sandbox_dir
        if not os.path.isabs(file_path):
            resolved_path = os.path.abspath(os.path.join(sandbox_dir, file_path))
        else:
            resolved_path = os.path.abspath(file_path)

        # Enforce boundary check with trailing slash
        if not (resolved_path + os.path.sep).startswith(safe_sandbox):
            return False, f"Path traversal detected: path '{file_path}' resolves outside the sandbox '{sandbox_dir}'"
    except Exception as e:
        return False, f"Failed to validate path: {str(e)}"

    return True, ""
