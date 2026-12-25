"""
Parallel skill execution engine.

Features:
- Dependency resolution (topological sort)
- Parallel execution for independent skills
- Progress tracking
- Error isolation (one failure doesn't block others)
- Result aggregation
"""

from typing import Any, Dict, List, Tuple, Set, Optional
from concurrent.futures import ThreadPoolExecutor, as_completed
import time
from collections import defaultdict, deque

from microgrowagents.skills.base_skill import BaseSkill
from microgrowagents.failures import report_degraded_operation


class ParallelSkillExecutor:
    """
    Execute multiple skills in parallel following superpowers patterns.

    Features:
    - Dependency resolution (topological sort)
    - Parallel execution for independent skills
    - Progress tracking
    - Error isolation (one failure doesn't block others)
    - Result aggregation

    Examples:
        >>> executor = ParallelSkillExecutor()
        >>> # Define tasks (skill, params)
        >>> tasks = [
        ...     (skill1, {"param": "value1"}),
        ...     (skill2, {"param": "value2"}),
        ... ]
        >>> results = executor.execute_batch(tasks)
    """

    def __init__(self, max_workers: int = 4):
        """
        Initialize executor.

        Args:
            max_workers: Maximum number of parallel workers
        """
        self.max_workers = max_workers
        self._progress_callbacks: list = []

    def add_progress_callback(self, callback):
        """
        Add progress callback function.

        Args:
            callback: Function to call with progress updates
        """
        self._progress_callbacks.append(callback)

    def execute_batch(
        self,
        tasks: List[Tuple[BaseSkill, Dict[str, Any]]],
        fail_fast: bool = False,
    ) -> Dict[str, Any]:
        """
        Execute skills in parallel where possible.

        Args:
            tasks: List of (skill, params) tuples
            fail_fast: Stop execution on first error

        Returns:
            Aggregated results dictionary

        Examples:
            >>> executor = ParallelSkillExecutor()
            >>> results = executor.execute_batch([
            ...     (skill1, {"param": "value"}),
            ... ])
            >>> "results" in results
            True
        """
        if not tasks:
            return {
                "success": True,
                "results": [],
                "summary": {
                    "total_tasks": 0,
                    "completed": 0,
                    "failed": 0,
                    "skipped": 0,
                },
            }

        start_time = time.time()

        # Build dependency graph
        dependency_graph = self._build_dependency_graph(tasks)

        # Resolve execution order
        execution_plan = self._resolve_dependencies(dependency_graph, len(tasks))

        if execution_plan is None:
            return {
                "success": False,
                "error": "Circular dependency detected",
            }

        # Execute in batches (parallel within batch, sequential between batches)
        all_results = []
        failed_count = 0
        completed_count = 0
        skipped_count = 0

        for batch_idx, batch in enumerate(execution_plan):
            self._notify_progress(
                f"Executing batch {batch_idx + 1}/{len(execution_plan)} ({len(batch)} tasks)"
            )

            # Execute batch in parallel
            batch_results = self._execute_batch_parallel(
                [tasks[i] for i in batch],
                batch_idx,
            )

            # Process results
            for result in batch_results:
                all_results.append(result)

                if result.get("success"):
                    completed_count += 1
                else:
                    failed_count += 1

                    if fail_fast:
                        # Skip remaining tasks
                        skipped_count = len(tasks) - len(all_results)
                        break

            if fail_fast and failed_count > 0:
                break

        elapsed_time = time.time() - start_time

        return {
            "success": failed_count == 0,
            "results": all_results,
            "summary": {
                "total_tasks": len(tasks),
                "completed": completed_count,
                "failed": failed_count,
                "skipped": skipped_count,
                "execution_time": elapsed_time,
                "batches": len(execution_plan),
            },
        }

    def _build_dependency_graph(
        self,
        tasks: List[Tuple[BaseSkill, Dict[str, Any]]],
    ) -> Dict[int, Set[int]]:
        """
        Build dependency graph from tasks.

        Args:
            tasks: List of tasks

        Returns:
            Dependency graph (task_idx -> set of dependent task indices)
        """
        # For now, simplified: check if skills support parallel
        # Real implementation would parse actual dependencies from metadata
        graph = defaultdict(set)

        for i, (skill, _) in enumerate(tasks):
            metadata = skill.get_metadata()

            # Check dependencies
            deps = metadata.dependencies

            # Find tasks that match dependencies (simplified)
            for j, (other_skill, _) in enumerate(tasks):
                if i == j:
                    continue

                other_metadata = other_skill.get_metadata()

                # If this skill depends on other skill
                if other_metadata.name in deps:
                    graph[i].add(j)

        return graph

    def _resolve_dependencies(
        self,
        graph: Dict[int, Set[int]],
        num_tasks: int,
    ) -> Optional[List[List[int]]]:
        """
        Resolve dependencies using topological sort.

        Returns batches of tasks that can run in parallel.

        Args:
            graph: Dependency graph
            num_tasks: Total number of tasks

        Returns:
            List of batches (each batch is list of task indices)
            or None if circular dependency detected
        """
        # Calculate in-degree for each node
        in_degree: dict[int, int] = defaultdict(int)
        # Include ALL tasks, not just those in graph
        all_nodes = set(range(num_tasks))

        for deps in graph.values():
            for dep in deps:
                in_degree[dep] += 1

        # Find nodes with no dependencies
        queue = deque([node for node in all_nodes if in_degree[node] == 0])

        batches = []
        processed = 0

        while queue:
            # Current batch: all nodes with no remaining dependencies
            current_batch = list(queue)
            queue.clear()

            if current_batch:
                batches.append(current_batch)
                processed += len(current_batch)

            # Process current batch and update in-degrees
            for node in current_batch:
                # Find nodes that depend on this node
                for other_node in all_nodes:
                    if node in graph.get(other_node, set()):
                        in_degree[other_node] -= 1

                        if in_degree[other_node] == 0:
                            queue.append(other_node)

        # Check for circular dependencies
        if processed != len(all_nodes):
            return None

        return batches

    def _execute_batch_parallel(
        self,
        batch_tasks: List[Tuple[BaseSkill, Dict[str, Any]]],
        batch_idx: int,
    ) -> List[Dict[str, Any]]:
        """
        Execute a batch of tasks in parallel.

        Args:
            batch_tasks: List of (skill, params) for this batch
            batch_idx: Batch index

        Returns:
            List of results
        """
        results = []

        # Use thread pool for parallel execution
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            # Submit all tasks
            future_to_task = {}

            for task_idx, (skill, params) in enumerate(batch_tasks):
                future = executor.submit(self._execute_single_task, skill, params)
                future_to_task[future] = (task_idx, skill, params)

            # Collect results as they complete
            for future in as_completed(future_to_task):
                task_idx, skill, params = future_to_task[future]

                try:
                    result = future.result()
                    result["task_idx"] = task_idx
                    result["skill_name"] = skill.get_metadata().name
                    results.append(result)

                except Exception as e:
                    # Error isolation: one failure doesn't block others
                    results.append({
                        "success": False,
                        "error": f"Task execution error: {str(e)}",
                        "task_idx": task_idx,
                        "skill_name": skill.get_metadata().name,
                    })

        return results

    def _execute_single_task(
        self,
        skill: BaseSkill,
        params: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Execute a single skill task.

        Args:
            skill: Skill instance
            params: Parameters

        Returns:
            Result dictionary
        """
        start_time = time.time()

        try:
            result = skill.execute(**params)
            result["execution_time"] = time.time() - start_time
            return result

        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "execution_time": time.time() - start_time,
            }

    def _notify_progress(self, message: str):
        """
        Notify progress callbacks.

        Args:
            message: Progress message
        """
        for callback in self._progress_callbacks:
            try:
                callback(message)
            except Exception as error:
                # Ignore callback errors
                report_degraded_operation(
                    "skills.progress_callback", error, message=message
                )
