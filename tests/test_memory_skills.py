import unittest
import os
import shutil
import tempfile
from codepilot.skills.definitions import load as load_skill
from codepilot.memory.episodic import EpisodicMemory
from codepilot.memory.working import WorkingMemory

class TestMemorySkills(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp()
        self.session_path = os.path.join(self.test_dir, "sessions.json")

    def tearDown(self):
        shutil.rmtree(self.test_dir)

    def test_skills_loader(self):
        # Load valid skill
        bug_fix = load_skill("bug_fix_skill")
        self.assertEqual(bug_fix.name, "bug_fix_skill")
        self.assertIn("reproduce", bug_fix.workflow_steps)

        # Load fallback skill
        unknown = load_skill("non_existent_skill")
        self.assertEqual(unknown.name, "non_existent_skill")

    def test_episodic_memory(self):
        # Initialize and track a failed task
        memory = EpisodicMemory(persistence_path=self.session_path)
        memory.track_task("42", "bug_fix", ["calculator.py"], "FAILED", 1.5)
        memory.save_session_summary()

        # Load and retrieve recent failed issues
        recent_failed = memory.get_recent_failed_issues()
        self.assertIn("42", recent_failed)

    def test_working_memory(self):
        wm = WorkingMemory()
        self.assertEqual(wm.state, "TRIAGED")
        
        wm.set_state("EXPLORING")
        self.assertEqual(wm.state, "EXPLORING")
        
        wm.increment_retry()
        self.assertEqual(wm.retry_count, 1)
        
        wm.clear()
        self.assertEqual(wm.state, "TRIAGED")
        self.assertEqual(wm.retry_count, 0)

if __name__ == "__main__":
    unittest.main()
