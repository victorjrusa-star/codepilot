# CodePilot ✈️ — Multi-Agent Terminal Coding Platform

CodePilot is a terminal-based, multi-agent AI coding workspace built using the `deepagents` framework, LangGraph, and Textual. It autonomously polls GitHub repositories for issues, plans tasks, runs edits inside a secure local sandbox, verifies changes against unit tests, and automatically opens structured pull requests — while incorporating a robust Human-in-the-Loop (HITL) gate system for critical actions.

---

## 📸 TUI Dashboard Interface

Here is a preview of the interactive Textual TUI interface:

![CodePilot TUI Dashboard Mockup](assets/codepilot_tui_mockup.png)

---

## 🏗️ Multi-Agent Architecture

CodePilot relies on a root **Orchestrator Agent** that manages task state and dynamically spawns specialized subagents to coordinate different parts of the developer lifecycle:

```
                  ┌─────────────────────────────────────────┐
                  │              TUI (Textual)              │
                  │   GitHub Issues | Active Task | Logs    │
                  └────────────────────┬────────────────────┘
                                       │
                                       ▼
                         ┌───────────────────────────┐
                         │    Orchestrator Agent     │  ← Root Agent
                         │  - Triages / Plans        │    (create_deep_agent)
                         │  - Manages State/Memory   │
                         └─────────────┬─────────────┘
        ┌──────────────────────────────┼──────────────────────────────┐
        ▼                              ▼                              ▼
┌──────────────┐               ┌──────────────┐               ┌──────────────┐
│Repo Explorer │               │ Coder Agent  │               │   PR Agent   │
│- Maps Files  │               │- surgical-fix│               │- Commits/PRs │
│- Sem. Search │               │- sandbox run │               │- checks base │
└──────────────┘               └───────┬──────┘               └──────────────┘
                                       │
                                       ▼
                               ┌──────────────┐
                               │  Test Agent  │
                               │- runs suite  │
                               │- reports err │
                               └──────────────┘
```

### Core Subagents & Responsibilities

1. **Orchestrator Agent**: Triages incoming tasks, maps them to one of 4 specialized workflow **Skills**, seeds context from **Semantic Memory**, and routes execution through the Orchestrator State Machine (`TRIAGED -> EXPLORING -> IMPLEMENTING -> TESTING -> PR_OPENED -> DONE`).
2. **Repo Explorer**: Reads repository structure and constructs a token-disciplined **Repo Map** (max 4000 tokens) using file summaries and exported symbols. Provides fast keyword and semantic embedding searches (via ChromaDB).
3. **Coder Agent**: Executes surgical code modifications (preferring diff edits to full file rewrites). Synchronizes virtual file changes into an isolated physical directory sandbox.
4. **Test Agent**: Verifies sandbox changes by running target command tests (e.g., `pytest`). Reports back stack traces if tests fail (supports up to 3 retries).
5. **PR Agent**: Handles branch creation (e.g. `codepilot/issue-{id}-{slug}`), commits staged files with structured message bullets, checks base branch merge conflicts, and opens a GitHub Pull Request with labels (`codepilot-generated`, `needs-review`).

---

## 🧠 Memory System & Skills

CodePilot integrates **three tiers of memory** to improve performance over time:
* **Working Memory**: In-memory, task-scoped state passing details explicitly between spawned subagents.
* **Episodic Memory**: Tracks session summaries and remembers recent failures so the Orchestrator avoids retrying failed issues on restart.
* **Semantic Memory**: Persistent vector store (ChromaDB with local JSON fallback) holding lessons learned from successfully merged PRs. It queries past lessons to inject tip suggestions on similar task plans.

### Reusable Skills
The orchestrator classifies issues to load one of 4 workflow instructions:
* **Bug Fix Skill**: Reproduce first (write failing test) → fix → verify.
* **Feature Addition Skill**: Review codebase patterns first → design → implement → test.
* **Dependency Update Skill**: Check changelog/lockfile version upgrades → update → resolve conflicts → test all.
* **Documentation Skill**: Match style guidelines → draft docs → review accuracy → update indexes.

---

## 🛡️ Guardrails & HITL Gates

To run safely in local environments, CodePilot implements custom guardrails:
* **Forbidden Commands**: Command executions containing `rm -rf`, `curl`, `wget`, or network installation commands (`pip install`) are intercepted and blocked.
* **Sensitive Files**: Protects local credentials (e.g., `.env`, `*.secret`, `*.pem`, `*.key`) from being viewed or modified by the agent.
* **Root Breakout Protection**: Prevents path traversal and checks that all command arguments resolve strictly inside the sandbox (e.g. blocking `ls /`).
* **Human-In-The-Loop Gates**: The TUI prompts the user to input keyboard actions (`a` to Approve / `r` to Reject) for critical operations:
  * Opening a PR to a release branch (`main` / `master`).
  * Pushing commits touching more than 5 files.
  * Executing shell commands with `git push`.
  * Retrying after 2 consecutive failed test runs.

---

## ⚙️ Setup & Installation

### 1. Prerequisites
* Python 3.9 or higher
* Git installed and configured

### 2. Clone the Repository
```bash
git clone https://github.com/victorjrusa-star/codepilot.git
cd codepilot
```

### 3. Install Dependencies
Create a virtual environment and install the required libraries:
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 4. Configuration
Duplicate the `.env.example` file and configure your API tokens and paths:
```bash
cp .env.example .env
```
Open `.env` and fill out:
* `GITHUB_TOKEN`: Your GitHub Personal Access Token (for polling issues and opening PRs).
* `GITHUB_REPOSITORY`: Your repository in the `owner/repo_name` format.
* `GEMINI_API_KEY` or `OPENAI_API_KEY`: Key to power the Agent LLM (defaults to local Fake LLM if left unconfigured).
* `SANDBOX_PATH`: Absolute path to a local scratch directory where the sandbox executes commands.
* `CHROMADB_PATH`: Location to store the persistent Chroma database for semantic lessons.

---

## 🚀 Running CodePilot

Launch the TUI interface by running:
```bash
python3 main.py [target_repo_path]
```
If no `target_repo_path` is provided, CodePilot defaults to mapping and running inside the current directory (`.`).

### Keybind Shortcuts in TUI
* `i` : Add an ad-hoc custom coding task description.
* `s` : Skip the currently selected active issue.
* `l` : Clear current logs in the panel.
* `a` : Approve pending HITL action.
* `r` : Reject pending HITL action.
* `q` : Safely stop loops and quit the application.
