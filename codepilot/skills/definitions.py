from codepilot.skills.base import Skill

# Define Bug Fix Skill
bug_fix_skill = Skill(
    name="bug_fix_skill",
    instructions=(
        "You are tasked with fixing a bug in the repository. First, write a failing "
        "test that reproduces the bug. If a test already exists, run it to verify "
        "the failure. Then, locate the bug in the source files, implement a fix, "
        "and run the test suite to ensure the test passes and no other tests are broken."
    ),
    workflow_steps=["reproduce", "localize", "fix", "verify"],
    example_prompts=[
        "Reproduce the null pointer exception in user service",
        "Write a failing test case for duplicate entry bug in DB wrapper",
    ],
    forbidden_actions=[
        "Do not implement a fix without first creating or running a reproducing test case",
        "Do not modify files outside of the relevant bug context",
    ]
)

# Define Feature Addition Skill
feature_addition_skill = Skill(
    name="feature_addition_skill",
    instructions=(
        "You are tasked with adding a new feature. Before writing code, look at "
        "existing features and patterns in the codebase to maintain design "
        "consistency. Design the interface, implement the change, write tests for "
        "the new functionality, and document the changes."
    ),
    workflow_steps=["explore_pattern", "design", "implement", "test", "document"],
    example_prompts=[
        "Add email notification support when a task finishes",
        "Implement a new query parameter filter to the search endpoint",
    ],
    forbidden_actions=[
        "Do not add third-party dependencies without checking approved versions",
        "Do not bypass existing design conventions or architectural boundaries",
    ]
)

# Define Dependency Update Skill
dependency_update_skill = Skill(
    name="dependency_update_skill",
    instructions=(
        "You are tasked with updating a dependency. Check the changelog for any breaking "
        "changes between the current and targeted versions. Update the package lockfile "
        "or configuration, then run the full test suite to make sure nothing is broken."
    ),
    workflow_steps=["check_changelog", "update", "resolve_conflicts", "test_all"],
    example_prompts=[
        "Upgrade requests package to version 2.34.2",
        "Update the package.json dependencies and resolve security alerts",
    ],
    forbidden_actions=[
        "Do not perform network installations of unapproved packages",
        "Do not skip running the test suite after upgrading a dependency",
    ]
)

# Define Documentation Skill
documentation_skill = Skill(
    name="documentation_skill",
    instructions=(
        "You are tasked with writing or updating documentation. Read the existing "
        "documentation to match the style, tone, and format. Include clear code examples "
        "and update the README or API index if public interfaces change."
    ),
    workflow_steps=["read_existing", "draft", "review_accuracy", "update_index"],
    example_prompts=[
        "Write API usage documentation for the new authentication flow",
        "Update README with setup and configuration variables",
    ],
    forbidden_actions=[
        "Do not write unverified code examples in documentation",
        "Do not modify source code files when performing a documentation-only task",
    ]
)

_SKILLS = {
    "bug_fix_skill": bug_fix_skill,
    "feature_addition_skill": feature_addition_skill,
    "dependency_update_skill": dependency_update_skill,
    "documentation_skill": documentation_skill
}

def load(skill_name: str) -> Skill:
    """Load a skill by its name. Falls back to a default skill if not found."""
    if skill_name in _SKILLS:
        return _SKILLS[skill_name]
    # Fallback/default skill
    return Skill(
        name=skill_name,
        instructions="Complete the requested coding or configuration task.",
        workflow_steps=["plan", "execute", "verify"],
        example_prompts=[],
        forbidden_actions=[]
    )
