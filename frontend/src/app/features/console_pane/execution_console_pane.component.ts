import { CommonModule } from "@angular/common";
import { Component, inject } from "@angular/core";
import { FormsModule } from "@angular/forms";
import {
  CheckCircle2,
  Cpu,
  Terminal,
  TestTube2,
  XCircle
} from "lucide-angular";
import { LucideAngularModule } from "lucide-angular";
import { WorkspaceStateService } from "../../core/services/workspace_state.service";

@Component({
  selector: "app-execution-console-pane",
  standalone: true,
  imports: [CommonModule, FormsModule, LucideAngularModule],
  template: `
    <section
      class="ide-panel border-t flex flex-col h-full min-h-0"
      aria-label="Test runner, AST feedback, and terminal output"
    >
      <div class="flex items-center justify-between px-3 border-b" style="border-color: var(--border-subtle)">
        <div class="flex items-center gap-1 text-xs font-medium" role="tablist" aria-label="Console output tabs">
          <button
            type="button"
            role="tab"
            [attr.aria-selected]="state.activeConsoleTab() === 'tests'"
            class="px-3 py-2 border-b-2 inline-flex items-center gap-1.5"
            [style.border-bottom-color]="state.activeConsoleTab() === 'tests' ? 'var(--brand-accent)' : 'transparent'"
            [style.color]="state.activeConsoleTab() === 'tests' ? 'var(--text-primary)' : 'var(--text-secondary)'"
            (click)="state.activeConsoleTab.set('tests')"
          >
            <lucide-icon [img]="testTubeIcon" [size]="13" aria-hidden="true"></lucide-icon>
            Test Results
          </button>
          <button
            type="button"
            role="tab"
            [attr.aria-selected]="state.activeConsoleTab() === 'ast'"
            class="px-3 py-2 border-b-2 inline-flex items-center gap-1.5"
            [style.border-bottom-color]="state.activeConsoleTab() === 'ast' ? 'var(--brand-accent)' : 'transparent'"
            [style.color]="state.activeConsoleTab() === 'ast' ? 'var(--text-primary)' : 'var(--text-secondary)'"
            (click)="state.activeConsoleTab.set('ast')"
          >
            <lucide-icon [img]="cpuIcon" [size]="13" aria-hidden="true"></lucide-icon>
            AST &amp; Complexity
          </button>
          <button
            type="button"
            role="tab"
            [attr.aria-selected]="state.activeConsoleTab() === 'terminal'"
            class="px-3 py-2 border-b-2 inline-flex items-center gap-1.5"
            [style.border-bottom-color]="state.activeConsoleTab() === 'terminal' ? 'var(--brand-accent)' : 'transparent'"
            [style.color]="state.activeConsoleTab() === 'terminal' ? 'var(--text-primary)' : 'var(--text-secondary)'"
            (click)="state.activeConsoleTab.set('terminal')"
          >
            <lucide-icon [img]="terminalIcon" [size]="13" aria-hidden="true"></lucide-icon>
            Terminal
          </button>
        </div>

        @if (state.latestExecution(); as execution) {
          <div class="flex items-center gap-3 text-[11px] font-mono" style="color: var(--text-secondary)">
            <span>{{ execution.sandbox_backend }}</span>
            <span>{{ execution.elapsed_milliseconds }} ms</span>
            <span>{{ execution.peak_memory_kilobytes }} KB</span>
          </div>
        }
      </div>

      <div class="flex-1 overflow-y-auto themed-scroller p-3 text-xs">
        @if (state.activeConsoleTab() === "tests") {
          <div class="space-y-3">
            <div class="grid grid-cols-2 gap-2">
              <div>
                <label for="custom-input-field" class="block text-[11px] mb-1" style="color: var(--text-secondary)">
                  Custom JSON Input (optional)
                </label>
                <input
                  id="custom-input-field"
                  type="text"
                  [ngModel]="state.customInputText()"
                  (ngModelChange)="state.customInputText.set($event)"
                  placeholder='{"nums": [2, 7], "target": 9}'
                  class="w-full px-2 py-1 rounded border ide-elevated font-mono text-xs"
                  style="color: var(--text-primary)"
                />
              </div>
              <div>
                <label for="custom-expected-field" class="block text-[11px] mb-1" style="color: var(--text-secondary)">
                  Expected Output (optional)
                </label>
                <input
                  id="custom-expected-field"
                  type="text"
                  [ngModel]="state.expectedOutputText()"
                  (ngModelChange)="state.expectedOutputText.set($event)"
                  placeholder="[0, 1]"
                  class="w-full px-2 py-1 rounded border ide-elevated font-mono text-xs"
                  style="color: var(--text-primary)"
                />
              </div>
            </div>

            @if (state.latestExecution(); as execution) {
              <div
                class="p-2.5 rounded border flex items-center justify-between"
                [style.border-color]="execution.passed_all_tests ? 'var(--status-pass)' : 'var(--status-fail)'"
              >
                <div class="flex items-center gap-2 font-semibold" [style.color]="execution.passed_all_tests ? 'var(--status-pass)' : 'var(--status-fail)'">
                  <lucide-icon
                    [img]="execution.passed_all_tests ? passIcon : failIcon"
                    [size]="15"
                    aria-hidden="true"
                  ></lucide-icon>
                  <span>
                    {{ execution.passed_all_tests ? "All Tests Passed" : "Verification Failed" }}
                    ({{ execution.passed_test_count }}/{{ execution.total_test_count }})
                  </span>
                </div>
                @if (execution.review_interval_days) {
                  <span class="font-mono text-[11px]" style="color: var(--text-secondary)">
                    Next SM-2 review: {{ execution.review_interval_days }}d
                  </span>
                }
              </div>

              @if (execution.stderr_output) {
                <pre class="m-0 p-2.5 rounded border ide-elevated font-mono text-[11px] whitespace-pre-wrap" style="color: var(--status-fail)">{{ execution.stderr_output }}</pre>
              }

              <div class="space-y-2">
                @for (testResult of execution.test_results; track testResult.test_case_id) {
                  <div class="ide-elevated rounded border p-2.5 font-mono text-[11px] space-y-1">
                    <div class="flex items-center justify-between font-sans">
                      <span class="font-semibold flex items-center gap-1.5" [style.color]="testResult.passed ? 'var(--status-pass)' : 'var(--status-fail)'">
                        <lucide-icon [img]="testResult.passed ? passIcon : failIcon" [size]="13" aria-hidden="true"></lucide-icon>
                        {{ testResult.label }}
                      </span>
                      <span style="color: var(--text-secondary)">{{ testResult.elapsed_milliseconds }} ms</span>
                    </div>
                    <div><strong>Input:</strong> {{ testResult.input_preview }}</div>
                    <div><strong>Expected:</strong> {{ testResult.expected_preview }}</div>
                    <div><strong>Actual:</strong> {{ testResult.actual_preview }}</div>
                    @if (testResult.error_message) {
                      <pre class="m-0 whitespace-pre-wrap pt-1" style="color: var(--status-fail)">{{ testResult.error_message }}</pre>
                    }
                  </div>
                }
              </div>
            } @else {
              <p class="m-0" style="color: var(--text-secondary)">
                Click Run Tests to execute your Python code in the isolated sandbox and inspect
                per-case results.
              </p>
            }
          </div>
        } @else if (state.activeConsoleTab() === "ast") {
          @if (state.latestAstReport(); as ast) {
            <div class="space-y-3">
              <div class="grid grid-cols-4 gap-2">
                <div class="ide-elevated rounded border p-2">
                  <div class="text-[10px]" style="color: var(--text-secondary)">Typing Style</div>
                  <div class="font-semibold mt-0.5">{{ ast.typing_style }} ({{ ast.typing_score }}%)</div>
                </div>
                <div class="ide-elevated rounded border p-2">
                  <div class="text-[10px]" style="color: var(--text-secondary)">Paradigm</div>
                  <div class="font-semibold mt-0.5">{{ ast.detected_paradigm }}</div>
                </div>
                <div class="ide-elevated rounded border p-2">
                  <div class="text-[10px]" style="color: var(--text-secondary)">Est. Time</div>
                  <div class="font-mono font-bold mt-0.5">{{ ast.estimated_time_complexity }}</div>
                </div>
                <div class="ide-elevated rounded border p-2">
                  <div class="text-[10px]" style="color: var(--text-secondary)">Est. Space</div>
                  <div class="font-mono font-bold mt-0.5">{{ ast.estimated_space_complexity }}</div>
                </div>
              </div>

              @if (ast.auxiliary_structures_detected.length > 0) {
                <div class="flex flex-wrap gap-1.5">
                  @for (structureName of ast.auxiliary_structures_detected; track structureName) {
                    <span class="px-2 py-0.5 rounded ide-elevated border text-[11px] font-mono">
                      {{ structureName }}
                    </span>
                  }
                </div>
              }

              @if (ast.findings.length > 0) {
                <div class="space-y-2">
                  @for (finding of ast.findings; track finding.title) {
                    <div class="ide-elevated rounded border p-2.5 space-y-1">
                      <div class="flex items-center justify-between">
                        <span class="font-semibold" [style.color]="severityColor(finding.severity)">
                          {{ finding.title }}
                        </span>
                        <span class="uppercase text-[10px]" style="color: var(--text-secondary)">
                          {{ finding.category }}
                        </span>
                      </div>
                      <p class="m-0" style="color: var(--text-secondary)">{{ finding.explanation }}</p>
                      <p class="m-0"><strong>Recommendation:</strong> {{ finding.recommendation }}</p>
                    </div>
                  }
                </div>
              } @else {
                <div class="p-2.5 rounded border" style="border-color: var(--status-pass); color: var(--status-pass)">
                  Clean Google-style typed Python detected with no structural warnings.
                </div>
              }
            </div>
          } @else {
            <p class="m-0" style="color: var(--text-secondary)">
              Click Analyze AST or Run Tests to inspect typing style, paradigm classification, and
              Big-O estimates.
            </p>
          }
        } @else {
          <div class="font-mono text-[11px] space-y-1">
            @for (logLine of state.terminalLogs(); track $index) {
              <div class="whitespace-pre-wrap" style="color: var(--text-secondary)">{{ logLine }}</div>
            }
            @if (state.latestExecution()?.stdout_output) {
              <div class="pt-2 border-t mt-2" style="border-color: var(--border-subtle)">
                <div class="font-semibold mb-1" style="color: var(--text-primary)">Captured Stdout</div>
                <pre class="m-0 whitespace-pre-wrap">{{ state.latestExecution()?.stdout_output }}</pre>
              </div>
            }
          </div>
        }
      </div>
    </section>
  `
})
export class ExecutionConsolePaneComponent {
  readonly state = inject(WorkspaceStateService);
  readonly testTubeIcon = TestTube2;
  readonly cpuIcon = Cpu;
  readonly terminalIcon = Terminal;
  readonly passIcon = CheckCircle2;
  readonly failIcon = XCircle;

  severityColor(severity: string): string {
    if (severity === "warning") {
      return "var(--status-warn)";
    }
    if (severity === "suggestion") {
      return "var(--brand-accent)";
    }
    return "var(--text-primary)";
  }
}
