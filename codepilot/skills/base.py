from dataclasses import dataclass, field
from typing import List, Dict, Any

@dataclass
class Skill:
    name: str
    instructions: str
    workflow_steps: List[str]
    example_prompts: List[str]
    forbidden_actions: List[str]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "instructions": self.instructions,
            "workflow_steps": self.workflow_steps,
            "example_prompts": self.example_prompts,
            "forbidden_actions": self.forbidden_actions,
        }
