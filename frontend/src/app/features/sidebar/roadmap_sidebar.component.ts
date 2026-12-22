import { CommonModule } from "@angular/common";
import { Component, inject, signal } from "@angular/core";
import { FormsModule } from "@angular/forms";
import {
  Bookmark,
  CheckCircle2,
  Clock,
  Layers,
  ListChecks,
  RefreshCw,
  Search
} from "lucide-angular";
import { LucideAngularModule } from "lucide-angular";
import { ALL_DSA_TOPICS } from "../../core/models/trainer_models";
import { WorkspaceStateService } from "../../core/services/workspace_state.service";

@Component({
  selector: "app-roadmap-sidebar",
  standalone: true,
  imports: [
    CommonModule,
    FormsModule,
    LucideAngularModule
  ],
  providers: [],
  template: `
    <aside
      class="ide-panel border-r h-full flex flex-col w-72 shrink-0 select-none"
      aria-label="Roadmap and problem explorer"
    >
      <div class="p-3 border-b" style="border-color: var(--border-subtle)">
        <div class="flex items-center justify-between mb-2">
          <span class="text-xs font-semibold uppercase tracking-wider" style="color: var(--text-secondary)">
            Study Overview
          </span>
          <button
            type="button"
            class="ide-button-ghost rounded px-1.5 py-1 text-xs inline-flex items-center gap-1"
            (click)="state.loadProblems()"
            aria-label="Refresh problem list"
          >
            <lucide-icon [img]="refreshIcon" [size]="12" aria-hidden="true"></lucide-icon>
            Sync
          </button>
        </div>

        <div class="grid grid-cols-3 gap-1.5 text-center">
          <div class="ide-elevated rounded p-1.5 border">
            <div class="text-sm font-bold font-mono">{{ state.progressSummary()?.total_solved ?? 0 }}</div>
            <div class="text-[10px]" style="color: var(--text-secondary)">Solved</div>
          </div>
          <div class="ide-elevated rounded p-1.5 border">
            <div class="text-sm font-bold font-mono">{{ state.progressSummary()?.due_reviews_count ?? 0 }}</div>
            <div class="text-[10px]" style="color: var(--text-secondary)">Due</div>
          </div>
          <div class="ide-elevated rounded p-1.5 border">
            <div class="text-sm font-bold font-mono">{{ state.progressSummary()?.average_typing_score ?? 0 }}%</div>
            <div class="text-[10px]" style="color: var(--text-secondary)">Typing</div>
          </div>
        </div>
      </div>

      <nav class="flex border-b text-xs font-medium" aria-label="Sidebar view switcher" style="border-color: var(--border-subtle)">
        <button
          type="button"
          class="flex-1 py-2 inline-flex items-center justify-center gap-1.5 border-b-2 transition-colors"
          [style.border-bottom-color]="activeTab() === 'problems' ? 'var(--brand-accent)' : 'transparent'"
          [style.color]="activeTab() === 'problems' ? 'var(--text-primary)' : 'var(--text-secondary)'"
          (click)="activeTab.set('problems')"
        >
          <lucide-icon [img]="listIcon" [size]="13" aria-hidden="true"></lucide-icon>
          Problems
        </button>
        <button
          type="button"
          class="flex-1 py-2 inline-flex items-center justify-center gap-1.5 border-b-2 transition-colors"
          [style.border-bottom-color]="activeTab() === 'roadmap' ? 'var(--brand-accent)' : 'transparent'"
          [style.color]="activeTab() === 'roadmap' ? 'var(--text-primary)' : 'var(--text-secondary)'"
          (click)="activeTab.set('roadmap')"
        >
          <lucide-icon [img]="layersIcon" [size]="13" aria-hidden="true"></lucide-icon>
          Roadmap
        </button>
      </nav>

      @if (activeTab() === "problems") {
        <div class="p-2.5 space-y-2 border-b" style="border-color: var(--border-subtle)">
          <div>
            <label for="problem-search-input" class="visually-hidden">Search problems</label>
            <div class="relative flex items-center">
              <lucide-icon
                [img]="searchIcon"
                [size]="13"
                class="absolute left-2.5 pointer-events-none"
                style="color: var(--text-secondary)"
                aria-hidden="true"
              ></lucide-icon>
              <input
                id="problem-search-input"
                type="search"
                [ngModel]="state.searchQuery()"
                (ngModelChange)="onSearchChange($event)"
                (keydown.enter)="handleSearchEnter($event)"
                placeholder="Search title..."
                class="w-full pl-8 pr-2 py-1.5 text-xs rounded border ide-elevated"
                style="color: var(--text-primary)"
              />
            </div>
          </div>

          <div class="grid grid-cols-2 gap-1.5">
            <div>
              <label for="topic-filter-select" class="visually-hidden">Filter by topic</label>
              <select
                id="topic-filter-select"
                [ngModel]="state.selectedTopicFilter()"
                (ngModelChange)="onTopicFilterChange($event)"
                class="w-full px-2 py-1 text-xs rounded border ide-elevated"
                style="color: var(--text-primary)"
              >
                <option value="">All Topics</option>
                @for (topicName of availableTopics; track topicName) {
                  <option [value]="topicName">{{ topicName }}</option>
                }
              </select>
            </div>
            <div>
              <label for="difficulty-filter-select" class="visually-hidden">Filter by difficulty</label>
              <select
                id="difficulty-filter-select"
                [ngModel]="state.selectedDifficultyFilter()"
                (ngModelChange)="onDifficultyFilterChange($event)"
                class="w-full px-2 py-1 text-xs rounded border ide-elevated"
                style="color: var(--text-primary)"
              >
                <option value="">All Levels</option>
                <option value="Easy">Easy</option>
                <option value="Medium">Medium</option>
                <option value="Hard">Hard</option>
              </select>
            </div>
          </div>

          <div class="flex items-center justify-between text-[11px]" style="color: var(--text-secondary)">
            <span>Sources: {{ state.activeProviders().join(", ") || "none" }}</span>
            @if (state.problemsCacheHit()) {
              <span class="font-mono" style="color: var(--status-pass)">Cache Hit</span>
            }
          </div>
        </div>

        <div class="flex-1 overflow-y-auto themed-scroller">
          @if (state.providerNotices().length > 0) {
            <div class="m-2 p-2 rounded border text-[11px] leading-snug" style="border-color: var(--status-warn); color: var(--status-warn)">
              @for (notice of state.providerNotices(); track notice) {
                <p class="m-0">{{ notice }}</p>
              }
            </div>
          }

          @if (state.isLoadingProblems()) {
            <div class="p-4 text-xs" style="color: var(--text-secondary)">
              Streaming problems from configured providers...
            </div>
          } @else if (state.problems().length === 0) {
            <div class="p-4 text-xs space-y-2" style="color: var(--text-secondary)">
              <p class="m-0 font-medium" style="color: var(--text-primary)">No problems loaded yet.</p>
              <p class="m-0">
                Verify internet connectivity for Hugging Face Datasets API, or enable Codeforces/AtCoder
                in Settings.
              </p>
            </div>
          } @else {
            <ul class="m-0 p-1.5 list-none space-y-1">
              @for (problem of state.problems(); track problem.problem_identifier) {
                <li>
                  <button
                    type="button"
                    class="w-full text-left rounded p-2 border transition-colors"
                    [style.background-color]="
                      state.selectedProblem()?.problem_identifier === problem.problem_identifier
                        ? 'var(--surface-elevated)'
                        : 'transparent'
                    "
                    [style.border-color]="
                      state.selectedProblem()?.problem_identifier === problem.problem_identifier
                        ? 'var(--brand-accent)'
                        : 'transparent'
                    "
                    (click)="state.selectProblem(problem)"
                  >
                    <div class="flex items-start justify-between gap-2">
                      <span class="text-xs font-medium leading-tight" style="color: var(--text-primary)">
                        {{ problem.title }}
                      </span>
                      <span class="flex items-center gap-1 shrink-0">
                        @if (problem.is_solved) {
                          <lucide-icon [img]="checkIcon" [size]="12" style="color: var(--status-pass)" aria-label="Solved"></lucide-icon>
                        }
                        @if (problem.due_for_review) {
                          <lucide-icon [img]="clockIcon" [size]="12" style="color: var(--status-warn)" aria-label="Due for review"></lucide-icon>
                        }
                        @if (problem.is_bookmarked) {
                          <lucide-icon [img]="bookmarkIcon" [size]="12" style="color: var(--brand-accent)" aria-label="Bookmarked"></lucide-icon>
                        }
                      </span>
                    </div>
                    <div class="flex items-center gap-2 mt-1 text-[10px]">
                      <span
                        class="font-semibold"
                        [style.color]="difficultyColor(problem.difficulty_label)"
                      >
                        {{ problem.difficulty_label }}
                      </span>
                      <span style="color: var(--text-secondary)">{{ problem.topic_category }}</span>
                    </div>
                  </button>
                </li>
              }
            </ul>
          }
        </div>
      } @else {
        <div class="flex-1 overflow-y-auto themed-scroller p-3 space-y-2.5">
          <div class="text-[11px]" style="color: var(--text-secondary)">
            Ordered by priority for track:
            <strong style="color: var(--text-primary)">{{ state.profile()?.target_role_track ?? "core_algorithms" }}</strong>
          </div>
          @for (topic of state.progressSummary()?.topics ?? []; track topic.topic_name) {
            <button
              type="button"
              class="w-full text-left ide-elevated rounded p-2.5 border hover:brightness-105 transition"
              (click)="jumpToTopic(topic.topic_name)"
            >
              <div class="flex items-center justify-between text-xs mb-1">
                <span class="font-medium" style="color: var(--text-primary)">{{ topic.topic_name }}</span>
                <span class="font-mono text-[10px]" style="color: var(--text-secondary)">
                  {{ topic.solved_count }} solved
                </span>
              </div>
              <progress
                class="w-full h-1.5 themed-progress rounded"
                max="100"
                [value]="topic.mastery_percentage"
                [attr.aria-label]="topic.topic_name + ' mastery'"
              >
                {{ topic.mastery_percentage }}%
              </progress>
              <div class="flex items-center justify-between text-[10px] mt-1" style="color: var(--text-secondary)">
                <span>Weight {{ topic.priority_weight.toFixed(2) }}x</span>
                @if (topic.due_review_count > 0) {
                  <span style="color: var(--status-warn)">{{ topic.due_review_count }} due</span>
                } @else {
                  <span>{{ topic.mastery_percentage }}%</span>
                }
              </div>
            </button>
          }
        </div>
      }
    </aside>
  `
})
export class RoadmapSidebarComponent {
  readonly state = inject(WorkspaceStateService);
  readonly activeTab = signal<"problems" | "roadmap">("problems");
  readonly availableTopics = ALL_DSA_TOPICS;

  readonly refreshIcon = RefreshCw;
  readonly listIcon = ListChecks;
  readonly layersIcon = Layers;
  readonly searchIcon = Search;
  readonly checkIcon = CheckCircle2;
  readonly clockIcon = Clock;
  readonly bookmarkIcon = Bookmark;

  onSearchChange(nextQuery: string): void {
    this.state.searchQuery.set(nextQuery);
  }

  handleSearchEnter(keyboardEvent: Event): void {
    const typedEvent = keyboardEvent as KeyboardEvent;
    if (typedEvent.isComposing || typedEvent.keyCode === 229) {
      return;
    }
    this.state.loadProblems();
  }

  onTopicFilterChange(nextTopic: string): void {
    this.state.selectedTopicFilter.set(nextTopic);
    this.state.loadProblems();
  }

  onDifficultyFilterChange(nextDifficulty: string): void {
    this.state.selectedDifficultyFilter.set(nextDifficulty);
    this.state.loadProblems();
  }

  jumpToTopic(topicName: string): void {
    this.state.selectedTopicFilter.set(topicName);
    this.activeTab.set("problems");
    this.state.loadProblems();
  }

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
