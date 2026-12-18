"""AST-based static analyzer for Python typing, paradigm, complexity, and naming hygiene."""

from __future__ import annotations

import ast
from typing import Literal

from app.schemas.api_schemas import AstAnalysisReport, AstDiagnosticFinding

ALLOWED_COORDINATE_NAMES = frozenset({"i", "j"})
OOP_SIGNAL_KEYWORDS = frozenset(
    {
        "lru",
        "lfu",
        "trie",
        "design",
        "cache",
        "rate limiter",
        "iterator",
        "stack",
        "queue",
        "hash map",
        "hash set",
        "codec",
        "twitter",
        "browser history",
        "median finder",
        "union find",
        "disjoint set",
    }
)
FUNCTIONAL_CALL_NAMES = frozenset(
    {"map", "filter", "reduce", "partial", "lru_cache", "cache", "wraps", "chain", "groupby"}
)
MEMOIZATION_DECORATORS = frozenset({"lru_cache", "cache", "memoize"})
AUXILIARY_COLLECTION_TYPES = {
    "dict": "Hash Map (dict)",
    "defaultdict": "Default Hash Map (defaultdict)",
    "Counter": "Frequency Map (Counter)",
    "OrderedDict": "Ordered Hash Map (OrderedDict)",
    "set": "Hash Set (set)",
    "frozenset": "Immutable Set (frozenset)",
    "deque": "Double-Ended Queue (deque)",
    "heapq": "Heap / Priority Queue (heapq)",
    "heappush": "Heap / Priority Queue (heapq)",
    "heappop": "Heap / Priority Queue (heapq)",
    "heapify": "Heap / Priority Queue (heapq)",
    "lru_cache": "Memoization Table (lru_cache)",
    "cache": "Memoization Table (cache)",
}


def _extract_called_name(call_node: ast.Call) -> str:
    """Resolve the leaf function or attribute name from an AST call expression."""

    if isinstance(call_node.func, ast.Name):
        return call_node.func.id
    if isinstance(call_node.func, ast.Attribute):
        return call_node.func.attr
    return ""


def _decorator_matches(decorator_node: ast.expr, target_names: frozenset[str]) -> bool:
    """Check whether a decorator AST node matches any identifier in target_names."""

    if isinstance(decorator_node, ast.Name):
        return decorator_node.id in target_names
    if isinstance(decorator_node, ast.Attribute):
        return decorator_node.attr in target_names
    if isinstance(decorator_node, ast.Call):
        return _decorator_matches(decorator_node.func, target_names)
    return False


def _node_uses_modern_typing(annotation_node: ast.AST | None) -> bool:
    """Detect Python 3.10+ union syntax (`|`) or PEP 585 built-in generics (`list[int]`)."""

    if annotation_node is None:
        return False
    for child_node in ast.walk(annotation_node):
        if isinstance(child_node, ast.BinOp) and isinstance(child_node.op, ast.BitOr):
            return True
        if (
            isinstance(child_node, ast.Subscript)
            and isinstance(child_node.value, ast.Name)
            and child_node.value.id in {"list", "dict", "set", "tuple", "frozenset"}
        ):
            return True
    return False


def _measure_max_loop_depth(body_nodes: list[ast.stmt], current_depth: int = 0) -> int:
    """Recursively measure the maximum nested loop depth across statements."""

    maximum_depth = current_depth
    for statement in body_nodes:
        if isinstance(statement, (ast.For, ast.AsyncFor, ast.While)):
            nested_depth = _measure_max_loop_depth(statement.body, current_depth + 1)
            else_depth = _measure_max_loop_depth(statement.orelse, current_depth)
            maximum_depth = max(maximum_depth, nested_depth, else_depth)
        elif isinstance(statement, (ast.If, ast.With, ast.AsyncWith, ast.Match)):
            child_bodies: list[list[ast.stmt]] = []
            if hasattr(statement, "body"):
                child_bodies.append(statement.body)
            if hasattr(statement, "orelse"):
                child_bodies.append(statement.orelse)
            if isinstance(statement, ast.Match):
                child_bodies.extend(case_item.body for case_item in statement.cases)
            for child_body in child_bodies:
                maximum_depth = max(
                    maximum_depth, _measure_max_loop_depth(child_body, current_depth)
                )
        elif isinstance(statement, ast.Try):
            for try_branch in (
                statement.body,
                statement.orelse,
                statement.finalbody,
                *[handler.body for handler in statement.handlers],
            ):
                maximum_depth = max(
                    maximum_depth, _measure_max_loop_depth(try_branch, current_depth)
                )
    return maximum_depth


def _detect_loop_halving_pattern(syntax_tree: ast.AST) -> bool:
    """Detect binary-search or divide-and-conquer halving inside loops."""

    for node in ast.walk(syntax_tree):
        if isinstance(node, ast.While):
            for inner_node in ast.walk(node):
                if isinstance(inner_node, ast.BinOp) and isinstance(
                    inner_node.op, (ast.FloorDiv, ast.RShift)
                ):
                    return True
                if (
                    isinstance(inner_node, ast.AugAssign)
                    and isinstance(inner_node.op, (ast.FloorDiv, ast.RShift))
                ):
                    return True
    return False


def _detect_sorting_call(syntax_tree: ast.AST) -> bool:
    """Detect invocations of `sorted(...)` or `.sort(...)`."""

    for node in ast.walk(syntax_tree):
        if isinstance(node, ast.Call) and _extract_called_name(node) in {"sorted", "sort"}:
            return True
    return False


def _estimate_time_complexity(
    max_loop_depth: int,
    has_sorting: bool,
    has_halving_loop: bool,
    uses_recursion: bool,
    recursive_branching_factor: int,
    uses_memoization: bool,
) -> str:
    """Estimate asymptotic Big-O time complexity using AST heuristics."""

    if uses_recursion and recursive_branching_factor >= 2 and not uses_memoization:
        return "O(2^n)"
    if uses_recursion and uses_memoization:
        return "O(n * state)" if max_loop_depth >= 1 else "O(n)"
    if max_loop_depth >= 3:
        return f"O(n^{max_loop_depth})"
    if max_loop_depth == 2:
        return "O(n^2)"
    if max_loop_depth == 1 and has_halving_loop and not has_sorting:
        return "O(log n)"
    if has_sorting:
        return "O(n log n)"
    if max_loop_depth == 1:
        return "O(n)"
    if uses_recursion:
        return "O(n)"
    return "O(1)"


def _estimate_space_complexity(
    auxiliary_structures: list[str],
    uses_recursion: bool,
    uses_memoization: bool,
    allocates_nested_matrix: bool,
    has_comprehension_or_list_growth: bool,
) -> str:
    """Estimate auxiliary Big-O space complexity."""

    if allocates_nested_matrix:
        return "O(n * m)"
    if uses_memoization or auxiliary_structures or has_comprehension_or_list_growth:
        return "O(n)"
    if uses_recursion:
        return "O(h) call stack"
    return "O(1)"


def _collect_single_letter_variables(syntax_tree: ast.AST) -> list[str]:
    """Flag single-letter identifiers outside `i`/`j` 2D-matrix coordinate loops."""

    warnings: list[str] = []
    seen_warnings: set[str] = set()

    for node in ast.walk(syntax_tree):
        if isinstance(node, ast.FunctionDef):
            all_args = [
                *node.args.posonlyargs,
                *node.args.args,
                *node.args.kwonlyargs,
            ]
            for argument in all_args:
                if len(argument.arg) == 1 and argument.arg not in ALLOWED_COORDINATE_NAMES:
                    warning_text = (
                        f"Line {argument.lineno}: parameter '{argument.arg}' is single-letter; "
                        "prefer a descriptive name."
                    )
                    if warning_text not in seen_warnings:
                        seen_warnings.add(warning_text)
                        warnings.append(warning_text)
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                if (
                    isinstance(target, ast.Name)
                    and len(target.id) == 1
                    and target.id not in ALLOWED_COORDINATE_NAMES
                ):
                    warning_text = (
                        f"Line {target.lineno}: variable '{target.id}' is single-letter; "
                        "use a self-documenting name."
                    )
                    if warning_text not in seen_warnings:
                        seen_warnings.add(warning_text)
                        warnings.append(warning_text)
    return warnings[:10]


def analyze_python_solution(
    source_code: str,
    problem_title: str = "",
    problem_tags: list[str] | None = None,
) -> AstAnalysisReport:
    """Inspect Python source code via `ast` and produce typing, paradigm, and Big-O feedback."""

    stripped_code = source_code.strip()
    if not stripped_code:
        return AstAnalysisReport(
            syntax_valid=False,
            syntax_error_message="Source code is empty.",
            typing_style="Dynamically Typed",
            typing_score=0,
            detected_paradigm="Procedural",
            findings=[
                AstDiagnosticFinding(
                    category="quality",
                    severity="warning",
                    title="Empty solution",
                    explanation="No Python code was provided for analysis.",
                    recommendation="Implement the required function with full type annotations.",
                )
            ],
        )

    try:
        syntax_tree = ast.parse(source_code)
    except SyntaxError as syntax_error:
        return AstAnalysisReport(
            syntax_valid=False,
            syntax_error_message=f"Line {syntax_error.lineno}: {syntax_error.msg}",
            typing_style="Dynamically Typed",
            typing_score=0,
            detected_paradigm="Procedural",
            findings=[
                AstDiagnosticFinding(
                    category="quality",
                    severity="warning",
                    line_number=syntax_error.lineno,
                    title="Python syntax error",
                    explanation=str(syntax_error.msg),
                    recommendation="Resolve the syntax error before submitting for AST evaluation.",
                )
            ],
        )

    findings: list[AstDiagnosticFinding] = []
    function_nodes = [
        node
        for node in ast.walk(syntax_tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    ]
    class_nodes = [node for node in ast.walk(syntax_tree) if isinstance(node, ast.ClassDef)]

    # --- 1. Typing style analysis ---
    total_functions = len(function_nodes)
    fully_typed_functions = 0
    total_parameters = 0
    typed_parameters = 0
    uses_modern_annotations = False

    for function_node in function_nodes:
        relevant_params = [
            parameter
            for parameter in [
                *function_node.args.posonlyargs,
                *function_node.args.args,
                *function_node.args.kwonlyargs,
            ]
            if parameter.arg not in {"self", "cls"}
        ]
        annotated_param_count = 0
        for parameter in relevant_params:
            total_parameters += 1
            if parameter.annotation is not None:
                typed_parameters += 1
                annotated_param_count += 1
                if _node_uses_modern_typing(parameter.annotation):
                    uses_modern_annotations = True

        has_return_annotation = function_node.returns is not None
        if has_return_annotation and _node_uses_modern_typing(function_node.returns):
            uses_modern_annotations = True

        if has_return_annotation and annotated_param_count == len(relevant_params):
            fully_typed_functions += 1
        elif not has_return_annotation:
            findings.append(
                AstDiagnosticFinding(
                    category="typing",
                    severity="suggestion",
                    line_number=function_node.lineno,
                    title=f"Missing return type annotation on '{function_node.name}'",
                    explanation=(
                        "Top-tier Python interviewers expect explicit return type hints "
                        "to clarify contracts and edge cases (such as `None` or `int | None`)."
                    ),
                    recommendation=f"Add `-> <ReturnType>` to `def {function_node.name}(...)`.",
                )
            )

    typed_param_ratio = (
        round(typed_parameters / total_parameters, 2) if total_parameters > 0 else 1.0
    )
    return_ratio = fully_typed_functions / total_functions if total_functions > 0 else 0.0
    typing_score = (
        round((typed_param_ratio * 0.6 + return_ratio * 0.4) * 100)
        if total_functions > 0
        else 0
    )

    typing_style: Literal["Statically Typed", "Partially Typed", "Dynamically Typed"]
    if typing_score >= 85:
        typing_style = "Statically Typed"
    elif typing_score >= 30:
        typing_style = "Partially Typed"
    else:
        typing_style = "Dynamically Typed"

    if typing_style != "Statically Typed" and total_functions > 0:
        findings.append(
            AstDiagnosticFinding(
                category="typing",
                severity="info",
                title="Adopt Google-style static type annotations",
                explanation=(
                    f"Detected {typing_style} Python ({typing_score}% annotation coverage). "
                    "Use PEP 585/604 annotations such as `list[int]` and `int | None`."
                ),
                recommendation="Annotate every parameter and return type for interview clarity.",
            )
        )

    # --- 2. Programming paradigm analysis ---
    custom_data_classes = [
        class_node for class_node in class_nodes if class_node.name != "Solution"
    ]
    uses_encapsulation = any(
        isinstance(node, ast.Attribute)
        and isinstance(node.value, ast.Name)
        and node.value.id == "self"
        for node in ast.walk(syntax_tree)
    )
    uses_comprehensions = any(
        isinstance(node, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp))
        for node in ast.walk(syntax_tree)
    )
    uses_generators = any(
        isinstance(node, (ast.Yield, ast.YieldFrom)) for node in ast.walk(syntax_tree)
    )
    uses_lambdas = any(isinstance(node, ast.Lambda) for node in ast.walk(syntax_tree))
    uses_functional_calls = any(
        isinstance(node, ast.Call) and _extract_called_name(node) in FUNCTIONAL_CALL_NAMES
        for node in ast.walk(syntax_tree)
    )

    has_oop = bool(custom_data_classes) or (bool(class_nodes) and uses_encapsulation)
    has_functional = (
        uses_comprehensions or uses_generators or uses_lambdas or uses_functional_calls
    )
    has_procedural = bool(function_nodes) and not has_oop

    paradigm_evidence: list[str] = []
    if custom_data_classes:
        class_names = ", ".join(class_node.name for class_node in custom_data_classes)
        paradigm_evidence.append(f"Defines custom classes: {class_names}")
    if uses_encapsulation:
        paradigm_evidence.append("Uses instance state encapsulation via `self` attributes")
    if uses_comprehensions:
        paradigm_evidence.append("Uses comprehensions or generator expressions")
    if uses_generators:
        paradigm_evidence.append("Uses lazy generators (`yield` / `yield from`)")
    if uses_functional_calls or uses_lambdas:
        paradigm_evidence.append("Uses functional helpers (`lambda`, `map`, `filter`, `functools`)")
    if not paradigm_evidence:
        paradigm_evidence.append("Straight-line control flow with imperative statements")

    detected_paradigm: Literal[
        "Procedural",
        "Object-Oriented",
        "Functional",
        "Hybrid (OOP + Functional)",
        "Hybrid (Procedural + Functional)",
        "Hybrid (Procedural + OOP)",
    ]
    if has_oop and has_functional:
        detected_paradigm = "Hybrid (OOP + Functional)"
    elif has_oop:
        detected_paradigm = "Object-Oriented"
    elif has_procedural and has_functional:
        detected_paradigm = "Hybrid (Procedural + Functional)"
    elif has_functional:
        detected_paradigm = "Functional"
    else:
        detected_paradigm = "Procedural"

    combined_problem_context = f"{problem_title} {' '.join(problem_tags or [])}".lower()
    oop_recommendation: str | None = None
    if not custom_data_classes and any(
        keyword in combined_problem_context for keyword in OOP_SIGNAL_KEYWORDS
    ):
        oop_recommendation = (
            "This problem involves stateful or custom data-structure semantics. "
            "Consider defining explicit helper classes (such as a node class or encapsulated "
            "service class) to make invariants and methods easy to reason about in interviews."
        )
        findings.append(
            AstDiagnosticFinding(
                category="paradigm",
                severity="suggestion",
                title="Consider an Object-Oriented design",
                explanation=oop_recommendation,
                recommendation=(
                    "Encapsulate internal state (`__init__`) and separate public operations "
                    "into typed methods with clear invariants."
                ),
            )
        )

    # --- 3. Complexity & auxiliary structures analysis ---
    max_loop_depth = 0
    for function_node in function_nodes:
        max_loop_depth = max(max_loop_depth, _measure_max_loop_depth(function_node.body))
    if not function_nodes:
        max_loop_depth = _measure_max_loop_depth(syntax_tree.body)

    uses_recursion = False
    recursive_branching_factor = 0
    uses_memoization = False

    for function_node in function_nodes:
        if any(
            _decorator_matches(decorator, MEMOIZATION_DECORATORS)
            for decorator in function_node.decorator_list
        ):
            uses_memoization = True
        self_calls = sum(
            1
            for inner_node in ast.walk(function_node)
            if isinstance(inner_node, ast.Call)
            and _extract_called_name(inner_node) == function_node.name
        )
        if self_calls > 0:
            uses_recursion = True
            recursive_branching_factor = max(recursive_branching_factor, self_calls)

    detected_structures: list[str] = []
    seen_structures: set[str] = set()
    allocates_nested_matrix = False
    has_list_growth = False

    for node in ast.walk(syntax_tree):
        if isinstance(node, ast.Call):
            called_name = _extract_called_name(node)
            if called_name in AUXILIARY_COLLECTION_TYPES:
                structure_label = AUXILIARY_COLLECTION_TYPES[called_name]
                if structure_label not in seen_structures:
                    seen_structures.add(structure_label)
                    detected_structures.append(structure_label)
            if called_name == "append":
                has_list_growth = True
        elif isinstance(node, ast.DictComp):
            if "Hash Map (dict)" not in seen_structures:
                seen_structures.add("Hash Map (dict)")
                detected_structures.append("Hash Map (dict)")
        elif isinstance(node, ast.SetComp):
            if "Hash Set (set)" not in seen_structures:
                seen_structures.add("Hash Set (set)")
                detected_structures.append("Hash Set (set)")
        elif isinstance(node, ast.Dict):
            if "Hash Map (dict)" not in seen_structures:
                seen_structures.add("Hash Map (dict)")
                detected_structures.append("Hash Map (dict)")
        elif isinstance(node, ast.Set):
            if "Hash Set (set)" not in seen_structures:
                seen_structures.add("Hash Set (set)")
                detected_structures.append("Hash Set (set)")
        elif isinstance(node, ast.ListComp) and any(
            isinstance(inner_elt, ast.ListComp)
            or (
                isinstance(inner_elt, ast.BinOp)
                and isinstance(inner_elt.op, ast.Mult)
                and isinstance(inner_elt.left, ast.List)
            )
            for inner_elt in ast.walk(node.elt)
        ):
            allocates_nested_matrix = True

    has_sorting = _detect_sorting_call(syntax_tree)
    has_halving_loop = _detect_loop_halving_pattern(syntax_tree)
    estimated_time = _estimate_time_complexity(
        max_loop_depth=max_loop_depth,
        has_sorting=has_sorting,
        has_halving_loop=has_halving_loop,
        uses_recursion=uses_recursion,
        recursive_branching_factor=recursive_branching_factor,
        uses_memoization=uses_memoization,
    )
    estimated_space = _estimate_space_complexity(
        auxiliary_structures=detected_structures,
        uses_recursion=uses_recursion,
        uses_memoization=uses_memoization,
        allocates_nested_matrix=allocates_nested_matrix,
        has_comprehension_or_list_growth=has_list_growth or uses_comprehensions,
    )

    if max_loop_depth >= 2:
        findings.append(
            AstDiagnosticFinding(
                category="complexity",
                severity="warning",
                title=f"Nested loop depth {max_loop_depth} detected ({estimated_time})",
                explanation=(
                    "Deeply nested iteration often signals a brute-force approach that may "
                    "time out on large interview constraints."
                ),
                recommendation=(
                    "Check whether a hash map, two pointers, sliding window, prefix sum, "
                    "or monotonic stack can eliminate an inner loop."
                ),
            )
        )
    if uses_recursion and recursive_branching_factor >= 2 and not uses_memoization:
        findings.append(
            AstDiagnosticFinding(
                category="complexity",
                severity="warning",
                title="Unmemoized branching recursion detected (O(2^n))",
                explanation=(
                    "Multiple recursive self-calls without caching frequently recompute "
                    "overlapping subproblems."
                ),
                recommendation=(
                    "Consider `@functools.lru_cache`, a memoization dictionary, or "
                    "bottom-up dynamic programming."
                ),
            )
        )

    single_letter_warnings = _collect_single_letter_variables(syntax_tree)
    if single_letter_warnings:
        findings.append(
            AstDiagnosticFinding(
                category="quality",
                severity="suggestion",
                title="Descriptive naming improvements available",
                explanation=(
                    f"Found {len(single_letter_warnings)} single-letter identifier(s) outside "
                    "standard 2D coordinate loops (`i`, `j`)."
                ),
                recommendation="Rename short identifiers to reveal intent during interviews.",
            )
        )

    return AstAnalysisReport(
        syntax_valid=True,
        typing_style=typing_style,
        typing_score=typing_score,
        typed_function_count=fully_typed_functions,
        total_function_count=total_functions,
        typed_parameter_ratio=typed_param_ratio,
        uses_modern_union_or_generics=uses_modern_annotations,
        detected_paradigm=detected_paradigm,
        paradigm_evidence=paradigm_evidence,
        oop_recommendation=oop_recommendation,
        estimated_time_complexity=estimated_time,
        estimated_space_complexity=estimated_space,
        max_loop_nesting_depth=max_loop_depth,
        uses_recursion=uses_recursion,
        uses_memoization=uses_memoization,
        auxiliary_structures_detected=detected_structures,
        single_letter_variable_warnings=single_letter_warnings,
        findings=findings,
    )
