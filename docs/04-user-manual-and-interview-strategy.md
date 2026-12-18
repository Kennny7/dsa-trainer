# 04. User Manual and Interview Strategy

This manual covers day-to-day usage of **DSA Trainer** and how to structure your preparation for top-tier software engineering interviews.

---

## 1. First-Launch Onboarding Wizard

When PostgreSQL 17 is connected on first launch, the Onboarding Wizard opens automatically (and can be reopened anytime via the sliders icon in the top toolbar).

Choose a **One-Click Default Preset** or customize:

- **Skill Level:** Beginner (syntax & core logic), Intermediate (standard patterns), or Advanced (hard optimizations and edge cases).
- **Target Role Track:** Re-ranks problem priority weights and injects role-specific system design tie-ins inside every problem statement:
  - *SWE (Google / FAANG Core)*: Emphasizes Graphs, DP, Trees, Backtracking, and strict Big-O bounds.
  - *Python / Backend Developer*: Emphasizes Hash Maps, OOP data structures (LRU Cache, Tries, Rate Limiters), Heaps, and API-scale efficiency.
  - *AI / Machine Learning Engineer*: Emphasizes Graphs/A*, Heaps, DP, streaming windows, and memory efficiency.
  - *Data Engineer*: Emphasizes Hash Maps, Sliding Windows, Greedy intervals, Heaps, and Tree indexing.
- **Topic Focus Selection:** Select the DSA categories you want to emphasize this cycle.

---

## 2. Using the Multi-Pane IDE

- **Left Sidebar (Problems & Roadmap):** Search streamed problems, filter by topic/difficulty, inspect solved/due/bookmark indicators, or switch to the **Roadmap** tab to view mastery progress bars weighted for your target role.
- **Center Pane (Problem Statement):** Displays the streamed problem specification, examples, constraints, target Big-O complexity, and role-specific system design tie-in.
- **Right Top Pane (Monaco Python Editor):** Full VS Code/Cursor-grade Python 3.12 editing with bracket pair colorization, minimap, and synchronized Dark/Light theming. Click **Save Draft** to persist your snapshot in PostgreSQL.
- **Right Bottom Pane (Console Tabs):**
  - **Test Results:** Displays public test results on **Run Tests** and public + hidden test results on **Submit**, plus optional custom JSON input/expected output overrides.
  - **AST & Complexity:** Shows real-time static inspection results.
  - **Terminal:** Streams workbench logs and captured `stdout`.

---

## 3. Interpreting AST Feedback

Every time you click **Analyze AST**, **Run Tests**, or **Submit**, DSA Trainer inspects your Python Abstract Syntax Tree:

- **Typing Style (`0-100%`):**
  - `Statically Typed` (`85-100%`): All parameters and return types are annotated using modern Python (`list[int]`, `dict[str, int]`, `int | None`).
  - `Partially Typed` (`30-84%`): Some annotations exist; fill in missing return types or parameter hints.
  - `Dynamically Typed` (`0-29%`): No type annotations detected. Aim to reach `>= 85%` for clean interview communication.
- **Programming Paradigm:** Identifies `Procedural`, `Object-Oriented`, `Functional`, or `Hybrid` styles. For stateful design problems (LRU Cache, Trie, Browser History, Rate Limiter), the analyzer suggests encapsulating state inside explicit helper classes.
- **Complexity Estimate:** Detects loop nesting depth, sorting calls, binary-search halving, branching recursion, memoization decorators (`@lru_cache`, `@cache`), and auxiliary collections (`dict`, `set`, `deque`, `heapq`). Treat this as a static guide paired with the empirical runtime/memory benchmarks reported by the sandbox.

---

## 4. Practicing with Socratic AI Interview Mode

Open the **AI Mentor** drawer from the top toolbar and follow the 5 progressive interview stages rather than asking for answers immediately:

1. **Stage 1 (Clarify):** Confirm input sizes, empty cases, duplicates, negative values, and mutability rules.
2. **Stage 2 (Brute Force):** Articulate the naive solution and identify the exact repeated computation.
3. **Stage 3 (DS Hint):** Receive a targeted nudge toward the data structure or invariant that eliminates wasted work.
4. **Stage 4 (Optimal Pattern):** Review the algorithmic blueprint and target Big-O trade-offs.
5. **Stage 5 (Code Review):** Request a line-by-line critique of your typed Python against idiomatic interview standards.

The **Reveal Full Solution** button unlocks at Stage 4+ so you stay in active recall mode during practice.

---

## 5. Spaced-Repetition Study Plan (SM-2)

When you click **Submit**, DSA Trainer grades the attempt from `1` to `5` combining test correctness and AST typing hygiene:

- Passing all tests with `>= 80%` type annotation coverage schedules review intervals of **1 day -> 6 days -> 15+ days**.
- Passing with missing types schedules shorter intervals so you reinforce cleaner Python habits.
- Failing tests resets the repetition counter to `1 day` so weak patterns resurface immediately in the **Due** queue.

### Recommended Daily Loop (45-60 Minutes)

1. Clear **1 due review** from memory before touching new problems.
2. Attempt **1-2 new problems** prioritized by your Roadmap weight.
3. Spend 5 minutes verbalizing clarifying questions (Stage 1) and brute-force bounds (Stage 2).
4. Submit clean, descriptive, type-annotated Python and inspect the **AST & Complexity** tab.
5. Run a quick **Stage 5 Code Review** to catch subtle edge cases or naming improvements.
