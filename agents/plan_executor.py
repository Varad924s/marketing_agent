# agents/plan_executor.py
"""
PlanExecutor: execute structured plans step-by-step with retries, approval polling,
memory persistence hooks, and optional Socket.IO emits.

FIXED VERSION:
- ✅ Robust option extraction for user-interactive steps (waiting_input/waiting_clarification)
- ✅ Always emits options + message for frontend button rendering
- ✅ Handles multiple option formats (choices, plan.steps, nested structures)
- ✅ Restores agent proactiveness by enabling interactive UI workflows

Important:
 - This file DOES NOT import `app.socketio` at module import time to avoid
   circular imports. Instead, pass a Socket.IO instance into PlanExecutor
   via `socketio_instance` (constructor) or `set_socketio()` (setter).
"""
import json
import time
from typing import Dict, Any, Optional



# ---- Memory store functions / fallbacks ----
try:
    from memory.memory_store import write_short, read_short, append_long
except Exception:
    _MEM = {}


    def write_short(key: str, value: Any) -> None:
        _MEM[key] = value


    def read_short(key: str) -> Any:
        return _MEM.get(key)


    def append_long(namespace: str, record: Any) -> None:
        _MEM.setdefault(namespace, []).append(record)



# ---- Helpers to load JSON config files if present ----
def _load_json(path: str) -> dict:
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}



def _load_aliases() -> dict:
    try:
        with open("config/agent_aliases.json", "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        print(f"[WARN] Failed to load agent aliases: {e}")
        return {}



ALIAS_MAP = _load_aliases()
TOOLS_REGISTRY = _load_json("tools/tools_registry.json")
POLICIES = _load_json("policies/policies.json")



class PlanExecutor:
    """
    Execute a structured plan (dict) step-by-step.

    agent_registry: mapping from agent_name -> agent_instance. Each agent must
      implement: run(action: str, params: dict, memory) -> dict-like or raise.

    socketio_instance: Optional Socket.IO server instance (flask_socketio.SocketIO).
                       If provided, PlanExecutor will emit events:
                          - "step_update"
                          - "step_result"
                          - "workflow_complete"
                       If not provided, emits are no-ops and debug messages are printed.
    """


    def __init__(
        self,
        agent_registry: Dict[str, Any],
        memory_module: Optional[Any] = None,
        tools_registry: Optional[dict] = None,
        policies: Optional[dict] = None,
        max_retries: int = 1,
        approval_poll_interval: float = 2.0,
        approval_timeout: int = 3600,
        socketio_instance: Optional[Any] = None,
        socketio_namespace: Optional[str] = None,
    ) -> None:
        self.agents = {k.lower(): v for k, v in (agent_registry or {}).items()}


        # memory interface: prefer provided module, otherwise fallback helpers
        if memory_module is not None:
            self._write = getattr(memory_module, "write_short")
            self._read = getattr(memory_module, "read_short")
            self._append = getattr(memory_module, "append_long")
            self._memory_module = memory_module
        else:
            self._write = write_short
            self._read = read_short
            self._append = append_long
            self._memory_module = None


        self.tools = tools_registry or TOOLS_REGISTRY
        self.policies = policies or POLICIES
        self.max_retries = max_retries
        self.approval_poll_interval = approval_poll_interval
        self.approval_timeout = approval_timeout


        # socketio instance is injected to avoid circular imports
        self._socketio = socketio_instance
        self.socketio_namespace = socketio_namespace


    # -------------------------
    # Public: execute the plan
    # -------------------------
    def execute_plan(self, plan: Dict[str, Any], run_id: str) -> Dict[str, Any]:
        """
        Run the plan and return an execution_summary dict.

        Writes per-step results to memory keys:
          {run_id}.{step_id}.result
        Keeps step statuses under:
          {run_id}.step_statuses  (a dict mapping step_id -> status)
        
        ✅ FIXED: Detects user-interactive steps and emits options + message for UI rendering
        """
        try:
            print("[DEBUG] Executing plan JSON:", json.dumps(plan, indent=2))
        except Exception:
            print("[DEBUG] Executing plan (could not JSON-dump)")


        print("[DEBUG] Plan steps agents:", [step.get("agent") for step in plan.get("steps", [])])


        if not self._validate_plan_agents(plan):
            raise RuntimeError("Plan contains unknown agents. Aborting execution.")


        execution_summary = {"plan_id": plan.get("candidate_id") or plan.get("plan_id"), "steps": []}
        steps = plan.get("steps", []) or []


        # initialize step_statuses in memory for UI
        try:
            initial_statuses = {s.get("step_id"): "pending" for s in steps}
            self._write(f"{run_id}.step_statuses", initial_statuses)
        except Exception:
            pass


        for step in steps:
            step_id = step.get("step_id")
            agent_key = (step.get("agent") or "").lower().strip()
            action = step.get("action")
            params = (step.get("params") or {}).copy()
            params.setdefault("run_id", run_id)


            # mark running
            self._update_step_statuses(run_id, step_id, "running")


            step_record: Dict[str, Any] = {
                "step_id": step_id,
                "agent": agent_key,
                "action": action,
                "status": "running",
                "attempts": 0,
            }


            # approval check
            requires_approval = self._check_requires_approval(step, params)
            if requires_approval:
                try:
                    self._write(f"{run_id}.{step_id}.awaiting_approval", True)
                except Exception:
                    pass
                print(f"[INFO] Step {step_id} requires approval. Awaiting decision...")
                self._emit("step_update", {"run_id": run_id, "step_id": step_id, "status": "awaiting_approval"})


                approved = self._await_approval(run_id, step_id)
                try:
                    self._write(f"{run_id}.{step_id}.awaiting_approval", False)
                except Exception:
                    pass
                if not approved:
                    step_record.update({"status": "aborted", "reason": "not_approved"})
                    try:
                        self._write(f"{run_id}.{step_id}.result", step_record)
                    except Exception:
                        pass
                    execution_summary["steps"].append(step_record)
                    self._update_step_statuses(run_id, step_id, "aborted")
                    self._emit("step_result", {"run_id": run_id, "step_id": step_id, "result": step_record})
                    print(f"[DEBUG] step_result emitted for run={run_id} step={step_id} (aborted)")
                    continue


            # find agent
            agent = self._get_agent(agent_key)
            if agent is None:
                step_record.update({"status": "failed", "error": f"agent_{agent_key}_not_found"})
                try:
                    self._write(f"{run_id}.{step_id}.result", step_record)
                except Exception:
                    pass
                execution_summary["steps"].append(step_record)
                self._update_step_statuses(run_id, step_id, "failed")
                self._emit("step_result", {"run_id": run_id, "step_id": step_id, "result": step_record})
                print(f"[DEBUG] step_result emitted for run={run_id} step={step_id} (agent_not_found)")
                continue


            last_error = None
            payload = None


            # run with retries
            for attempt in range(0, self.max_retries + 1):
                step_record["attempts"] = attempt + 1
                try:
                    response = agent.run(action, params, memory=self._memory_interface())


                    # normalize response
                    if isinstance(response, dict) and response.get("status") == "ok":
                        payload = response.get("result", {})
                    else:
                        payload = response if isinstance(response, dict) else {"result": response}


                    step_record.update({"status": "done", "result": payload})
                    # persist
                    try:
                        self._write(f"{run_id}.{step_id}.result", step_record)
                    except Exception:
                        pass
                    execution_summary["steps"].append(step_record)
                    self._update_step_statuses(run_id, step_id, "done")


                    # ✅ FIX: Build user-friendly message based on agent and action
                    display_message = self._build_completion_message(agent_key, action)

                    # ✅ NEW: ROBUST OPTION EXTRACTION FOR USER-INTERACTIVE STEPS
                    # Check if this step expects user input (waiting_input or waiting_clarification)
                    if isinstance(payload, dict) and payload.get("status") in ["waiting_input", "waiting_clarification"]:
                        print(f"[DEBUG] Step {step_id} requires user input. Extracting options...")
                        
                        # Robustly extract options from multiple possible formats
                        options = self._extract_options_from_payload(payload)
                        message = payload.get("message") or payload.get("prompt") or "Please choose an option:"
                        memory_key = payload.get("memory_key", None)
                        
                        print(f"[DEBUG] Extracted options: {options}, message: {message}")
                        
                        # Emit interactive prompt with options to frontend
                        emit_payload = {
                            "run_id": run_id,
                            "step_id": step_id,
                            "agent": agent_key,
                            "action": action,
                            "status": payload["status"],
                            "result": {
                                "status": payload["status"],
                                "message": message,
                                "options": options,
                                "memory_key": memory_key,
                                "run_id": run_id
                            },
                            "display_message": f"{agent_key} requires input"
                        }
                        self._emit("step_result", emit_payload)
                        print(f"[DEBUG] step_result emitted for run={run_id} step={step_id} (waiting_input with options)")
                        
                        last_error = None
                        break  # Exit attempt loop and wait for user input
                    
                    # ✅ NORMAL COMPLETION: emit step result
                    emit_payload = {
                        "run_id": run_id,
                        "step_id": step_id,
                        "agent": agent_key,
                        "action": action,
                        "status": step_record["status"],
                        "result": payload,
                        "attempts": step_record["attempts"],
                        "display_message": display_message  # ✅ Added for frontend display
                    }
                    self._emit("step_result", emit_payload)
                    print(f"[DEBUG] step_result emitted for run={run_id} step={step_id} (done): {display_message}")


                    last_error = None
                    break
                except Exception as exc:
                    last_error = str(exc)
                    step_record.update({"last_error": last_error})
                    print(f"[ERROR] Step {step_id} attempt {attempt+1} failed: {last_error}")
                    time.sleep(1 + attempt * 2)
                    continue


            # if failed after retries
            if last_error:
                step_record.update({"status": "failed", "error": last_error})
                try:
                    self._write(f"{run_id}.{step_id}.result", step_record)
                except Exception:
                    pass
                execution_summary["steps"].append(step_record)
                self._update_step_statuses(run_id, step_id, "failed")
                self._emit("step_result", {"run_id": run_id, "step_id": step_id, "result": step_record})
                print(f"[DEBUG] step_result emitted for run={run_id} step={step_id} (failed)")


        # final store of overall execution summary
        try:
            self._write(f"{run_id}.execution_summary", execution_summary)
        except Exception:
            pass


        print(f"[DEBUG] Emitting workflow_complete for run={run_id}")
        self._emit("workflow_complete", {"run_id": run_id, "summary": execution_summary})
        print(f"[DEBUG] workflow_complete emitted for run={run_id}")


        return execution_summary


    # -------------------------
    # Helpers
    # -------------------------
    
    def _extract_options_from_payload(self, payload: Dict[str, Any]) -> list:
        """
        ✅ NEW: Robustly extract options from agent payload.
        Handles multiple formats: options, choices, plan.steps, etc.
        
        Returns: List of option strings, or empty list if none found
        """
        options = []
        
        # Format 1: Direct 'options' field
        if "options" in payload and isinstance(payload["options"], list):
            options = payload["options"]
            print(f"[DEBUG] Found options in 'options' field: {options}")
        
        # Format 2: 'choices' field (Gemini/LLM may use this)
        elif "choices" in payload and isinstance(payload["choices"], list):
            options = payload["choices"]
            print(f"[DEBUG] Found options in 'choices' field: {options}")
        
        # Format 3: Nested plan.steps (planner may return structured plan)
        elif "plan" in payload and isinstance(payload["plan"], dict):
            if "steps" in payload["plan"] and isinstance(payload["plan"]["steps"], list):
                steps = payload["plan"]["steps"]
                # Extract descriptions or names from each step
                options = [
                    step.get("description") or step.get("name") or step.get("action") 
                    for step in steps 
                    if isinstance(step, dict)
                ]
                print(f"[DEBUG] Found options in 'plan.steps': {options}")
        
        # Format 4: ActionAgent's platform_options
        elif "platform_options" in payload and isinstance(payload["platform_options"], list):
            options = payload["platform_options"]
            print(f"[DEBUG] Found options in 'platform_options' field: {options}")
        
        # Filter out None/empty values and ensure all are strings
        options = [str(opt).strip() for opt in options if opt]
        
        print(f"[DEBUG] Final extracted options: {options}")
        return options


    def _build_completion_message(self, agent_key: str, action: str) -> str:
        """
        ✅ ENHANCED: Build a user-friendly completion message based on agent and action.
        This prevents misleading messages like "action_agent completed publish" when regenerating.
        """
        # Map common agent/action combinations to clear messages
        message_map = {
            ("action_agent", "publish"): "action_agent task complete",
            ("creative_strategist", "create_content"): "creative_strategist task complete",
            ("creative_strategist", "generate_strategy"): "creative_strategist task complete",
            ("creative_strategist", "regenerate"): "creative_strategist task complete",
            ("data_analyst", "analyze"): "data_analyst task complete",
            ("data_analyst", "analyze_data"): "data_analyst task complete",
            ("google_ads_specialist", "research_campaign"): "google_ads_specialist task complete",
            ("google_ads_specialist", "research"): "google_ads_specialist task complete",
            ("mastodon_agent", "analyze_and_suggest"): "mastodon_agent task complete",
            ("mastodon_agent", "analyze"): "mastodon_agent task complete",
        }
        
        # Look up specific message or build generic one
        key = (agent_key, action)
        if key in message_map:
            return message_map[key]
        
        # Generic fallback based on agent
        agent_display_names = {
            "action_agent": "action agent",
            "creative_strategist": "creative strategist",
            "data_analyst": "data analyst",
            "google_ads_specialist": "Google Ads specialist",
            "mastodon_agent": "Mastodon agent",
        }
        
        agent_display = agent_display_names.get(agent_key, agent_key)
        return f"{agent_display} task complete"


    def _get_agent(self, agent_name: str):
        print(f"[DEBUG] Looking up agent: '{agent_name}' in registry: {list(self.agents.keys())}")
        if not agent_name:
            return None


        key = agent_name.lower().strip()


        # 1) Direct mapping
        if key in self.agents:
            return self.agents[key]


        # 2) aliases from config
        for std_agent, aliases in ALIAS_MAP.items():
            if key in [a.lower() for a in aliases]:
                return self.agents.get(std_agent)


        # 3) common normalized matches
        fallback_map = {
            "data_analyst": ["dataanalyst", "data_analyst"],
            "creative_strategist": ["creative_strategist", "strategist"],
            "google_ads_specialist": ["google_ads_specialist", "ads_specialist"],
            "action_agent": ["action_agent", "action"],
            "mastodon_agent": ["mastodon_agent", "mastodon"],
        }
        for std, names in fallback_map.items():
            if key in names:
                return self.agents.get(std)


        return None


    def _validate_plan_agents(self, plan: Dict[str, Any]) -> bool:
        steps = plan.get("steps", [])
        invalid_agents = []
        for step in steps:
            agent_name = (step.get("agent") or "").lower().strip()
            agent_instance = self._get_agent(agent_name)
            print(f"[DEBUG] Agent '{agent_name}' lookup returned: {agent_instance}")
            if agent_instance is None:
                invalid_agents.append(agent_name)
        if invalid_agents:
            print(f"[ERROR] Plan has unknown agents: {invalid_agents}")
            return False
        return True


    def _update_step_statuses(self, run_id: str, step_id: str, status: str):
        try:
            statuses = self._read(f"{run_id}.step_statuses") or {}
            statuses[step_id] = status
            self._write(f"{run_id}.step_statuses", statuses)
            self._emit("step_update", {"run_id": run_id, "step_id": step_id, "status": status})
        except Exception:
            # best-effort only
            pass


    def _memory_interface(self):
        """Return a compact memory interface object to pass to agents."""


        class MemIface:
            def __init__(self, write_fn, read_fn, append_fn):
                self.write_short = write_fn
                self.read_short = read_fn
                self.append_long = append_fn


        return MemIface(self._write, self._read, self._append)


    def _check_requires_approval(self, step: Dict[str, Any], params: Dict[str, Any]) -> bool:
        """
        Decide if a step requires approval using policies and simple heuristics.
        """
        platform = (params.get("platform") or "").lower()
        # check explicit policies file first
        for p in self.policies.get("policies", []) if isinstance(self.policies, dict) else []:
            if p.get("action") == step.get("action"):
                if not p.get("platform") or p.get("platform") == platform:
                    return p.get("approval_required", False)


        if platform == "manual":
            return True
        if platform == "linkedin" and not self.tools.get("linkedin", {}).get("available", False):
            return True
        return False


    def _await_approval(self, run_id: str, step_id: str) -> bool:
        """Poll memory for approval decision. UI should write {run_id}.{step_id}.approval = 'approve'|'reject'"""
        key = f"{run_id}.{step_id}.approval"
        waited = 0.0
        while waited < self.approval_timeout:
            val = self._read(key)
            if val in ("approve", "reject"):
                return val == "approve"
            time.sleep(self.approval_poll_interval)
            waited += self.approval_poll_interval
        # timeout -> treat as not approved
        return False


    def _emit(self, event_name: str, payload: Any) -> None:
        """
        Debug-friendly emitter: prints what it will emit and any socketio errors.
        Uses injected socketio instance (self._socketio). If not present, prints debug line.
        """
        try:
            if self._socketio is None:
                print(f"[DEBUG][_emit] socketio instance not set -> cannot emit '{event_name}'. payload_preview={payload}")
                return


            # Helpful short/loggable representation of payload
            try:
                preview = json.dumps(payload, default=str)
            except Exception:
                preview = str(payload)


            print(f"[DEBUG][_emit] Emitting '{event_name}' payload_preview={preview}")
            if self.socketio_namespace:
                self._socketio.emit(event_name, payload, namespace=self.socketio_namespace)
            else:
                self._socketio.emit(event_name, payload)
            print(f"[DEBUG][_emit] Emitted '{event_name}' successfully")
        except Exception as exc:
            print(f"[ERROR][_emit] socketio.emit failed for '{event_name}': {exc}")
            # keep execution resilient; do not re-raise


    def resume_execution(self, run_id: str, platform: str) -> None:
        """
        Resume execution of a paused publish step using the user's selected platform.
        ✅ ENHANCED: Properly handle regenerate option by not dispatching to ActionAgent.
        """
        # ✅ NEW: If platform is "regenerate", do NOT dispatch to ActionAgent
        # Instead, this should be handled by ManagerAgent's _handle_platform_selection
        if platform.lower() == "regenerate":
            print(f"[DEBUG] Regenerate selected - skipping ActionAgent, handled by ManagerAgent")
            return


        # 1. Load the chosen plan from memory
        plan = self._read(f"{run_id}.chosen_plan")
        if not plan:
            print(f"[ERROR] No chosen_plan found in memory for {run_id}")
            return


        # 2. Locate the publish step
        steps = plan.get("steps", [])
        publish_step = next((s for s in steps if s.get("action") == "publish"), None)
        if not publish_step:
            print(f"[ERROR] No publish step found in plan for {run_id}")
            return
        step_id = publish_step["step_id"]


        # 3. Prepare updated parameters
        params = dict(publish_step.get("params", {}))
        params.update({"run_id": run_id, "platform": platform, "requires_user_confirmation": False})


        # 4. Emit running status
        self._update_step_statuses(run_id, step_id, "running")


        # 5. Dispatch to ActionAgent
        agent = self._get_agent("action_agent")
        try:
            result = agent.run("publish", params, memory=self._memory_interface())
            payload = result.get("result") if isinstance(result, dict) else result
            record = {"step_id": step_id, "status": "done", "result": payload}
        except Exception as e:
            record = {"step_id": step_id, "status": "failed", "error": str(e)}


        # 6. Persist and emit step_result
        self._write(f"{run_id}.{step_id}.result", record)
        self._update_step_statuses(run_id, step_id, record["status"])
        
        # ✅ FIX: Use proper completion message
        display_message = self._build_completion_message("action_agent", "publish")
        
        self._emit("step_result", {
            "run_id": run_id,
            "step_id": step_id,
            "agent": "action_agent",
            "action": "publish",
            "status": record["status"],
            "result": record.get("result") or record.get("error"),
            "attempts": 1,
            "display_message": display_message  # ✅ Added
        })


        # 7. Emit final workflow_complete
        summary = self._read(f"{run_id}.execution_summary") or {"plan_id": run_id, "steps": []}
        self._emit("workflow_complete", {"run_id": run_id, "summary": summary})
        print(f"[DEBUG] workflow_complete emitted for resumed run={run_id}")


    # -------------------------
    # Utility: allow injection after construction
    # -------------------------
    def set_socketio(self, socketio_instance: Any, namespace: Optional[str] = None) -> None:
        """
        Set/override the socketio instance on a constructed PlanExecutor.
        Useful if PlanExecutor is created before your app's socketio is available.
        """
        self._socketio = socketio_instance
        if namespace is not None:
            self.socketio_namespace = namespace