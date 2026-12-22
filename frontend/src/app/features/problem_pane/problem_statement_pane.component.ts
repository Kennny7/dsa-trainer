import { CommonModule } from "@angular/common";
import { Component, inject } from "@angular/core";
import { Bookmark, ExternalLink, Info, ShieldCheck } from "lucide-angular";
import { LucideAngularModule } from "lucide-angular";
import { WorkspaceStateService } from "../../core/services/workspace_state.service";

@Component({
  selector: "app-problem-statement-pane",
  standalone: true,
  imports: [CommonModule, LucideAngularModule],
  template: `
    <section
      class="ide-panel border-r h-full flex flex-col min-w-0 overflow-hidden"
      aria-label="Problem statement and complexity analysis"
    >
      @if (state.isLoadingProblemDetail()) {
        <div class="p-6 text-sm" style="color: var(--text-secondary)">
          Streaming problem statement and test cases...
        </div>
      } @else {
        @if (state.selectedProblem(); as problem) {
        <div class="p-4 border-b flex items-start justify-between gap-3" style="border-color: var(--border-subtle)">
          <div class="min-w-0">
            <h1 class="text-base font-bold m-0 truncate" style="color: var(--text-primary)">
              {{ problem.title }}
            </h1>
            <div class="flex flex-wrap items-center gap-2 mt-1.5 text-xs">
              <span
                class="px-2 py-0.5 rounded font-semibold border"
                [style.color]="difficultyColor(problem.difficulty_label)"
                [style.border-color]="difficultyColor(problem.difficulty_label)"
              >
                {{ problem.difficulty_label }}
              </span>
              <span class="px-2 py-0.5 rounded ide-elevated border text-[11px]" style="color: var(--text-secondary)">
                {{ problem.topic_category }}
              </span>
              <span class="px-2 py-0.5 rounded ide-elevated border text-[11px] font-mono" style="color: var(--text-secondary)">
                {{ problem.provider_name }}
              </span>
            </div>
          </div>

          <div class="flex items-center gap-1 shrink-0">
            <button
              type="button"
              class="ide-button-ghost rounded px-2 py-1 text-xs inline-flex items-center gap-1"
              [attr.aria-pressed]="problem.is_bookmarked"
              (click)="state.saveCurrentSnapshot(!problem.is_bookmarked)"
            >
              <lucide-icon [img]="bookmarkIcon" [size]="13" aria-hidden="true"></lucide-icon>
              {{ problem.is_bookmarked ? "Saved" : "Save" }}
            </button>
            @if (problem.source_url) {
              <a
                [href]="problem.source_url"
                target="_blank"
                rel="noopener noreferrer"
                class="ide-button-ghost rounded px-2 py-1 text-xs inline-flex items-center gap-1 no-underline"
              >
                <lucide-icon [img]="externalLinkIcon" [size]="13" aria-hidden="true"></lucide-icon>
                Source
              </a>
            }
          </div>
        </div>

        <div class="flex-1 overflow-y-auto themed-scroller p-4 space-y-5 text-sm leading-relaxed">
          <article class="whitespace-pre-wrap" style="color: var(--text-primary)">
            {{ problem.statement_markdown }}
          </article>

          @if (problem.examples.length > 0) {
            <div class="space-y-3">
              <h2 class="text-xs font-semibold uppercase tracking-wider m-0" style="color: var(--text-secondary)">
                Examples
              </h2>
              @for (example of problem.examples; track example.example_label) {
                <div class="ide-elevated rounded-md border p-3 font-mono text-xs space-y-1">
                  <div class="font-sans font-semibold text-xs mb-1" style="color: var(--text-primary)">
                    {{ example.example_label }}
                  </div>
                  <div><strong>Input:</strong> {{ example.input_text }}</div>
                  <div><strong>Output:</strong> {{ example.output_text }}</div>
                  @if (example.explanation) {
                    <div class="font-sans pt-1" style="color: var(--text-secondary)">
                      {{ example.explanation }}
                    </div>
                  }
                </div>
              }
            </div>
          }

          @if (problem.constraints.length > 0) {
            <div>
              <h2 class="text-xs font-semibold uppercase tracking-wider m-0 mb-2" style="color: var(--text-secondary)">
                Constraints
              </h2>
              <ul class="m-0 pl-5 space-y-1 text-xs font-mono" style="color: var(--text-secondary)">
                @for (constraint of problem.constraints; track constraint) {
                  <li>{{ constraint }}</li>
                }
              </ul>
            </div>
          }

          <div class="ide-elevated rounded-md border p-3 space-y-2">
            <div class="flex items-center gap-1.5 text-xs font-semibold" style="color: var(--text-primary)">
              <lucide-icon [img]="shieldIcon" [size]="14" style="color: var(--brand-accent)" aria-hidden="true"></lucide-icon>
              Target Complexity &amp; Engineering Tie-In
            </div>
            <div class="grid grid-cols-2 gap-2 text-xs font-mono">
              <div class="rounded border p-2 ide-panel">
                <span class="block text-[10px] font-sans" style="color: var(--text-secondary)">Time Target</span>
                <strong>{{ problem.target_time_complexity }}</strong>
              </div>
              <div class="rounded border p-2 ide-panel">
                <span class="block text-[10px] font-sans" style="color: var(--text-secondary)">Space Target</span>
                <strong>{{ problem.target_space_complexity }}</strong>
              </div>
            </div>
            @if (problem.system_design_tie_in) {
              <p class="m-0 text-xs flex items-start gap-1.5" style="color: var(--text-secondary)">
                <lucide-icon [img]="infoIcon" [size]="13" class="shrink-0 mt-0.5" aria-hidden="true"></lucide-icon>
                <span>{{ problem.system_design_tie_in }}</span>
              </p>
            }
          </div>
        </div>
        } @else {
        <div class="p-8 flex flex-col items-center justify-center h-full text-center space-y-2" style="color: var(--text-secondary)">
          <h1 class="text-base font-semibold m-0" style="color: var(--text-primary)">
            Select a Problem to Start Training
          </h1>
          <p class="text-xs max-w-sm m-0">
            Problems stream on demand from Hugging Face Datasets Server, Codeforces, or AtCoder and
            are cached in Redis for fast switching.
          </p>
        </div>
        }
      }
    </section>
  `
})
export class ProblemStatementPaneComponent {
  readonly state = inject(WorkspaceStateService);
  readonly bookmarkIcon = Bookmark;
  readonly externalLinkIcon = ExternalLink;
  readonly shieldIcon = ShieldCheck;
  readonly infoIcon = Info;

  difficultyColor(difficulty: string): string {
    if (difficulty === "Easy") {
      return "var(--status-pass)";
    }
    if (difficulty === "Hard") {
      return "var(--status-fail)";
    }
    return "var(--status-warn)";
  }
}
