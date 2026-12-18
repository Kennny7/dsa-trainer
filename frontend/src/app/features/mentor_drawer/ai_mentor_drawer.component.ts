import { CommonModule } from "@angular/common";
import { Component, ElementRef, inject, signal, viewChild } from "@angular/core";
import { FormsModule } from "@angular/forms";
import { Bot, Send, X } from "lucide-angular";
import { LucideAngularModule } from "lucide-angular";
import { WorkspaceStateService } from "../../core/services/workspace_state.service";

const HINT_STAGE_OPTIONS: ReadonlyArray<{ stage: number; label: string }> = [
  { stage: 1, label: "1. Clarify" },
  { stage: 2, label: "2. Brute Force" },
  { stage: 3, label: "3. DS Hint" },
  { stage: 4, label: "4. Optimal Pattern" },
  { stage: 5, label: "5. Code Review" }
];

@Component({
  selector: "app-ai-mentor-drawer",
  standalone: true,
  imports: [CommonModule, FormsModule, LucideAngularModule],
  template: `
    <aside
      class="ide-panel border-l h-full w-96 shrink-0 flex flex-col min-h-0"
      aria-label="Socratic AI interview mentor"
    >
      <div class="p-3 border-b flex items-center justify-between" style="border-color: var(--border-subtle)">
        <div class="flex items-center gap-2">
          <lucide-icon [img]="botIcon" [size]="16" style="color: var(--brand-accent)" aria-hidden="true"></lucide-icon>
          <div>
            <h2 class="text-xs font-bold m-0">Socratic AI Mentor</h2>
            <p class="text-[10px] m-0" style="color: var(--text-secondary)">
              Progressive interview hints without spoilers
            </p>
          </div>
        </div>
        <button
          type="button"
          class="ide-button-ghost rounded p-1"
          aria-label="Close AI mentor drawer"
          (click)="state.mentorDrawerOpen.set(false)"
        >
          <lucide-icon [img]="closeIcon" [size]="14" aria-hidden="true"></lucide-icon>
        </button>
      </div>

      <div class="p-2.5 border-b space-y-2" style="border-color: var(--border-subtle)">
        <div>
          <label for="mentor-preset-select" class="block text-[10px] uppercase tracking-wider mb-1" style="color: var(--text-secondary)">
            Active Model Endpoint
          </label>
          <select
            id="mentor-preset-select"
            [ngModel]="state.selectedOverridePresetId()"
            (ngModelChange)="state.selectedOverridePresetId.set($event)"
            class="w-full px-2 py-1 text-xs rounded border ide-elevated"
            style="color: var(--text-primary)"
          >
            <option value="">Default from Settings ({{ state.settingsView()?.ai_mentor_provider ?? "openai_compatible" }})</option>
            @for (preset of state.modelPresets(); track preset.preset_id) {
              <option [value]="preset.preset_id">
                {{ preset.display_name }} ({{ preset.normalized_base_url }})
              </option>
            }
          </select>
        </div>

        <div class="flex flex-wrap gap-1">
          @for (option of hintStages; track option.stage) {
            <button
              type="button"
              class="px-2 py-1 rounded text-[10px] font-medium border transition-colors"
              [style.background-color]="
                state.activeHintStage() === option.stage ? 'var(--brand-accent)' : 'var(--surface-elevated)'
              "
              [style.color]="
                state.activeHintStage() === option.stage ? 'var(--brand-accent-contrast)' : 'var(--text-secondary)'
              "
              [style.border-color]="
                state.activeHintStage() === option.stage ? 'var(--brand-accent)' : 'var(--border-subtle)'
              "
              (click)="state.activeHintStage.set(option.stage)"
            >
              {{ option.label }}
            </button>
          }
        </div>
      </div>

      <div class="flex-1 overflow-y-auto themed-scroller p-3 space-y-2.5 text-xs">
        @if (state.mentorMessages().length === 0) {
          <div class="ide-elevated rounded border p-3 space-y-2" style="color: var(--text-secondary)">
            <p class="m-0 font-medium" style="color: var(--text-primary)">
              Ready for mock interview coaching.
            </p>
            <p class="m-0">
              Start at Stage 1 for clarifying questions, or jump to Stage 5 after running tests
              for a line-by-line review of typing style, paradigm, and Big-O complexity.
            </p>
          </div>
        }

        @for (message of state.mentorMessages(); track $index) {
          <div
            class="rounded-lg border p-2.5 space-y-1"
            [class.ml-6]="message.sender_role === 'user'"
            [class.mr-4]="message.sender_role !== 'user'"
            [style.background-color]="
              message.sender_role === 'user' ? 'var(--surface-elevated)' : 'var(--surface-canvas)'
            "
            [style.border-color]="
              message.sender_role === 'user' ? 'var(--brand-accent)' : 'var(--border-subtle)'
            "
          >
            <div class="flex items-center justify-between text-[10px]" style="color: var(--text-secondary)">
              <span class="font-semibold uppercase">
                {{ message.sender_role === "user" ? "Candidate" : "Interviewer" }} (Stage {{ message.hint_stage }})
              </span>
              @if (message.sender_role !== "user" && message.provider_used) {
                <span class="font-mono">{{ message.provider_used }}</span>
              }
            </div>
            <div class="whitespace-pre-wrap leading-relaxed" style="color: var(--text-primary)">
              {{ message.message_content }}
            </div>
          </div>
        }

        @if (state.isMentorThinking()) {
          <div class="text-xs italic" style="color: var(--text-secondary)">
            Analyzing problem invariants and AST feedback...
          </div>
        }
      </div>

      <form
        #mentorChatForm
        class="p-2.5 border-t space-y-2"
        style="border-color: var(--border-subtle)"
        (ngSubmit)="submitMentorPrompt(false)"
      >
        <label for="mentor-prompt-textarea" class="visually-hidden">Message to AI mentor</label>
        <textarea
          id="mentor-prompt-textarea"
          rows="3"
          [ngModel]="draftPrompt()"
          (ngModelChange)="draftPrompt.set($event)"
          name="mentorPromptInput"
          (keydown)="handleTextareaKeydown($event)"
          placeholder="Ask for a clarifying question, invariant hint, or code review..."
          class="w-full p-2 text-xs rounded border ide-elevated resize-none"
          style="color: var(--text-primary)"
        ></textarea>

        <div class="flex items-center justify-between gap-2">
          <button
            type="button"
            class="ide-button-ghost rounded px-2 py-1 text-[11px]"
            [disabled]="!state.selectedProblem() || state.isMentorThinking() || state.activeHintStage() < 4"
            (click)="submitMentorPrompt(true)"
          >
            Reveal Full Solution
          </button>
          <button
            type="submit"
            class="ide-button-primary rounded px-3 py-1 text-xs font-medium inline-flex items-center gap-1.5"
            [disabled]="!state.selectedProblem() || !draftPrompt().trim() || state.isMentorThinking()"
          >
            <lucide-icon [img]="sendIcon" [size]="12" aria-hidden="true"></lucide-icon>
            Send
          </button>
        </div>
      </form>
    </aside>
  `
})
export class AiMentorDrawerComponent {
  readonly state = inject(WorkspaceStateService);
  private readonly formElementRef = viewChild<ElementRef<HTMLFormElement>>("mentorChatForm");

  readonly hintStages = HINT_STAGE_OPTIONS;
  readonly draftPrompt = signal<string>("");
  readonly botIcon = Bot;
  readonly sendIcon = Send;
  readonly closeIcon = X;

  handleTextareaKeydown(keyboardEvent: KeyboardEvent): void {
    if (keyboardEvent.key === "Enter" && !keyboardEvent.shiftKey) {
      keyboardEvent.preventDefault();
      if (keyboardEvent.isComposing || keyboardEvent.keyCode === 229) {
        return;
      }
      this.formElementRef()?.nativeElement.requestSubmit();
    }
  }

  async submitMentorPrompt(revealSolution: boolean): Promise<void> {
    const promptText = revealSolution
      ? this.draftPrompt().trim() || "I have exhausted the hints. Please reveal the optimal Python 3.12 solution."
      : this.draftPrompt().trim();
    if (!promptText) {
      return;
    }
    this.draftPrompt.set("");
    await this.state.sendMentorPrompt(promptText, revealSolution);
  }
}
