import { Injectable, computed, inject, signal } from "@angular/core";
import { firstValueFrom } from "rxjs";
import {
  AstAnalysisReport,
  ExecuteCodeResponse,
  HealthSummaryResponse,
  MentorChatMessage,
  MentorProviderName,
  OnboardingPreset,
  OnboardingRequest,
  ProblemDetail,
  ProblemSummary,
  ProgressSummaryResponse,
  PublicSettingsView,
  SelfHostedModelPreset,
  UserProfileResponse
} from "../models/trainer_models";
import { ThemeService } from "./theme.service";
import { TrainerApiService } from "./trainer_api.service";

@Injectable({ providedIn: "root" })
export class WorkspaceStateService {
  private readonly apiService = inject(TrainerApiService);
  private readonly themeService = inject(ThemeService);

  readonly healthSummary = signal<HealthSummaryResponse | null>(null);
  readonly profile = signal<UserProfileResponse | null>(null);
  readonly onboardingPresets = signal<OnboardingPreset[]>([]);
  readonly progressSummary = signal<ProgressSummaryResponse | null>(null);
  readonly settingsView = signal<PublicSettingsView | null>(null);
  readonly modelPresets = signal<SelfHostedModelPreset[]>([]);

  readonly problems = signal<ProblemSummary[]>([]);
  readonly activeProviders = signal<string[]>([]);
  readonly providerNotices = signal<string[]>([]);
  readonly problemsCacheHit = signal<boolean>(false);
  readonly isLoadingProblems = signal<boolean>(false);

  readonly selectedTopicFilter = signal<string>("");
  readonly selectedDifficultyFilter = signal<string>("");
  readonly searchQuery = signal<string>("");

  readonly selectedProblem = signal<ProblemDetail | null>(null);
  readonly isLoadingProblemDetail = signal<boolean>(false);
  readonly editorSourceCode = signal<string>("");
  readonly customInputText = signal<string>("");
  readonly expectedOutputText = signal<string>("");

  readonly isExecuting = signal<boolean>(false);
  readonly latestExecution = signal<ExecuteCodeResponse | null>(null);
  readonly latestAstReport = signal<AstAnalysisReport | null>(null);
  readonly terminalLogs = signal<string[]>([
    "DSA Trainer workbench ready. Select a problem from the explorer to begin."
  ]);

  readonly mentorMessages = signal<MentorChatMessage[]>([]);
  readonly activeHintStage = signal<number>(1);
  readonly isMentorThinking = signal<boolean>(false);
  readonly mentorDrawerOpen = signal<boolean>(false);
  readonly selectedOverridePresetId = signal<string>("");

  readonly activeConsoleTab = signal<"tests" | "ast" | "terminal">("tests");
  readonly statusBannerMessage = signal<string>("");

  readonly selectedPreset = computed<SelfHostedModelPreset | null>(() => {
    const presetIdentifier = this.selectedOverridePresetId();
    const availablePresets = this.modelPresets();
    if (!presetIdentifier) {
      return null;
    }
    return availablePresets.find((preset) => preset.preset_id === presetIdentifier) ?? null;
  });

  async initializeWorkbench(): Promise<void> {
    this.appendTerminalLog("Connecting to FastAPI backend at http://127.0.0.1:8000 ...");
    await Promise.allSettled([
      this.refreshHealth(),
      this.loadProfile(),
      this.loadOnboardingPresets(),
      this.loadSettingsAndPresets(),
      this.refreshProgress()
    ]);
    await this.loadProblems();
  }

  async refreshHealth(): Promise<void> {
    try {
      const summary = await firstValueFrom(this.apiService.fetchHealthSummary());
      this.healthSummary.set(summary);
    } catch {
      this.healthSummary.set({
        overall_status: "degraded",
        services: [
          {
            service_name: "backend",
            healthy: false,
            detail: "FastAPI backend unreachable on 127.0.0.1:8000"
          }
        ],
        timestamp: new Date().toISOString()
      });
    }
  }

  async loadProfile(): Promise<void> {
    try {
      const loadedProfile = await firstValueFrom(this.apiService.fetchProfile());
      this.profile.set(loadedProfile);
      if (loadedProfile.preferred_theme) {
        this.themeService.setThemePreference(loadedProfile.preferred_theme);
      }
    } catch {
      this.statusBannerMessage.set(
        "Backend API is offline. Start PostgreSQL, Redis, and FastAPI to persist progress."
      );
    }
  }

  async loadOnboardingPresets(): Promise<void> {
    try {
      const presets = await firstValueFrom(this.apiService.fetchOnboardingPresets());
      this.onboardingPresets.set(presets);
    } catch {
      this.onboardingPresets.set([]);
    }
  }

  async saveOnboardingProfile(request: OnboardingRequest): Promise<boolean> {
    try {
      const savedProfile = await firstValueFrom(this.apiService.completeOnboarding(request));
      this.profile.set(savedProfile);
      this.themeService.setThemePreference(request.preferred_theme);
      await this.refreshProgress();
      await this.loadProblems();
      this.appendTerminalLog(`Onboarding profile saved (${request.target_role_track}).`);
      return true;
    } catch {
      this.statusBannerMessage.set("Failed to save onboarding configuration.");
      return false;
    }
  }

  async loadSettingsAndPresets(): Promise<void> {
    try {
      const [settings, presets] = await Promise.all([
        firstValueFrom(this.apiService.fetchSettings()),
        firstValueFrom(this.apiService.fetchMentorPresets())
      ]);
      this.settingsView.set(settings);
      this.modelPresets.set(presets);
    } catch {
      return;
    }
  }

  async refreshProgress(): Promise<void> {
    try {
      const progress = await firstValueFrom(this.apiService.fetchProgressSummary());
      this.progressSummary.set(progress);
    } catch {
      return;
    }
  }

  async loadProblems(): Promise<void> {
    this.isLoadingProblems.set(true);
    try {
      const response = await firstValueFrom(
        this.apiService.fetchProblems({
          topic: this.selectedTopicFilter() || undefined,
          difficulty: this.selectedDifficultyFilter() || undefined,
          search: this.searchQuery() || undefined,
          limit: 30,
          offset: 0
        })
      );
      this.problems.set(response.problems);
      this.activeProviders.set(response.active_providers);
      this.providerNotices.set(response.provider_notices);
      this.problemsCacheHit.set(response.cache_hit);
      if (response.problems.length > 0 && !this.selectedProblem()) {
        await this.selectProblem(response.problems[0]);
      }
    } catch {
      this.providerNotices.set([
        "Could not reach the FastAPI backend to stream problems. Confirm uvicorn is running."
      ]);
    } finally {
      this.isLoadingProblems.set(false);
    }
  }

  async selectProblem(summary: ProblemSummary): Promise<void> {
    this.isLoadingProblemDetail.set(true);
    this.latestExecution.set(null);
    this.activeHintStage.set(1);
    try {
      const detail = await firstValueFrom(
        this.apiService.fetchProblemDetail(summary.provider_name, summary.external_id)
      );
      this.selectedProblem.set(detail);
      const initialCode = detail.saved_code_snapshot ?? detail.starter_code;
      this.editorSourceCode.set(initialCode);
      this.appendTerminalLog(
        `Loaded "${detail.title}" from ${detail.provider_name}${detail.fetched_from_cache ? " (Redis cache hit)" : ""}.`
      );
      await this.loadMentorHistory(detail.problem_identifier);
      await this.runAstInspection();
    } catch {
      this.appendTerminalLog(`Failed to load details for "${summary.title}".`);
    } finally {
      this.isLoadingProblemDetail.set(false);
    }
  }

  async saveCurrentSnapshot(toggleBookmark?: boolean): Promise<void> {
    const activeProblem = this.selectedProblem();
    if (!activeProblem) {
      return;
    }
    const nextBookmark =
      toggleBookmark !== undefined ? toggleBookmark : activeProblem.is_bookmarked;
    try {
      const result = await firstValueFrom(
        this.apiService.saveCodeSnapshot(
          activeProblem.problem_identifier,
          activeProblem.provider_name,
          this.editorSourceCode(),
          nextBookmark
        )
      );
      if (toggleBookmark !== undefined && result.is_bookmarked !== undefined) {
        this.selectedProblem.set({
          ...activeProblem,
          is_bookmarked: result.is_bookmarked
        });
      }
      this.appendTerminalLog("Draft snapshot saved to PostgreSQL.");
    } catch {
      this.appendTerminalLog("Draft snapshot could not be persisted (backend offline).");
    }
  }

  async runAstInspection(): Promise<void> {
    const activeProblem = this.selectedProblem();
    const currentCode = this.editorSourceCode();
    if (!currentCode.trim()) {
      return;
    }
    try {
      const report = await firstValueFrom(
        this.apiService.analyzeAst(
          currentCode,
          activeProblem?.title ?? "",
          activeProblem?.tags ?? []
        )
      );
      this.latestAstReport.set(report);
    } catch {
      return;
    }
  }

  async executeCode(isSubmission: boolean): Promise<void> {
    const activeProblem = this.selectedProblem();
    if (!activeProblem || this.isExecuting()) {
      return;
    }
    this.isExecuting.set(true);
    this.appendTerminalLog(
      isSubmission
        ? `Submitting "${activeProblem.title}" against public and hidden tests...`
        : `Running "${activeProblem.title}" against public test cases...`
    );
    try {
      const allTestCases = [
        ...activeProblem.public_test_cases,
        ...(isSubmission ? activeProblem.hidden_test_cases : [])
      ];
      const executionResult = await firstValueFrom(
        this.apiService.executeCode({
          problem_identifier: activeProblem.problem_identifier,
          provider_name: activeProblem.provider_name,
          problem_title: activeProblem.title,
          topic_category: activeProblem.topic_category,
          difficulty_label: activeProblem.difficulty_label,
          entry_function_name: activeProblem.entry_function_name,
          source_code: this.editorSourceCode(),
          is_submission: isSubmission,
          test_cases: allTestCases,
          custom_input_text: this.customInputText().trim() || null,
          expected_output_text: this.expectedOutputText().trim() || null
        })
      );
      this.latestExecution.set(executionResult);
      this.latestAstReport.set(executionResult.ast_report);
      this.activeConsoleTab.set("tests");
      this.appendTerminalLog(
        `Completed in ${executionResult.elapsed_milliseconds} ms | ${executionResult.passed_test_count}/${executionResult.total_test_count} passed | AST: ${executionResult.ast_report.typing_style}, ${executionResult.ast_report.detected_paradigm}, ${executionResult.ast_report.estimated_time_complexity}`
      );
      if (isSubmission) {
        await this.refreshProgress();
        await this.loadProblems();
      }
    } catch {
      this.activeConsoleTab.set("terminal");
      this.appendTerminalLog("Execution request failed. Confirm FastAPI backend is reachable.");
    } finally {
      this.isExecuting.set(false);
    }
  }

  async loadMentorHistory(problemIdentifier: string): Promise<void> {
    try {
      const history = await firstValueFrom(this.apiService.fetchMentorHistory(problemIdentifier));
      this.mentorMessages.set(history);
    } catch {
      this.mentorMessages.set([]);
    }
  }

  async sendMentorPrompt(userMessage: string, revealSolution: boolean): Promise<void> {
    const activeProblem = this.selectedProblem();
    const cleanedMessage = userMessage.trim();
    if (!activeProblem || !cleanedMessage || this.isMentorThinking()) {
      return;
    }

    const optimisticUserMessage: MentorChatMessage = {
      sender_role: "user",
      hint_stage: this.activeHintStage(),
      provider_used: "user",
      model_used: "",
      message_content: cleanedMessage,
      created_at: new Date().toISOString()
    };
    this.mentorMessages.update((previous) => [...previous, optimisticUserMessage]);
    this.isMentorThinking.set(true);

    const activePreset = this.selectedPreset();
    const overrideProvider: MentorProviderName | null = activePreset
      ? activePreset.provider
      : null;

    try {
      const response = await firstValueFrom(
        this.apiService.sendMentorMessage({
          problem_identifier: activeProblem.problem_identifier,
          problem_title: activeProblem.title,
          problem_statement: activeProblem.statement_markdown,
          topic_category: activeProblem.topic_category,
          difficulty_label: activeProblem.difficulty_label,
          user_code: this.editorSourceCode(),
          user_message: cleanedMessage,
          requested_hint_stage: this.activeHintStage(),
          explicitly_reveal_solution: revealSolution,
          latest_ast_report: this.latestAstReport(),
          conversation_history: this.mentorMessages().slice(-8),
          override_provider: overrideProvider,
          override_base_url: activePreset?.base_url ?? null,
          override_model: activePreset?.model_identifier ?? null
        })
      );
      this.mentorMessages.update((previous) => [...previous, response.message]);
      if (response.used_fallback && response.fallback_reason) {
        this.appendTerminalLog(`AI Mentor fallback active: ${response.fallback_reason}`);
      }
    } catch {
      this.mentorMessages.update((previous) => [
        ...previous,
        {
          sender_role: "assistant",
          hint_stage: this.activeHintStage(),
          provider_used: "offline_socratic",
          model_used: "client-notice",
          message_content:
            "Unable to reach the FastAPI mentor endpoint. Confirm the backend server is running and inspect your LLM endpoint in Settings.",
          created_at: new Date().toISOString()
        }
      ]);
    } finally {
      this.isMentorThinking.set(false);
    }
  }

  async updateSettings(partialSettings: Record<string, unknown>): Promise<boolean> {
    try {
      const updatedSettings = await firstValueFrom(
        this.apiService.updateSettings(partialSettings)
      );
      this.settingsView.set(updatedSettings);
      this.modelPresets.set(updatedSettings.self_hosted_presets);
      await this.loadProblems();
      await this.refreshHealth();
      this.appendTerminalLog("Settings saved and provider cache refreshed.");
      return true;
    } catch {
      this.appendTerminalLog("Failed to update settings.");
      return false;
    }
  }

  appendTerminalLog(entry: string): void {
    const timestamp = new Date().toLocaleTimeString();
    this.terminalLogs.update((existing) => [...existing.slice(-80), `[${timestamp}] ${entry}`]);
  }
}
