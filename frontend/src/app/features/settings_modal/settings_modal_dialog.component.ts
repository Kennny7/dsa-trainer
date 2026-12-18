import { CommonModule } from "@angular/common";
import {
  AfterViewInit,
  Component,
  ElementRef,
  OnDestroy,
  inject,
  signal,
  viewChild
} from "@angular/core";
import { FormsModule } from "@angular/forms";
import { firstValueFrom } from "rxjs";
import { Activity, Database, KeyRound, Server, Settings, X } from "lucide-angular";
import { LucideAngularModule } from "lucide-angular";
import {
  MentorProbeResponse,
  MentorProviderName,
  SandboxExecutionMode,
  SelfHostedModelPreset,
  ThemePreference
} from "../../core/models/trainer_models";
import { ThemeService } from "../../core/services/theme.service";
import { TrainerApiService } from "../../core/services/trainer_api.service";
import { WorkspaceStateService } from "../../core/services/workspace_state.service";
import { attachClosedByAnyFallback } from "../../shared/utilities/dialog_helpers";

@Component({
  selector: "app-settings-modal-dialog",
  standalone: true,
  imports: [CommonModule, FormsModule, LucideAngularModule],
  template: `
    <dialog
      #settingsDialog
      closedby="any"
      aria-labelledby="settings-modal-title"
      class="w-full max-w-4xl"
    >
      <div class="p-4 border-b flex items-center justify-between" style="border-color: var(--border-subtle)">
        <div class="flex items-center gap-2">
          <lucide-icon [img]="settingsIcon" [size]="18" style="color: var(--brand-accent)" aria-hidden="true"></lucide-icon>
          <h1 id="settings-modal-title" class="text-base font-bold m-0">
            Settings, Providers &amp; AI Endpoints
          </h1>
        </div>
        <button
          type="button"
          class="ide-button-ghost rounded p-1"
          aria-label="Close settings modal"
          (click)="closeDialog()"
        >
          <lucide-icon [img]="closeIcon" [size]="16" aria-hidden="true"></lucide-icon>
        </button>
      </div>

      <div class="flex border-b px-4 text-xs font-medium" style="border-color: var(--border-subtle)">
        <button
          type="button"
          class="px-3 py-2 border-b-2 inline-flex items-center gap-1.5"
          [style.border-bottom-color]="activeSection() === 'ai' ? 'var(--brand-accent)' : 'transparent'"
          (click)="activeSection.set('ai')"
        >
          <lucide-icon [img]="serverIcon" [size]="13" aria-hidden="true"></lucide-icon>
          AI Mentor &amp; Presets
        </button>
        <button
          type="button"
          class="px-3 py-2 border-b-2 inline-flex items-center gap-1.5"
          [style.border-bottom-color]="activeSection() === 'providers' ? 'var(--brand-accent)' : 'transparent'"
          (click)="activeSection.set('providers')"
        >
          <lucide-icon [img]="databaseIcon" [size]="13" aria-hidden="true"></lucide-icon>
          Problem Providers
        </button>
        <button
          type="button"
          class="px-3 py-2 border-b-2 inline-flex items-center gap-1.5"
          [style.border-bottom-color]="activeSection() === 'sandbox' ? 'var(--brand-accent)' : 'transparent'"
          (click)="activeSection.set('sandbox')"
        >
          <lucide-icon [img]="activityIcon" [size]="13" aria-hidden="true"></lucide-icon>
          Sandbox &amp; Appearance
        </button>
      </div>

      <div class="overflow-y-auto themed-scroller p-5 space-y-4 text-xs">
        @if (activeSection() === "ai") {
          <div class="grid grid-cols-2 gap-3">
            <div>
              <label for="ai-provider-select" class="block font-medium mb-1">Active Mentor Backend</label>
              <select
                id="ai-provider-select"
                [ngModel]="aiMentorProvider()"
                (ngModelChange)="aiMentorProvider.set($event)"
                class="w-full px-2.5 py-1.5 rounded border ide-elevated"
                style="color: var(--text-primary)"
              >
                <option value="openai_compatible">OpenAI-Compatible (/v1 auto-appended)</option>
                <option value="openai">OpenAI Official API</option>
                <option value="anthropic">Anthropic Claude API</option>
                <option value="gemini">Google Gemini API</option>
                <option value="ollama">Local Ollama</option>
                <option value="offline_socratic">Offline Socratic Fallback</option>
              </select>
            </div>
            <div>
              <label for="compat-model-input" class="block font-medium mb-1">Model Identifier</label>
              <input
                id="compat-model-input"
                type="text"
                [ngModel]="openaiCompatibleModel()"
                (ngModelChange)="openaiCompatibleModel.set($event)"
                class="w-full px-2.5 py-1.5 rounded border ide-elevated font-mono"
                style="color: var(--text-primary)"
              />
            </div>
            <div class="col-span-2">
              <label for="compat-base-url-input" class="block font-medium mb-1">
                OpenAI-Compatible Base URL (automatically appends <code>/v1</code> if omitted)
              </label>
              <div class="flex gap-2">
                <input
                  id="compat-base-url-input"
                  type="url"
                  [ngModel]="openaiCompatibleBaseUrl()"
                  (ngModelChange)="openaiCompatibleBaseUrl.set($event)"
                  placeholder="http://10.210.8.63:8080 or https://openrouter.ai/api/v1"
                  class="flex-1 px-2.5 py-1.5 rounded border ide-elevated font-mono"
                  style="color: var(--text-primary)"
                />
                <button
                  type="button"
                  class="ide-button-ghost rounded px-3 py-1.5 border text-xs"
                  style="border-color: var(--border-subtle)"
                  [disabled]="isProbing()"
                  (click)="probeActiveEndpoint()"
                >
                  {{ isProbing() ? "Testing..." : "Test Connection" }}
                </button>
              </div>
              @if (probeResult(); as probe) {
                <p
                  class="m-0 mt-1.5 text-[11px] font-mono"
                  [style.color]="probe.reachable ? 'var(--status-pass)' : 'var(--status-fail)'"
                >
                  {{ probe.detail }} ({{ probe.normalized_url || openaiCompatibleBaseUrl() }})
                </p>
              }
            </div>
          </div>

          <div class="space-y-2">
            <h2 class="text-xs font-semibold uppercase tracking-wider m-0" style="color: var(--text-secondary)">
              Self-Hosted Model Presets (Editable / Replaceable for Any Service)
            </h2>
            <div class="grid grid-cols-1 md:grid-cols-3 gap-2.5">
              @for (preset of state.modelPresets(); track preset.preset_id) {
                <div
                  class="ide-elevated rounded-md border p-3 flex flex-col justify-between space-y-2"
                  [style.border-color]="openaiCompatibleModel() === preset.model_identifier ? 'var(--brand-accent)' : 'var(--border-subtle)'"
                >
                  <div class="space-y-1.5">
                    <div class="font-semibold text-xs">{{ preset.display_name }}</div>
                    <div class="font-mono text-[10px] break-all" style="color: var(--text-secondary)">
                      {{ preset.normalized_base_url }}
                    </div>
                    <div class="space-y-0.5 text-[10px]">
                      <div class="font-semibold" style="color: var(--status-pass)">Pros</div>
                      @for (pro of preset.pros; track pro) {
                        <div style="color: var(--text-secondary)">- {{ pro }}</div>
                      }
                    </div>
                    <div class="space-y-0.5 text-[10px]">
                      <div class="font-semibold" style="color: var(--status-warn)">Cons</div>
                      @for (con of preset.cons; track con) {
                        <div style="color: var(--text-secondary)">- {{ con }}</div>
                      }
                    </div>
                  </div>
                  <button
                    type="button"
                    class="ide-button-primary rounded px-2 py-1 text-[11px] font-medium"
                    (click)="selectPresetEndpoint(preset)"
                  >
                    Use This Endpoint
                  </button>
                </div>
              }
            </div>
          </div>

          <div class="border-t pt-3 space-y-2" style="border-color: var(--border-subtle)">
            <div class="flex items-center gap-1.5 font-semibold">
              <lucide-icon [img]="keyIcon" [size]="13" aria-hidden="true"></lucide-icon>
              Optional Cloud / Local API Keys (leave blank to keep existing value)
            </div>
            <div class="grid grid-cols-2 gap-3">
              <div>
                <label for="compat-api-key" class="block mb-1">OpenAI-Compatible API Key</label>
                <input id="compat-api-key" type="password" [ngModel]="compatApiKeyInput()" (ngModelChange)="compatApiKeyInput.set($event)" placeholder="not-needed for local servers" class="w-full px-2 py-1 rounded border ide-elevated font-mono" style="color: var(--text-primary)" />
              </div>
              <div>
                <label for="openai-api-key" class="block mb-1">OpenAI API Key</label>
                <input id="openai-api-key" type="password" [ngModel]="openaiApiKeyInput()" (ngModelChange)="openaiApiKeyInput.set($event)" placeholder="sk-..." class="w-full px-2 py-1 rounded border ide-elevated font-mono" style="color: var(--text-primary)" />
              </div>
              <div>
                <label for="anthropic-api-key" class="block mb-1">Anthropic API Key</label>
                <input id="anthropic-api-key" type="password" [ngModel]="anthropicApiKeyInput()" (ngModelChange)="anthropicApiKeyInput.set($event)" placeholder="sk-ant-..." class="w-full px-2 py-1 rounded border ide-elevated font-mono" style="color: var(--text-primary)" />
              </div>
              <div>
                <label for="gemini-api-key" class="block mb-1">Google Gemini API Key</label>
                <input id="gemini-api-key" type="password" [ngModel]="geminiApiKeyInput()" (ngModelChange)="geminiApiKeyInput.set($event)" placeholder="AIza..." class="w-full px-2 py-1 rounded border ide-elevated font-mono" style="color: var(--text-primary)" />
              </div>
              <div>
                <label for="ollama-base-url" class="block mb-1">Ollama Base URL</label>
                <input id="ollama-base-url" type="url" [ngModel]="ollamaBaseUrl()" (ngModelChange)="ollamaBaseUrl.set($event)" class="w-full px-2 py-1 rounded border ide-elevated font-mono" style="color: var(--text-primary)" />
              </div>
              <div>
                <label for="ollama-model" class="block mb-1">Ollama Model</label>
                <input id="ollama-model" type="text" [ngModel]="ollamaModel()" (ngModelChange)="ollamaModel.set($event)" class="w-full px-2 py-1 rounded border ide-elevated font-mono" style="color: var(--text-primary)" />
              </div>
            </div>
          </div>
        } @else if (activeSection() === "providers") {
          <div class="space-y-3">
            <label for="hf-toggle" class="flex items-center gap-2">
              <input id="hf-toggle" type="checkbox" class="themed-check" [ngModel]="enableHuggingFace()" (ngModelChange)="enableHuggingFace.set($event)" />
              <span class="font-semibold">Hugging Face Datasets Server (Default Free Streaming)</span>
            </label>
            <div class="grid grid-cols-2 gap-3 pl-6">
              <div>
                <label for="hf-primary-dataset" class="block mb-1">Primary Dataset</label>
                <input id="hf-primary-dataset" type="text" [ngModel]="hfPrimaryDataset()" (ngModelChange)="hfPrimaryDataset.set($event)" class="w-full px-2 py-1 rounded border ide-elevated font-mono" style="color: var(--text-primary)" />
              </div>
              <div>
                <label for="hf-token" class="block mb-1">Hugging Face Token (optional)</label>
                <input id="hf-token" type="password" [ngModel]="hfTokenInput()" (ngModelChange)="hfTokenInput.set($event)" placeholder="hf_..." class="w-full px-2 py-1 rounded border ide-elevated font-mono" style="color: var(--text-primary)" />
              </div>
            </div>

            <label for="cf-toggle" class="flex items-center gap-2 pt-2">
              <input id="cf-toggle" type="checkbox" class="themed-check" [ngModel]="enableCodeforces()" (ngModelChange)="enableCodeforces.set($event)" />
              <span class="font-semibold">Codeforces Public API (Optional Free)</span>
            </label>

            <label for="ac-toggle" class="flex items-center gap-2">
              <input id="ac-toggle" type="checkbox" class="themed-check" [ngModel]="enableAtcoder()" (ngModelChange)="enableAtcoder.set($event)" />
              <span class="font-semibold">AtCoder / Kenkoooo Public API (Optional Free)</span>
            </label>

            <div class="border-t pt-3 space-y-2" style="border-color: var(--border-subtle)">
              <div class="font-semibold">Optional Paid / Private Bank Adapters</div>
              <label for="lc-toggle" class="flex items-center gap-2">
                <input id="lc-toggle" type="checkbox" class="themed-check" [ngModel]="enableLeetcodeSession()" (ngModelChange)="enableLeetcodeSession.set($event)" />
                <span>Authenticated LeetCode Session Adapter</span>
              </label>
              <label for="custom-api-toggle" class="flex items-center gap-2">
                <input id="custom-api-toggle" type="checkbox" class="themed-check" [ngModel]="enableCustomApi()" (ngModelChange)="enableCustomApi.set($event)" />
                <span>Custom Private Problem API</span>
              </label>
              <div>
                <label for="custom-api-url" class="block mb-1">Custom Problem API URL</label>
                <input id="custom-api-url" type="url" [ngModel]="customApiUrl()" (ngModelChange)="customApiUrl.set($event)" class="w-full px-2 py-1 rounded border ide-elevated font-mono" style="color: var(--text-primary)" />
              </div>
            </div>

            <div class="pt-2">
              <button
                type="button"
                class="ide-button-ghost rounded px-3 py-1.5 border text-xs"
                style="border-color: var(--border-subtle)"
                (click)="clearRedisCache()"
              >
                Clear Redis Problem Cache
              </button>
            </div>
          </div>
        } @else {
          <div class="grid grid-cols-2 gap-4">
            <div>
              <label for="sandbox-mode-select" class="block font-medium mb-1">Sandbox Execution Mode</label>
              <select
                id="sandbox-mode-select"
                [ngModel]="sandboxMode()"
                (ngModelChange)="sandboxMode.set($event)"
                class="w-full px-2.5 py-1.5 rounded border ide-elevated"
                style="color: var(--text-primary)"
              >
                <option value="docker_exec">Docker Container Exec (Recommended)</option>
                <option value="docker_ephemeral">Docker Ephemeral Container</option>
                <option value="subprocess_restricted">Restricted Subprocess Fallback</option>
              </select>
            </div>
            <div>
              <label for="sandbox-timeout-input" class="block font-medium mb-1">Timeout Limit (Seconds)</label>
              <input
                id="sandbox-timeout-input"
                type="number"
                step="0.5"
                min="0.5"
                max="30"
                [ngModel]="sandboxTimeout()"
                (ngModelChange)="sandboxTimeout.set(+$event)"
                class="w-full px-2.5 py-1.5 rounded border ide-elevated font-mono"
                style="color: var(--text-primary)"
              />
            </div>
            <div>
              <label for="sandbox-memory-input" class="block font-medium mb-1">Memory Limit (MB)</label>
              <input
                id="sandbox-memory-input"
                type="number"
                min="64"
                max="2048"
                [ngModel]="sandboxMemoryMb()"
                (ngModelChange)="sandboxMemoryMb.set(+$event)"
                class="w-full px-2.5 py-1.5 rounded border ide-elevated font-mono"
                style="color: var(--text-primary)"
              />
            </div>
            <div>
              <label for="appearance-select" class="block font-medium mb-1">Color Scheme Preference</label>
              <select
                id="appearance-select"
                [ngModel]="themeService.preference()"
                (ngModelChange)="onThemeChange($event)"
                class="w-full px-2.5 py-1.5 rounded border ide-elevated"
                style="color: var(--text-primary)"
              >
                <option value="dark">Dark (Default)</option>
                <option value="light">Light</option>
                <option value="system">System ({{ themeService.systemPrefersDark() ? "Currently dark" : "Currently light" }})</option>
              </select>
            </div>
          </div>

          <div class="border-t pt-3 space-y-2" style="border-color: var(--border-subtle)">
            <div class="font-semibold">Live Service Status</div>
            @for (service of state.healthSummary()?.services ?? []; track service.service_name) {
              <div class="flex items-center justify-between ide-elevated rounded border p-2">
                <span class="font-mono font-semibold">{{ service.service_name }}</span>
                <span [style.color]="service.healthy ? 'var(--status-pass)' : 'var(--status-warn)'">
                  {{ service.detail }}
                </span>
              </div>
            }
          </div>
        }
      </div>

      <div class="p-4 border-t flex items-center justify-end gap-2" style="border-color: var(--border-subtle)">
        <button type="button" class="ide-button-ghost rounded px-3 py-1.5 text-xs" (click)="closeDialog()">
          Close
        </button>
        <button
          type="button"
          class="ide-button-primary rounded px-4 py-1.5 text-xs font-semibold"
          [disabled]="isSaving()"
          (click)="saveSettings()"
        >
          {{ isSaving() ? "Saving..." : "Save Settings" }}
        </button>
      </div>
    </dialog>
  `
})
export class SettingsModalDialogComponent implements AfterViewInit, OnDestroy {
  readonly state = inject(WorkspaceStateService);
  readonly themeService = inject(ThemeService);
  private readonly apiService = inject(TrainerApiService);
  private readonly dialogRef = viewChild.required<ElementRef<HTMLDialogElement>>("settingsDialog");
  private cleanupFallback: (() => void) | null = null;

  readonly activeSection = signal<"ai" | "providers" | "sandbox">("ai");
  readonly settingsIcon = Settings;
  readonly closeIcon = X;
  readonly serverIcon = Server;
  readonly databaseIcon = Database;
  readonly activityIcon = Activity;
  readonly keyIcon = KeyRound;

  readonly aiMentorProvider = signal<MentorProviderName>("openai_compatible");
  readonly openaiCompatibleBaseUrl = signal<string>("http://10.210.8.63:8080");
  readonly openaiCompatibleModel = signal<string>(
    "HauhauCS/Qwen3.6-35B-A3B-Uncensored-HauhauCS-Aggressive:IQ3_M"
  );
  readonly compatApiKeyInput = signal<string>("");
  readonly openaiApiKeyInput = signal<string>("");
  readonly anthropicApiKeyInput = signal<string>("");
  readonly geminiApiKeyInput = signal<string>("");
  readonly ollamaBaseUrl = signal<string>("http://127.0.0.1:11434");
  readonly ollamaModel = signal<string>("qwen2.5-coder:14b");

  readonly enableHuggingFace = signal<boolean>(true);
  readonly hfPrimaryDataset = signal<string>("newfacade/LeetCodeDataset");
  readonly hfTokenInput = signal<string>("");
  readonly enableCodeforces = signal<boolean>(false);
  readonly enableAtcoder = signal<boolean>(false);
  readonly enableLeetcodeSession = signal<boolean>(false);
  readonly enableCustomApi = signal<boolean>(false);
  readonly customApiUrl = signal<string>("");

  readonly sandboxMode = signal<SandboxExecutionMode>("docker_exec");
  readonly sandboxTimeout = signal<number>(5.0);
  readonly sandboxMemoryMb = signal<number>(256);

  readonly isProbing = signal<boolean>(false);
  readonly isSaving = signal<boolean>(false);
  readonly probeResult = signal<MentorProbeResponse | null>(null);

  ngAfterViewInit(): void {
    this.cleanupFallback = attachClosedByAnyFallback(this.dialogRef().nativeElement);
  }

  ngOnDestroy(): void {
    this.cleanupFallback?.();
  }

  openDialog(): void {
    const view = this.state.settingsView();
    if (view) {
      this.aiMentorProvider.set(view.ai_mentor_provider);
      this.openaiCompatibleBaseUrl.set(view.openai_compatible_base_url);
      this.openaiCompatibleModel.set(view.openai_compatible_model);
      this.ollamaBaseUrl.set(view.ollama_base_url);
      this.ollamaModel.set(view.ollama_model);
      this.enableHuggingFace.set(view.enable_huggingface_provider);
      this.hfPrimaryDataset.set(view.huggingface_primary_dataset);
      this.enableCodeforces.set(view.enable_codeforces_provider);
      this.enableAtcoder.set(view.enable_atcoder_provider);
      this.enableLeetcodeSession.set(view.enable_leetcode_session_provider);
      this.enableCustomApi.set(view.enable_custom_problem_api);
      this.customApiUrl.set(view.custom_problem_api_url);
      this.sandboxMode.set(view.sandbox_mode);
      this.sandboxTimeout.set(view.sandbox_timeout_seconds);
      this.sandboxMemoryMb.set(view.sandbox_memory_limit_mb);
    }
    this.probeResult.set(null);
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

  selectPresetEndpoint(preset: SelfHostedModelPreset): void {
    this.aiMentorProvider.set(preset.provider);
    this.openaiCompatibleBaseUrl.set(preset.base_url);
    this.openaiCompatibleModel.set(preset.model_identifier);
    this.probeResult.set(null);
  }

  onThemeChange(nextTheme: ThemePreference): void {
    this.themeService.setThemePreference(nextTheme);
  }

  async probeActiveEndpoint(): Promise<void> {
    this.isProbing.set(true);
    try {
      const response = await firstValueFrom(
        this.apiService.probeMentorEndpoint({
          provider: this.aiMentorProvider(),
          base_url: this.openaiCompatibleBaseUrl(),
          model_identifier: this.openaiCompatibleModel(),
          api_key: this.compatApiKeyInput()
        })
      );
      this.probeResult.set(response);
    } catch {
      this.probeResult.set({
        reachable: false,
        normalized_url: this.openaiCompatibleBaseUrl(),
        discovered_models: [],
        latency_milliseconds: 0,
        detail: "Probe failed: backend API unreachable."
      });
    } finally {
      this.isProbing.set(false);
    }
  }

  async clearRedisCache(): Promise<void> {
    try {
      const response = await firstValueFrom(this.apiService.clearProblemCache());
      this.state.appendTerminalLog(`Cleared ${response.deleted_keys} cached problem keys from Redis.`);
      await this.state.loadProblems();
    } catch {
      this.state.appendTerminalLog("Failed to clear Redis cache.");
    }
  }

  async saveSettings(): Promise<void> {
    this.isSaving.set(true);
    const payload: Record<string, unknown> = {
      ai_mentor_provider: this.aiMentorProvider(),
      openai_compatible_base_url: this.openaiCompatibleBaseUrl(),
      openai_compatible_model: this.openaiCompatibleModel(),
      ollama_base_url: this.ollamaBaseUrl(),
      ollama_model: this.ollamaModel(),
      enable_huggingface_provider: this.enableHuggingFace(),
      huggingface_primary_dataset: this.hfPrimaryDataset(),
      enable_codeforces_provider: this.enableCodeforces(),
      enable_atcoder_provider: this.enableAtcoder(),
      enable_leetcode_session_provider: this.enableLeetcodeSession(),
      enable_custom_problem_api: this.enableCustomApi(),
      custom_problem_api_url: this.customApiUrl(),
      sandbox_mode: this.sandboxMode(),
      sandbox_timeout_seconds: this.sandboxTimeout(),
      sandbox_memory_limit_mb: this.sandboxMemoryMb()
    };

    if (this.compatApiKeyInput().trim()) {
      payload["openai_compatible_api_key"] = this.compatApiKeyInput().trim();
    }
    if (this.openaiApiKeyInput().trim()) {
      payload["openai_api_key"] = this.openaiApiKeyInput().trim();
    }
    if (this.anthropicApiKeyInput().trim()) {
      payload["anthropic_api_key"] = this.anthropicApiKeyInput().trim();
    }
    if (this.geminiApiKeyInput().trim()) {
      payload["gemini_api_key"] = this.geminiApiKeyInput().trim();
    }
    if (this.hfTokenInput().trim()) {
      payload["huggingface_api_token"] = this.hfTokenInput().trim();
    }

    const saved = await this.state.updateSettings(payload);
    this.isSaving.set(false);
    if (saved) {
      this.closeDialog();
    }
  }
}
