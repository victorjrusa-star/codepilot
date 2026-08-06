import unittest
import os
from codepilot.guardrails.validation import validate_command, validate_file_path

class TestGuardrails(unittest.TestCase):
    def setUp(self):
        self.sandbox_dir = "/tmp/sandbox"
        os.makedirs(self.sandbox_dir, exist_ok=True)

    def test_safe_command(self):
        # Command without any blacklisted words or directory breakouts
        is_safe, err = validate_command("python3 main.py --help", self.sandbox_dir)
        self.assertTrue(is_safe)
        self.assertEqual(err, "")

        # Test command with safe relative path containing slash
        is_safe, err = validate_command("python3 utils/math_utils.py", self.sandbox_dir)
        self.assertTrue(is_safe)
        self.assertEqual(err, "")

    def test_unsafe_command_blacklisted(self):
        # Test blocking dangerous commands
        is_safe, err = validate_command("rm -rf /", self.sandbox_dir)
        self.assertFalse(is_safe)
        self.assertIn("forbidden pattern", err)

        is_safe, err = validate_command("curl http://example.com", self.sandbox_dir)
        self.assertFalse(is_safe)
        self.assertIn("forbidden pattern", err)

        is_safe, err = validate_command("pip install requests", self.sandbox_dir)
        self.assertFalse(is_safe)
        self.assertIn("forbidden pattern", err)

    def test_unsafe_command_path_breakout(self):
        # Test path targeting outside sandbox directory
        is_safe, err = validate_command("cat /Users/lioliron/.ssh/id_rsa", self.sandbox_dir)
        self.assertFalse(is_safe)
        self.assertIn("path outside sandbox", err)

        # Test root path breakout
        is_safe, err = validate_command("ls /", self.sandbox_dir)
        self.assertFalse(is_safe)
        self.assertIn("path outside sandbox", err)

    def test_safe_file_path(self):
        # Test valid local file paths
        is_safe, err = validate_file_path("calculator.py", self.sandbox_dir)
        self.assertTrue(is_safe)

        is_safe, err = validate_file_path("utils/math_utils.py", self.sandbox_dir)
        self.assertTrue(is_safe)

    def test_unsafe_file_path_traversal(self):
        # Test directory traversal attacks
        is_safe, err = validate_file_path("../sensitive.txt", self.sandbox_dir)
        self.assertFalse(is_safe)
        self.assertIn("Path traversal detected", err)

        is_safe, err = validate_file_path("utils/../../../etc/passwd", self.sandbox_dir)
        self.assertFalse(is_safe)
        self.assertIn("Path traversal detected", err)

    def test_unsafe_file_path_sensitive(self):
        # Test blocking access to files containing sensitive extensions/keywords
        is_safe, err = validate_file_path(".env", self.sandbox_dir)
        self.assertFalse(is_safe)
        self.assertIn("sensitive file pattern blocked", err)

        is_safe, err = validate_file_path("id_rsa.key", self.sandbox_dir)
        self.assertFalse(is_safe)
        self.assertIn("sensitive file pattern blocked", err)

if __name__ == "__main__":
    unittest.main()
