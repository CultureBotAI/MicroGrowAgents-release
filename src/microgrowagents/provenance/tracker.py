"""
Provenance tracking system for MicroGrowAgents.

Hybrid system combining database-based tracking (DuckDB) with
file-based tracking (.claude/provenance/) for cross-project compatibility.

Provides automatic instrumentation via context managers and decorators.
"""

import json
import platform
import sys
import threading
import time
import uuid
from contextlib import contextmanager
from importlib.metadata import PackageNotFoundError, version

from microgrowagents.provenance.timestamps import parse_iso, utc_now_iso
from pathlib import Path
from typing import Any, Dict, List, Optional

import duckdb

from microgrowagents.provenance.file_writer import FileBasedProvenanceWriter
from microgrowagents.failures import report_degraded_operation
from microgrowagents.utils.json_safe import json_default

#: Operational metadata that must survive result-summary truncation regardless of how
#: many ordinary payload keys precede it (#623) — losing it makes a failed fallback
#: indistinguishable from a genuine result in persisted provenance.
RESERVED_SUMMARY_KEYS = {"_degraded_operations"}


class ProvenanceTracker:
    """Thread-safe provenance tracker with hybrid storage (DuckDB + YAML/JSONL)."""

    def __init__(
        self,
        db_path: Path,
        manifest_dir: Path,
        detail_level: str = "standard",
        enable_file_based: bool = True,
    ):
        """
        Initialize provenance tracker.

        Args:
            db_path: Path to DuckDB database
            manifest_dir: Directory for JSON manifests
            detail_level: "minimal", "standard", or "full"
            enable_file_based: Enable file-based provenance (YAML/JSONL)
        """
        self.db_path = db_path
        self.manifest_dir = manifest_dir
        self.detail_level = detail_level
        self.manifest_dir.mkdir(parents=True, exist_ok=True)

        # Thread-local storage for current session context
        self._local = threading.local()

        # Session-end DB writes serialize per tracker (#74 bug 2, second
        # look): concurrent duckdb.connect() on one path raced DuckDB's
        # instance cache under full-suite load — 'Unique file handle
        # conflict: Cannot attach' — exactly what the #485 stress pin exists
        # to catch, and it did, on its third run. End-of-session writes are
        # rare and small; serializing them costs nothing measurable.
        self._db_write_lock = threading.Lock()

        # Events are SESSION-scoped (#74 concurrency bug 1): the previous
        # instance-level buffer on the process-global singleton meant one
        # thread's end_session flushed another thread's in-progress events —
        # before their session row existed, violating the FK (loud since
        # #482; silent data corruption before it). session["events"] is the
        # only event store; each session persists exactly its own.

        # File-based provenance writer
        self.enable_file_based = enable_file_based
        self.file_writer = None
        if enable_file_based:
            # Rooted at manifest_dir (#74 litter class 2): the writer's own
            # default is the repo's real .claude/provenance store, which
            # non-default (test/scratch) trackers must never touch.
            self.file_writer = FileBasedProvenanceWriter(claude_dir=self.manifest_dir)

    @property
    def _session_stack(self) -> list:
        """This thread's session stack (#74: nesting support was half-built —
        depth/parent fields existed but a SINGLE thread-local slot meant a
        nested start_session overwrote its caller's session, whose
        end_session then silently no-opped and never persisted)."""
        if not hasattr(self._local, "stack"):
            self._local.stack = []
        return self._local.stack

    @property
    def current_session(self) -> Optional[Dict]:
        """The innermost live session on this thread."""
        stack = self._session_stack
        return stack[-1] if stack else None

    def start_session(
        self,
        agent_type: str,
        query: str,
        kwargs: Dict[str, Any],
        parent_session_id: Optional[str] = None,
        model: Optional[str] = None,
        prompt_ref: Optional[str] = None,
        prompt_sha256: Optional[str] = None,
    ) -> str:
        """
        Start a new provenance session.

        ``model``, ``prompt_ref`` and ``prompt_sha256`` are the prompt-level provenance
        that :mod:`microgrowagents.provenance.file_writer` used to fabricate: it stamped
        every session ``claude-sonnet-4-5`` regardless of what actually ran. Passing them
        is how a generative step becomes auditable at the prompt level rather than only
        through its frozen output.

        They are OPTIONAL rather than required, deliberately. Making them mandatory would
        break every existing caller at once and the likely result is a placeholder passed
        to satisfy the signature — which is the fabrication this change exists to remove.
        Omitted values are recorded as ``UNRECORDED`` and are distinguishable from a real
        one; see ``model_source`` in the emitted manifest.

        Returns:
            session_id
        """
        session_id = str(uuid.uuid4())

        # Auto-chain (#74): a nested start on this thread adopts the live
        # session as parent unless the caller named one explicitly — so
        # agent-calls-agent flows record their true call tree without every
        # caller threading an id by hand.
        if parent_session_id is None and self.current_session is not None:
            parent_session_id = self.current_session["session_id"]

        session: dict = {
            "session_id": session_id,
            "agent_type": agent_type,
            "query": query,
            "kwargs": kwargs,
            "start_time": utc_now_iso(),
            "parent_session_id": parent_session_id,
            "depth": (
                0
                if parent_session_id is None
                else self._get_session_depth(parent_session_id) + 1
            ),
            "model": model,
            "prompt_ref": prompt_ref,
            "prompt_sha256": prompt_sha256,
            "events": [],
            "tool_calls": [],
            "decisions": [],
            "transformations": [],
            "entity_links": [],
            "sequence_counter": 0,
            "environment": self._capture_environment(),
        }

        # Create file-based session directory
        if self.enable_file_based and self.file_writer:
            session_timestamp = parse_iso(session["start_time"])
            session["file_session_dir"] = self.file_writer.create_session_dir(
                session_timestamp
            )
            session["file_session_name"] = session["file_session_dir"].name
            session["file_actions"] = []  # Track actions for file-based storage

        self._session_stack.append(session)

        # Record lifecycle event
        self.record_event(
            "lifecycle", "agent_start", {"agent_type": agent_type, "query": query}
        )

        return session_id

    def end_session(
        self, success: bool, result: Any = None, error: Optional[str] = None
    ):
        """End current provenance session and persist to storage."""
        if not self.current_session:
            return

        session = self.current_session
        session["end_time"] = utc_now_iso()
        session["duration_ms"] = self._calculate_duration(
            session["start_time"], session["end_time"]
        )
        session["success"] = success
        session["result_summary"] = self._summarize_result(result) if result else None
        session["error_message"] = error
        session["action_count"] = session["sequence_counter"]

        # Record lifecycle event
        self.record_event(
            "lifecycle",
            "agent_end",
            {"success": success, "duration_ms": session["duration_ms"]},
        )

        # Persist to DuckDB (this will also flush events)
        self._persist_session_to_db(session)

        # Write JSON manifest
        self._write_manifest(session)

        # Write file-based provenance (YAML + JSONL + Markdown)
        if self.enable_file_based and self.file_writer and session.get("file_session_dir"):
            session_dir = session["file_session_dir"]
            file_actions = session.get("file_actions", [])

            # Write initial manifest
            self.file_writer.write_manifest_yaml(session_dir, session)

            # Update manifest with action statistics
            if file_actions:
                self.file_writer.update_manifest_stats(session_dir, file_actions)

            # Generate summary
            self.file_writer.write_summary_md(session_dir, session, file_actions)

        # Pop this session; the caller's (if nested) becomes current again
        self._session_stack.pop()

    def record_event(
        self, event_type: str, event_name: str, details: Dict[str, Any]
    ):
        """Record a provenance event."""
        if not self.current_session:
            return

        session = self.current_session
        session["sequence_counter"] += 1

        # Use UUID for globally unique event_id (not just sequence number)
        event = {
            "event_id": str(uuid.uuid4()),
            "session_id": session["session_id"],
            "event_type": event_type,
            "event_name": event_name,
            "timestamp": utc_now_iso(),
            "sequence_number": session["sequence_counter"],
            "details": details,
        }

        session["events"].append(event)

        # Convert to action and write to JSONL
        if self.enable_file_based and self.file_writer and session.get("file_session_dir"):
            action = self._event_to_action(event)
            self.file_writer.append_action_jsonl(session["file_session_dir"], action)
            session.get("file_actions", []).append(action)

    def record_tool_call(
        self,
        tool_type: str,
        tool_name: str,
        input_params: Dict,
        output_data: Any = None,
        duration_ms: Optional[int] = None,
        cache_hit: bool = False,
        success: bool = True,
        error: Optional[str] = None,
    ):
        """Record a tool/API call."""
        if not self.current_session:
            return

        call_id = str(uuid.uuid4())

        tool_call = {
            "call_id": call_id,
            "session_id": self.current_session["session_id"],
            "tool_type": tool_type,
            "tool_name": tool_name,
            "call_time": utc_now_iso(),
            "input_params": input_params,
            "output_data": self._summarize_output(output_data),
            "duration_ms": duration_ms,
            "cache_hit": cache_hit,
            "success": success,
            "error_message": error,
        }

        self.current_session["tool_calls"].append(tool_call)

        # Also record as event
        self.record_event(
            "tool_call",
            f"{tool_type}.{tool_name}",
            {"call_id": call_id, "cache_hit": cache_hit, "duration_ms": duration_ms},
        )

    def record_decision(
        self,
        decision_type: str,
        decision_point: str,
        input_values: Dict,
        branch_taken: str,
        branches_available: List[str],
        reason: str,
    ):
        """Record a decision point."""
        if not self.current_session:
            return

        decision = {
            "decision_id": str(uuid.uuid4()),
            "session_id": self.current_session["session_id"],
            "decision_type": decision_type,
            "decision_point": decision_point,
            "input_values": input_values,
            "branch_taken": branch_taken,
            "branches_available": branches_available,
            "reason": reason,
            "timestamp": utc_now_iso(),
        }

        self.current_session["decisions"].append(decision)

        # Also record as event
        self.record_event(
            "decision", decision_point, {"branch_taken": branch_taken, "reason": reason}
        )

    def record_transformation(
        self,
        transformation_type: str,
        transformation_name: str,
        input_data: Any,
        output_data: Any,
        method: str,
        parameters: Optional[Dict] = None,
        duration_ms: Optional[int] = None,
    ):
        """Record a data transformation."""
        if not self.current_session:
            return

        transformation = {
            "transformation_id": str(uuid.uuid4()),
            "session_id": self.current_session["session_id"],
            "transformation_type": transformation_type,
            "transformation_name": transformation_name,
            "input_schema": self._infer_schema(input_data),
            "input_sample": self._sample_data(input_data),
            "output_schema": self._infer_schema(output_data),
            "output_sample": self._sample_data(output_data),
            "method": method,
            "parameters": parameters or {},
            "timestamp": utc_now_iso(),
            "duration_ms": duration_ms,
        }

        self.current_session["transformations"].append(transformation)

        # Also record as event
        self.record_event(
            "transformation",
            transformation_name,
            {"method": method, "duration_ms": duration_ms},
        )

    def record_input_data_checksums(self, checksums_dict: Dict[str, Any]):
        """
        Record input data SHA256 checksums for reproducibility verification.

        Per bbop-skills Criterion 4: tracks cryptographic hashes of input datasets
        to enable verification of computational reproducibility.

        Args:
            checksums_dict: Dictionary from compute_directory_checksums() with structure:
                {
                    "data_dir": str,
                    "checksums": {filename: {sha256, size_bytes, mtime}, ...},
                    "total_files": int,
                    "total_size_bytes": int,
                    "timestamp": str
                }
        """
        if not self.current_session:
            return

        # Convert to list format for manifest
        checksum_records = []
        for filename, metadata in checksums_dict.get("checksums", {}).items():
            checksum_records.append({
                "path": filename,
                "sha256": metadata["sha256"],
                "size_bytes": metadata["size_bytes"],
                "mtime": metadata["mtime"],
            })

        # Initialize input_data section if not exists
        if "input_data" not in self.current_session:
            self.current_session["input_data"] = {"checksums": []}

        # Append checksums
        self.current_session["input_data"]["checksums"].extend(checksum_records)

        # Also record as event for searchability
        self.record_event(
            "input_data_checksummed",
            f"Checksummed {len(checksum_records)} input files",
            {
                "total_files": len(checksum_records),
                "total_size_bytes": checksums_dict.get("total_size_bytes", 0),
                "data_dir": checksums_dict.get("data_dir", ""),
            },
        )

    def link_entity(self, entity_table: str, entity_id: str, link_type: str):
        """Link a domain entity to current session."""
        if not self.current_session:
            return

        link = {
            "entity_table": entity_table,
            "entity_id": entity_id,
            "link_type": link_type,
            "timestamp": utc_now_iso(),
        }

        self.current_session["entity_links"].append(link)

    @contextmanager
    def track_tool_call(self, tool_type: str, tool_name: str, input_params: Dict):
        """Context manager for automatic tool call tracking."""
        start_time = time.time()
        output_data = None
        error = None
        success = True

        try:
            yield
        except Exception as e:
            success = False
            error = str(e)
            raise
        finally:
            duration_ms = int((time.time() - start_time) * 1000)
            self.record_tool_call(
                tool_type,
                tool_name,
                input_params,
                output_data=output_data,
                duration_ms=duration_ms,
                success=success,
                error=error,
            )

    # Helper methods
    def _capture_environment(self) -> Dict:
        """Capture execution environment metadata."""
        dependencies = {}
        for package in ("duckdb", "pandas", "requests", "linkml-runtime"):
            try:
                dependencies[package] = version(package)
            except PackageNotFoundError as error:
                report_degraded_operation(
                    "provenance.capture_environment", error,
                    package=package, fallback="dependency_version_unavailable",
                )

        return {
            "python_version": sys.version,
            "platform": platform.platform(),
            "hostname": platform.node(),
            "dependencies": dependencies,
        }

    def _get_session_depth(self, session_id: str) -> int:
        """Get nesting depth of a session."""
        # Query database for session depth
        try:
            conn = duckdb.connect(str(self.db_path), read_only=True)
            try:
                result = conn.execute(
                    "SELECT depth FROM provenance_sessions WHERE session_id = ?",
                    [session_id],
                ).fetchone()
                return result[0] if result else 0
            finally:
                conn.close()
        except Exception as error:
            # If table doesn't exist or query fails, return 0
            report_degraded_operation(
                "provenance.get_session_depth", error,
                session_id=session_id, fallback_depth=0,
            )
            return 0

    def _summarize_result(self, result: Any) -> Dict:
        """Summarize result data for storage."""
        # Truncate large results, keep metadata
        if isinstance(result, dict):
            def _shorten(value: Any) -> Any:
                return value[:100] if isinstance(value, str) and len(value) > 100 else value

            # RESERVED_SUMMARY_KEYS (#623) must survive regardless of ordinary-payload
            # truncation, or a failed fallback becomes indistinguishable from a genuine
            # result once persisted: the 10-key cap below is a window into an arbitrary
            # dict, and a degradation record landing after the 10th key was silently lost.
            reserved = {
                k: _shorten(result[k]) for k in RESERVED_SUMMARY_KEYS if k in result
            }
            ordinary = {
                k: _shorten(v) for k, v in result.items() if k not in RESERVED_SUMMARY_KEYS
            }
            return {**dict(list(ordinary.items())[:10]), **reserved}
        return {"type": type(result).__name__, "repr": str(result)[:200]}

    def _summarize_output(self, output: Any) -> Any:
        """Summarize output data."""
        if self.detail_level == "minimal":
            return {"type": type(output).__name__}
        elif self.detail_level == "standard":
            return self._sample_data(output)
        else:  # full
            return output

    def _infer_schema(self, data: Any) -> Dict:
        """Infer schema from data."""
        if isinstance(data, dict):
            return {k: type(v).__name__ for k, v in list(data.items())[:5]}
        elif isinstance(data, list) and data:
            return {
                "type": "list",
                "element_type": type(data[0]).__name__,
                "count": len(data),
            }
        return {"type": type(data).__name__}

    def _sample_data(self, data: Any) -> Any:
        """Take sample of data for storage."""
        if isinstance(data, list):
            return data[:3] if len(data) > 3 else data
        elif isinstance(data, dict):
            return {k: v for k, v in list(data.items())[:5]}
        return data

    def _calculate_duration(self, start_iso: str, end_iso: str) -> int:
        """Calculate duration in milliseconds."""
        # parse_iso, not fromisoformat: a session started before the timezone fix has a
        # naive start and an aware end, and subtracting those raises.
        start = parse_iso(start_iso)
        end = parse_iso(end_iso)
        return int((end - start).total_seconds() * 1000)

    def _event_to_action(self, event: Dict) -> Dict:
        """
        Convert database event to file-based action format.

        Maps event types to action types using the mapping table:
        - lifecycle -> execute
        - tool_call -> query
        - decision -> decision
        - transformation -> analyze
        - log -> read
        """
        # Event type to action type mapping
        action_type_map = {
            "lifecycle": "execute",
            "tool_call": "query",
            "decision": "decision",
            "transformation": "analyze",
            "log": "read",
            "cache_hit": "query",
            "validation": "execute",
            "database_query": "query",
        }

        # Determine tool name from event
        tool = self._map_tool_name(event["event_name"], event.get("details", {}))

        # Determine if read-only
        read_only = event["event_type"] in ["lifecycle", "log", "cache_hit"]

        # Build action
        action = {
            # Emit the stored value as an aware ISO string, unchanged. This used to append
            # "Z" whenever the value did not already end in one, which was correct while
            # the tracker wrote NAIVE timestamps and became wrong the moment it wrote aware
            # ones: "...+00:00" became "...+00:00Z", two timezone designators, which
            # datetime.fromisoformat rejects. The identical defect was fixed in
            # file_writer.py; this JSONL sink was missed, so the action log has been
            # unparseable since. Found by an open-ended review of the gap remediations.
            "timestamp": parse_iso(event["timestamp"]).isoformat(),
            "action_id": event["sequence_number"],
            "type": action_type_map.get(event["event_type"], "execute"),
            "tool": tool,
            "status": "success",  # Default to success; can be overridden by details
            "duration_ms": event.get("details", {}).get("duration_ms", 0),
            "details": event.get("details", {}),
            "files_affected": [],
            "read_only": read_only,
            "database_event_id": event["event_id"],
        }

        # Add entity links if present
        if self.current_session and self.current_session.get("entity_links"):
            recent_links = [
                {
                    "entity_table": link["entity_table"],
                    "entity_id": link["entity_id"],
                    "link_type": link["link_type"],
                }
                for link in self.current_session["entity_links"][-5:]  # Last 5 links
            ]
            if recent_links:
                action["entity_links"] = recent_links

        return action

    def _map_tool_name(self, event_name: str, details: Dict) -> str:
        """Map event name to tool name for file-based action."""
        # MicroGrow-specific tool mapping
        if "kegg" in event_name.lower():
            return "KEGGPathwayAPI"
        elif "biocyc" in event_name.lower():
            return "BioCycAPI"
        elif "ncbi" in event_name.lower() or "genome" in event_name.lower():
            return "NCBIGenomeAPI"
        elif "chebi" in event_name.lower():
            return "ChEBIAPI"
        elif "equilibrator" in event_name.lower():
            return "EquilibratorAPI"
        elif "media" in event_name.lower() and "optimization" in event_name.lower():
            return "MediaOptimizationAgent"
        elif "media" in event_name.lower() and "formulation" in event_name.lower():
            return "MediaFormulationAgent"
        elif "growth" in event_name.lower() and "prediction" in event_name.lower():
            return "GrowthPredictionAgent"
        elif "pathway" in event_name.lower():
            return "PathwayAnalysisAgent"
        elif "literature" in event_name.lower() or "evidence" in event_name.lower():
            return "LiteratureAgent"
        # Generic tool mappings (fallback from PFASCommunityAgents)
        elif "pubchem" in event_name.lower():
            return "PubChemAPI"
        elif "pubmed" in event_name.lower():
            return "PubMedAPI"
        elif "duckdb" in event_name.lower() or "database" in event_name.lower():
            return "DuckDB"
        elif "chemistry" in event_name.lower():
            return "ChemistryAgent"
        elif "sql" in event_name.lower():
            return "SQLAgent"
        elif "media" in event_name.lower():
            return "MediaAgent"
        elif event_name in ["agent_start", "agent_end"]:
            return "AgentExecution"
        elif "calculation" in event_name.lower() or "bcf" in event_name.lower():
            return "ChemicalCalculation"
        elif "aggregate" in event_name.lower() or "transform" in event_name.lower():
            return "DataAggregation"
        elif "decision" in event_name.lower() or "route" in event_name.lower():
            return "AgentRouter"
        elif "template" in event_name.lower():
            return "SQLTemplateMatch"
        else:
            # Default: use event name as tool name
            return event_name

    def _flush_session_events(self, session: Dict):
        """Insert exactly THIS session's events (#74 concurrency bug 1).

        The predecessor flushed a shared instance-level buffer, so whichever
        thread ended its session first also inserted every OTHER live
        session's in-progress events — before their session rows existed,
        violating the sessions FK (loud since #482; silent corruption
        before). session["events"] is thread-owned via the thread-local
        current_session, so no lock is needed and a failure raises into the
        session that actually owns the data.
        """
        if not session["events"]:
            return
        with self._db_write_lock:
            self._flush_session_events_locked(session)

    def _flush_session_events_locked(self, session: Dict):
        conn = duckdb.connect(str(self.db_path))
        try:
            conn.executemany(
                """
                INSERT INTO provenance_events
                (event_id, session_id, event_type, event_name, timestamp, sequence_number, details)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        e["event_id"],
                        e["session_id"],
                        e["event_type"],
                        e["event_name"],
                        e["timestamp"],
                        e["sequence_number"],
                        json.dumps(e["details"], default=json_default),
                    )
                    for e in session["events"]
                ],
            )
            conn.commit()
        finally:
            conn.close()

    def _persist_session_to_db(self, session: Dict):
        """Persist session to DuckDB (serialized per tracker; see init)."""
        with self._db_write_lock:
            self._persist_session_to_db_locked(session)

    def _persist_session_to_db_locked(self, session: Dict):
        try:
            conn = duckdb.connect(str(self.db_path))
            try:
                # Insert session record FIRST (so events can reference it)
                conn.execute(
                    """
                    INSERT INTO provenance_sessions
                    (session_id, agent_type, query, kwargs, user_context, start_time, end_time,
                     duration_ms, success, result_summary, error_message, python_version,
                     dependencies, db_path, parent_session_id, depth)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    [
                        session["session_id"],
                        session["agent_type"],
                        session["query"],
                        json.dumps(session["kwargs"], default=json_default),
                        json.dumps(session.get("user_context", {}), default=json_default),
                        session["start_time"],
                        session["end_time"],
                        session["duration_ms"],
                        session["success"],
                        json.dumps(session.get("result_summary"), default=json_default),
                        session.get("error_message"),
                        session["environment"]["python_version"],
                        json.dumps(session["environment"]["dependencies"], default=json_default),
                        str(self.db_path),
                        session.get("parent_session_id"),
                        session["depth"],
                    ],
                )

                # Commit session so events can reference it
                conn.commit()
                conn.close()

                # Now insert this session's events (valid FK; ONLY this
                # session's — see _flush_session_events)
                self._flush_session_events_locked(session)  # already hold the lock

                # Reopen connection for remaining inserts
                conn = duckdb.connect(str(self.db_path))

                # Insert tool calls
                for call in session["tool_calls"]:
                    conn.execute(
                        """
                        INSERT INTO provenance_tool_calls
                        (call_id, session_id, event_id, tool_type, tool_name, input_params,
                         output_data, call_time, duration_ms, cache_hit, success, error_message)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        [
                            call["call_id"],
                            call["session_id"],
                            None,  # event_id will be linked later if needed
                            call["tool_type"],
                            call["tool_name"],
                            json.dumps(call["input_params"], default=json_default),
                            json.dumps(call.get("output_data"), default=json_default),
                            call["call_time"],
                            call.get("duration_ms"),
                            call.get("cache_hit", False),
                            call.get("success", True),
                            call.get("error_message"),
                        ],
                    )

                # Insert decisions
                for dec in session["decisions"]:
                    conn.execute(
                        """
                        INSERT INTO provenance_decisions
                        (decision_id, session_id, event_id, decision_type, decision_point,
                         input_values, branch_taken, branches_available, reason, timestamp)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        [
                            dec["decision_id"],
                            dec["session_id"],
                            None,  # event_id
                            dec["decision_type"],
                            dec["decision_point"],
                            json.dumps(dec["input_values"], default=json_default),
                            dec["branch_taken"],
                            json.dumps(dec["branches_available"], default=json_default),
                            dec["reason"],
                            dec["timestamp"],
                        ],
                    )

                # Insert transformations
                for trans in session["transformations"]:
                    conn.execute(
                        """
                        INSERT INTO provenance_transformations
                        (transformation_id, session_id, event_id, transformation_type,
                         transformation_name, input_schema, input_sample, output_schema,
                         output_sample, method, parameters, timestamp, duration_ms)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        [
                            trans["transformation_id"],
                            trans["session_id"],
                            None,  # event_id
                            trans["transformation_type"],
                            trans["transformation_name"],
                            json.dumps(trans["input_schema"], default=json_default),
                            json.dumps(trans["input_sample"], default=json_default),
                            json.dumps(trans["output_schema"], default=json_default),
                            json.dumps(trans["output_sample"], default=json_default),
                            trans["method"],
                            json.dumps(trans["parameters"], default=json_default),
                            trans["timestamp"],
                            trans.get("duration_ms"),
                        ],
                    )

                # Insert entity links
                for link in session["entity_links"]:
                    conn.execute(
                        """
                        INSERT INTO provenance_entity_links
                        (session_id, event_id, entity_table, entity_id, link_type, timestamp)
                        VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        [
                            session["session_id"],
                            None,  # event_id
                            link["entity_table"],
                            link["entity_id"],
                            link["link_type"],
                            link["timestamp"],
                        ],
                    )

                conn.commit()
            finally:
                conn.close()
        except Exception:
            # #74 root cause B: this except used to swallow EVERY child-table
            # insert failure to a print — the production DB accumulated
            # sessions and events while all four child tables silently stayed
            # at zero. A provenance writer that fails silently records the
            # absence of a record as success. The JSON manifest (written by
            # our caller) still preserves the payload for forensics; the
            # failure itself must surface.
            raise

    def _write_manifest(self, session: Dict):
        """Write JSON manifest to file."""
        try:
            manifest_path = self.manifest_dir / f"{session['session_id']}.json"

            # Exclude file-based storage fields from JSON manifest
            excluded_keys = [
                "events",
                "tool_calls",
                "decisions",
                "transformations",
                "entity_links",
                "file_session_dir",  # Path object - not JSON serializable
                "file_session_name",  # Duplicate of session dir name
                "file_actions",  # Actions are written to JSONL separately
            ]

            manifest = {
                "manifest_version": "1.0",
                "session": {k: v for k, v in session.items() if k not in excluded_keys},
                "environment": session["environment"],
                "execution_trace": session["events"],
                "tool_calls": session["tool_calls"],
                "decisions": session["decisions"],
                "transformations": session["transformations"],
                "entity_links": session["entity_links"],
            }

            with open(manifest_path, "w") as f:
                json.dump(manifest, f, indent=2, default=json_default)
        except (OSError, TypeError, ValueError) as error:
            report_degraded_operation(
                "provenance.write_manifest", error,
                session_id=session["session_id"],
            )


# Global tracker instance
#: One tracker per RESOLVED database path (#74). The previous single-slot
#: global ignored db_path after the first call, so the first agent
#: constructed in a process pinned the tracker's database for everyone —
#: order-dependently: a test agent could pin a tmp DB under production
#: intent, or tests could inherit a production-pinned tracker and write to
#: it (the exact incident class of 2026-08-10).
_trackers: dict[Path, ProvenanceTracker] = {}
_trackers_lock = threading.Lock()

#: The repo's real session store — reserved for the PRODUCTION default path.
#: Non-default DBs (tests, scratch) keep manifests beside themselves; routing
#: every path here littered the tracked store with test-session JSON (#74).
REPO_MANIFEST_DIR = Path(".claude/provenance")
_DEFAULT_DB = Path("data/processed/microgrow.duckdb")


def get_tracker(db_path: Optional[Path] = None) -> ProvenanceTracker:
    """The shared tracker for ``db_path`` (default: the production DB).

    Same resolved path -> same instance, so sessions against one database
    share a tracker (and its thread-local session context); different paths
    never share one.
    """
    resolved = Path(db_path or _DEFAULT_DB).resolve()
    with _trackers_lock:
        if resolved not in _trackers:
            manifest_dir = (
                REPO_MANIFEST_DIR
                if resolved == _DEFAULT_DB.resolve()
                else resolved.parent / "provenance_manifests"
            )
            _trackers[resolved] = ProvenanceTracker(resolved, manifest_dir)
        return _trackers[resolved]
