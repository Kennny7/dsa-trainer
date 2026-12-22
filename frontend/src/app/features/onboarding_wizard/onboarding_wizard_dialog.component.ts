import { CommonModule } from "@angular/common";
import {
  Component,
  ElementRef,
  inject,
  output,
  signal,
  viewChild
} from "@angular/core";
import { FormsModule } from "@angular/forms";
import { Sparkles, X } from "lucide-angular";
import { LucideAngularModule } from "lucide-angular";
import {
  ALL_DSA_TOPICS,
  OnboardingPreset,
  RoleTrackId,
  SkillLevel,
  ThemePreference
} from "../../core/models/trainer_models";
import { ThemeService } from "../../core/services/theme.service";
import { WorkspaceStateService } from "../../core/services/workspace_state.service";

@Component({
  selector: "app-onboarding-wizard-dialog",
  standalone: true,
  imports: [CommonModule, FormsModule, LucideAngularModule],
  template: `
    <dialog
      #wizardDialog
      aria-labelledby="onboarding-wizard-title"
      class="w-full max-w-3xl"
    >
      <div class="p-4 border-b flex items-center justify-between" style="border-color: var(--border-subtle)">
        <div class="flex items-center gap-2">
          <lucide-icon [img]="sparklesIcon" [size]="18" style="color: var(--brand-accent)" aria-hidden="true"></lucide-icon>
          <h1 id="onboarding-wizard-title" class="text-base font-bold m-0">
            Configure Your Interview Training Track
          </h1>
        </div>
        <button
          type="button"
          class="ide-button-ghost rounded p-1"
          aria-label="Close onboarding wizard"
          (click)="closeDialog()"
        >
          <lucide-icon [img]="closeIcon" [size]="16" aria-hidden="true"></lucide-icon>
        </button>
      </div>

      <div class="overflow-y-auto themed-scroller p-5 space-y-5 text-xs">
        <div>
          <h2 class="text-xs font-semibold uppercase tracking-wider m-0 mb-2" style="color: var(--text-secondary)">
            One-Click Default Presets
          </h2>
          <div class="grid grid-cols-2 gap-2">
            @for (preset of state.onboardingPresets(); track preset.preset_id) {
              <button
                type="button"
                class="text-left ide-elevated rounded-md border p-3 hover:brightness-105 transition"
                [style.border-color]="presetLabel() === preset.title ? 'var(--brand-accent)' : 'var(--border-subtle)'"
                (click)="applyPreset(preset)"
              >
                <div class="font-semibold text-xs" style="color: var(--text-primary)">{{ preset.title }}</div>
                <div class="text-[11px] mt-1" style="color: var(--text-secondary)">{{ preset.description }}</div>
              </button>
            }
          </div>
        </div>

        <div class="grid grid-cols-2 gap-4">
          <div>
            <label for="candidate-name-input" class="block font-medium mb-1">Display Name</label>
            <input
              id="candidate-name-input"
              type="text"
              autofocus
              [ngModel]="displayName()"
              (ngModelChange)="displayName.set($event)"
              class="w-full px-2.5 py-1.5 rounded border ide-elevated"
              style="color: var(--text-primary)"
            />
          </div>
          <div>
            <label for="skill-level-select" class="block font-medium mb-1">Current Skill Level</label>
            <select
              id="skill-level-select"
              [ngModel]="skillLevel()"
              (ngModelChange)="skillLevel.set($event)"
              class="w-full px-2.5 py-1.5 rounded border ide-elevated"
              style="color: var(--text-primary)"
            >
              <option value="beginner">Beginner (Syntax &amp; Basic Logic)</option>
              <option value="intermediate">Intermediate (Standard Patterns)</option>
              <option value="advanced">Advanced (Hard Optimization &amp; Edge Cases)</option>
            </select>
          </div>
          <div>
            <label for="role-track-select" class="block font-medium mb-1">Study Track</label>
            <select
              id="role-track-select"
              [ngModel]="targetRoleTrack()"
              (ngModelChange)="targetRoleTrack.set($event)"
              class="w-full px-2.5 py-1.5 rounded border ide-elevated"
              style="color: var(--text-primary)"
            >
              <option value="core_algorithms">Core Algorithms &amp; Data Structures</option>
              <option value="design_patterns">Design &amp; Data Structure Patterns</option>
              <option value="optimization_dp">Optimization &amp; Dynamic Programming</option>
              <option value="foundations">Foundations &amp; Problem Solving</option>
              <option value="default_balanced">Default Balanced Core</option>
            </select>
          </div>
          <div>
            <label for="preferred-theme-select" class="block font-medium mb-1">Workspace Theme</label>
            <select
              id="preferred-theme-select"
              [ngModel]="preferredTheme()"
              (ngModelChange)="preferredTheme.set($event)"
              class="w-full px-2.5 py-1.5 rounded border ide-elevated"
              style="color: var(--text-primary)"
            >
              <option value="dark">Dark (Cursor / VS Code High Contrast)</option>
              <option value="light">Light</option>
              <option value="system">System Default</option>
            </select>
          </div>
          <div>
            <label for="daily-target-input" class="block font-medium mb-1">Daily Target Problems</label>
            <input
              id="daily-target-input"
              type="number"
              min="1"
              max="12"
              [ngModel]="dailyTarget()"
              (ngModelChange)="dailyTarget.set(+$event)"
              class="w-full px-2.5 py-1.5 rounded border ide-elevated font-mono"
              style="color: var(--text-primary)"
            />
          </div>
          <div>
            <label for="target-weeks-input" class="block font-medium mb-1">Interview Horizon (Weeks)</label>
            <input
              id="target-weeks-input"
              type="number"
              min="1"
              max="52"
              [ngModel]="targetWeeks()"
              (ngModelChange)="targetWeeks.set(+$event)"
              class="w-full px-2.5 py-1.5 rounded border ide-elevated font-mono"
              style="color: var(--text-primary)"
            />
          </div>
        </div>

        <fieldset class="border rounded-md p-3 m-0" style="border-color: var(--border-subtle)">
          <legend class="px-1 font-semibold">Topic Focus Selection</legend>
          <div class="grid grid-cols-3 gap-2 mt-1">
            @for (topicName of availableTopics; track topicName) {
              <label
                [for]="'topic-check-' + $index"
                class="inline-flex items-center gap-2 cursor-pointer"
              >
                <input
                  [id]="'topic-check-' + $index"
                  type="checkbox"
                  class="themed-check"
                  [checked]="selectedTopics().includes(topicName)"
                  (change)="toggleTopic(topicName)"
                />
                <span>{{ topicName }}</span>
              </label>
            }
          </div>
        </fieldset>
      </div>

      <div class="p-4 border-t flex items-center justify-end gap-2" style="border-color: var(--border-subtle)">
        <button
          type="button"
          class="ide-button-ghost rounded px-3 py-1.5 text-xs"
          (click)="closeDialog()"
        >
          Cancel
        </button>
        <button
          type="button"
          class="ide-button-primary rounded px-4 py-1.5 text-xs font-semibold"
          [disabled]="isSaving()"
          (click)="saveProfile()"
        >
          {{ isSaving() ? "Saving..." : "Save Training Plan" }}
        </button>
      </div>
    </dialog>
  `
})
export class OnboardingWizardDialogComponent {
  readonly state = inject(WorkspaceStateService);
  private readonly themeService = inject(ThemeService);
  private readonly dialogRef = viewChild.required<ElementRef<HTMLDialogElement>>("wizardDialog");

  readonly saved = output<void>();
  readonly availableTopics = ALL_DSA_TOPICS;
  readonly sparklesIcon = Sparkles;
  readonly closeIcon = X;

  readonly displayName = signal<string>("Interview Candidate");
  readonly skillLevel = signal<SkillLevel>("intermediate");
  readonly targetRoleTrack = signal<RoleTrackId>("core_algorithms");
  readonly dailyTarget = signal<number>(2);
  readonly targetWeeks = signal<number>(8);
  readonly presetLabel = signal<string>("Core Algorithms & Data Structures");
  readonly preferredTheme = signal<ThemePreference>("dark");
  readonly selectedTopics = signal<string[]>([...ALL_DSA_TOPICS]);
  readonly isSaving = signal<boolean>(false);

  openDialog(): void {
    const existingProfile = this.state.profile();
    if (existingProfile) {
      this.displayName.set(existingProfile.display_name);
      this.skillLevel.set(existingProfile.skill_level);
      this.targetRoleTrack.set(existingProfile.target_role_track);
      this.dailyTarget.set(existingProfile.daily_target_problems);
      this.targetWeeks.set(existingProfile.target_interview_weeks);
      this.presetLabel.set(existingProfile.preset_label);
      this.selectedTopics.set([...existingProfile.topic_focus_list]);
    }
    this.preferredTheme.set(this.themeService.preference());
    const nativeDialog = this.dialogRef().nativeElement;
    if (!nativeDialog.open) {
      nativeDialog.showModal();
    }
  }

  closeDialog(): void {
    const nativeDialog = this.dialogRef().nativeElement;
    if (nativeDialog.open) {
      nativeDialog.close();
      nativeDialog.returnValue = "";
    }
  }

  applyPreset(preset: OnboardingPreset): void {
    this.presetLabel.set(preset.title);
    this.skillLevel.set(preset.skill_level);
    this.targetRoleTrack.set(preset.target_role_track);
    this.dailyTarget.set(preset.daily_target_problems);
    this.targetWeeks.set(preset.target_interview_weeks);
    this.selectedTopics.set([...preset.topic_focus_list]);
  }

  toggleTopic(topicName: string): void {
    this.selectedTopics.update((existingList) =>
      existingList.includes(topicName)
        ? existingList.filter((item) => item !== topicName)
        : [...existingList, topicName]
    );
  }

  async saveProfile(): Promise<void> {
    this.isSaving.set(true);
    const success = await this.state.saveOnboardingProfile({
      display_name: this.displayName().trim() || "Interview Candidate",
      skill_level: this.skillLevel(),
      target_role_track: this.targetRoleTrack(),
      daily_target_problems: Math.max(1, Math.min(12, this.dailyTarget())),
      target_interview_weeks: Math.max(1, Math.min(52, this.targetWeeks())),
      topic_focus_list:
        this.selectedTopics().length > 0 ? this.selectedTopics() : [...ALL_DSA_TOPICS],
      preset_label: this.presetLabel(),
      diagnostic_notes: "",
      preferred_theme: this.preferredTheme()
    });
    this.isSaving.set(false);
    if (success) {
      this.saved.emit();
      this.closeDialog();
    }
  }
}
