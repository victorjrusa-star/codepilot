import os
import sys
import threading
import time
from typing import List, Dict, Any, Tuple, Optional
from dotenv import load_dotenv

from textual.app import App, ComposeResult
from textual.containers import Container, Grid, Horizontal, Vertical
from textual.widgets import Header, Footer, Static, Label, Button, Input, RichLog
from textual.binding import Binding
from textual.screen import ModalScreen

# Load environment variables
load_dotenv()

from codepilot.agents.orchestrator import Orchestrator

class TaskInputDialog(ModalScreen[str]):
    """Modal dialog for creating a new ad-hoc task."""
    def compose(self) -> ComposeResult:
        yield Vertical(
            Label("Enter your coding task description:", id="dialog_title"),
            Input(placeholder="e.g., Fix typo in calculator docstring...", id="task_input"),
            Horizontal(
                Button("Submit", variant="primary", id="submit_btn"),
                Button("Cancel", id="cancel_btn"),
                id="dialog_buttons"
            ),
            id="dialog_container"
        )

    def on_mount(self) -> None:
        self.query_one("#task_input").focus()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "submit_btn":
            val = self.query_one("#task_input").value.strip()
            if val:
                self.dismiss(val)
            else:
                self.dismiss("")
        else:
            self.dismiss("")

    def on_input_submitted(self, event: Input.Submitted) -> None:
        self.dismiss(event.value.strip())


class CodePilotApp(App):
    TITLE = "CodePilot TUI"
    SUB_TITLE = "Multi-Agent Coding Workspace"
    
    BINDINGS = [
        Binding("i", "new_task", "New Task", show=True),
        Binding("s", "skip_issue", "Skip Issue", show=True),
        Binding("q", "quit", "Quit", show=True),
        Binding("l", "clear_logs", "Clear Logs", show=True),
        Binding("a", "hitl_approve", "Approve", show=False),
        Binding("r", "hitl_reject", "Reject", show=False),
    ]

    CSS = """
    Screen {
        background: #121214;
    }
    
    #main_grid {
        grid-size: 2 2;
        grid-columns: 1fr 2fr;
        grid-rows: 1fr 1fr;
        height: 100%;
        padding: 1;
        grid-gutter: 1;
    }
    
    .panel {
        border: solid #34343a;
        background: #18181c;
        padding: 1 2;
        height: 100%;
    }
    
    .panel-title {
        color: #8ab4f8;
        text-style: bold;
        margin-bottom: 1;
    }
    
    /* Issue list styling */
    #issue_list {
        height: 85%;
        overflow-y: scroll;
    }
    
    .issue-item {
        background: #202024;
        padding: 0 1;
        margin-bottom: 1;
        border-left: solid 4 #34343a;
    }
    
    .issue-item.selected {
        border-left: solid 4 #8ab4f8;
        background: #242830;
    }

    .issue-item.in-progress {
        border-left: solid 4 #f2994a;
    }
    
    .issue-item.done {
        border-left: solid 4 #27ae60;
    }

    .issue-item.failed {
        border-left: solid 4 #eb5757;
    }

    /* Active Task Pane */
    #active_task_detail {
        height: 85%;
    }
    
    #task_status_label {
        background: #272822;
        padding: 0 1;
        color: #e6db74;
    }
    
    /* Logs Pane */
    #logs_view {
        height: 85%;
        background: #101012;
    }
    
    /* Approval Pane */
    #approval_view {
        height: 85%;
        content-align: center middle;
    }
    
    .hitl-alert {
        color: #f2994a;
        text-style: bold;
        background: #2c2015;
        padding: 1 2;
        border: solid #f2994a;
    }

    /* Dialog styling */
    #dialog_container {
        padding: 2;
        background: #1e1e24;
        border: solid #8ab4f8;
        width: 60;
        height: 20;
        align: center middle;
    }
    
    #dialog_title {
        text-style: bold;
        margin-bottom: 1;
    }
    
    #task_input {
        margin-bottom: 2;
    }
    
    #dialog_buttons {
        align: right middle;
    }
    
    #dialog_buttons Button {
        margin-left: 2;
    }
    """

    def __init__(self, repo_path: str):
        super().__init__()
        self.repo_path = repo_path
        
        # HITL coordination variables
        self.hitl_event = threading.Event()
        self.hitl_response = False
        self.hitl_action_msg = ""
        
        # Initialize Orchestrator
        self.orchestrator = Orchestrator(
            repo_path=self.repo_path,
            on_log_cb=self.append_log,
            on_state_cb=self.update_state,
            on_issues_cb=self.update_issues,
            on_hitl_cb=self.trigger_hitl
        )

    def compose(self) -> ComposeResult:
        yield Header()
        
        with Grid(id="main_grid"):
            # Panel 1: GitHub Issues Feed
            with Vertical(classes="panel"):
                yield Label("GitHub Issues", classes="panel-title")
                yield RichLog(id="issue_list", highlight=True, markup=True)
                
            # Panel 2: Active Task Details
            with Vertical(classes="panel"):
                yield Label("Active Task", classes="panel-title")
                yield Static("No active task. Select or create one.", id="active_task_detail")
                
            # Panel 3: Agent Logs
            with Vertical(classes="panel"):
                yield Label("Agent Logs", classes="panel-title")
                yield RichLog(id="logs_view", highlight=True, markup=True)
                
            # Panel 4: Human Approval (HITL)
            with Vertical(classes="panel"):
                yield Label("Human Approval", classes="panel-title")
                yield Vertical(
                    Label("No pending approvals.", id="approval_status_label"),
                    Horizontal(
                        Button("Approve (a)", variant="success", id="btn_approve", visible=False),
                        Button("Reject (r)", variant="error", id="btn_reject", visible=False),
                        id="approval_btn_row"
                    ),
                    id="approval_view"
                )
                
        yield Footer()

    def on_mount(self) -> None:
        self.append_log("CodePilot initialized. Ready to fetch issues.")
        self.orchestrator.start_polling_loop(interval_seconds=15) # fast poll for demo
        
        # Start automatic processing of first issue if available (demo behavior)
        self.set_timer(2.0, self.auto_start_issue)

    def auto_start_issue(self) -> None:
        if self.orchestrator.polled_issues:
            first_issue = self.orchestrator.polled_issues[0]
            self.start_processing_issue(first_issue["id"])

    def append_log(self, message: str) -> None:
        """Appends logs safely from background thread or main thread."""
        def safe_append():
            try:
                logs_view = self.query_one("#logs_view", RichLog)
                logs_view.write(f"[{time.strftime('%H:%M:%S')}] {message}")
            except Exception:
                pass
        try:
            self.call_from_thread(safe_append)
        except RuntimeError:
            print(message)

    def update_state(self, state: str) -> None:
        """Updates active task panel with state machine updates."""
        def safe_update():
            metadata = self.orchestrator.working_memory.issue_metadata
            if not metadata:
                return
                
            todo_checklist = []
            if state == "TRIAGED":
                todo_checklist = ["[ ] Reproduce", "[ ] Localize", "[ ] Fix", "[ ] Verify"]
            elif state == "EXPLORING":
                todo_checklist = ["[✓] Triaged", "[ ] Reproduce", "[ ] Localize", "[ ] Fix"]
            elif state in ("IMPLEMENTING", "TESTING"):
                todo_checklist = ["[✓] Triaged", "[✓] Explored files", "[ ] Fix", "[ ] Verify"]
            elif state == "PR_OPENED":
                todo_checklist = ["[✓] Triaged", "[✓] Explored files", "[✓] Fixed in sandbox", "[✓] Tests passed", "[ ] PR Created"]
            elif state == "DONE":
                todo_checklist = ["[✓] Triaged", "[✓] Explored files", "[✓] Fixed in sandbox", "[✓] Tests passed", "[✓] PR Created Successfully"]
            else:
                todo_checklist = ["[ ] Task Failed"]

            todos_str = "\n".join([f" {t}" for t in todo_checklist])
            
            task_detail = self.query_one("#active_task_detail", Static)
            detail_markup = (
                f"[bold]Issue #{metadata.get('id')}: {metadata.get('title')}[/bold]\n"
                f"Reporter: {metadata.get('reporter')}\n"
                f"State: [bold yellow]{state}[/bold yellow]\n\n"
                f"[bold cyan]Implementation Checklist:[/bold cyan]\n"
                f"{todos_str}"
            )
            task_detail.update(detail_markup)
        self.call_from_thread(safe_update)

    def update_issues(self, issues: List[Dict[str, Any]]) -> None:
        """Updates the issue panel with the latest list of issues."""
        def safe_update():
            issue_list = self.query_one("#issue_list", RichLog)
            issue_list.clear()
            for idx, issue in enumerate(issues):
                status_color = "green" if issue.get("status") == "done" else "yellow"
                in_progress = " [yellow](in-progress)[/yellow]" if issue["id"] in self.orchestrator.in_progress_issues else ""
                issue_list.write(
                    f"#{issue['id']} - {issue['title']} [{status_color}]●[/] {in_progress}\n"
                    f"  Reporter: {issue.get('reporter')} | Labels: {', '.join(issue.get('labels', []))}\n"
                )
        self.call_from_thread(safe_update)

    def trigger_hitl(self, operation: str, reason: str, data: Dict[str, Any]) -> Tuple[bool, str]:
        """Called by Orchestrator background thread to obtain user approval."""
        self.hitl_event.clear()
        self.hitl_action_msg = reason
        
        def show_approval_pane():
            self.query_one("#approval_status_label", Label).update(
                f"[bold yellow]⚠ Action Requires Approval:[/bold yellow]\n\n"
                f"{reason}\n"
                f"Data: {data}"
            )
            self.query_one("#btn_approve", Button).visible = True
            self.query_one("#btn_reject", Button).visible = True
            
            # Enable shortcut binds
            self.bind("a", "hitl_approve", show=True)
            self.bind("r", "hitl_reject", show=True)
            
        self.call_from_thread(show_approval_pane)
        self.append_log(f"HITL Gate Triggered: {reason}. Waiting for user approval...")
        
        # Block until the main thread sets hitl_event
        self.hitl_event.wait()
        
        def reset_approval_pane():
            self.query_one("#approval_status_label", Label).update("No pending approvals.")
            self.query_one("#btn_approve", Button).visible = False
            self.query_one("#btn_reject", Button).visible = False
            
            self.bind("a", "hitl_approve", show=False)
            self.bind("r", "hitl_reject", show=False)
            
        self.call_from_thread(reset_approval_pane)
        
        if self.hitl_response:
            return True, "Approved by User in TUI"
        else:
            return False, "Rejected by User in TUI"

    # Action Handlers
    def action_hitl_approve(self) -> None:
        self.hitl_response = True
        self.hitl_event.set()
        self.append_log("User approved operation.")

    def action_hitl_reject(self) -> None:
        self.hitl_response = False
        self.hitl_event.set()
        self.append_log("User rejected operation.")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn_approve":
            self.action_hitl_approve()
        elif event.button.id == "btn_reject":
            self.action_hitl_reject()

    def action_new_task(self) -> None:
        """Prompt input dialog for creating a custom task."""
        def check_result(task_description: str) -> None:
            if not task_description:
                return
            
            self.append_log(f"Received ad-hoc user task: '{task_description}'")
            # Create a virtual mock issue
            issue_id = str(int(time.time()))
            new_issue = {
                "id": issue_id,
                "title": f"Direct task: {task_description[:30]}...",
                "body": task_description,
                "reporter": "local-user",
                "labels": ["user-defined"],
                "status": "open"
            }
            self.orchestrator.polled_issues.insert(0, new_issue)
            self.update_issues(self.orchestrator.polled_issues)
            self.start_processing_issue(issue_id)

        self.push_screen(TaskInputDialog(), check_result)

    def start_processing_issue(self, issue_id: str) -> None:
        """Start issue execution in a separate background thread."""
        thread = threading.Thread(
            target=self.orchestrator.process_issue,
            args=(issue_id,),
            daemon=True
        )
        thread.start()

    def action_skip_issue(self) -> None:
        self.append_log("Skipping currently selected issue.")
        # If there are other issues, select another one
        if self.orchestrator.polled_issues:
            # Simple rotation
            first = self.orchestrator.polled_issues.pop(0)
            self.orchestrator.polled_issues.append(first)
            self.update_issues(self.orchestrator.polled_issues)
            self.start_processing_issue(self.orchestrator.polled_issues[0]["id"])

    def action_clear_logs(self) -> None:
        self.query_one("#logs_view", RichLog).clear()

if __name__ == "__main__":
    # Ensure a repo directory exists
    repo = sys.argv[1] if len(sys.argv) > 1 else "."
    app = CodePilotApp(repo_path=repo)
    app.run()
