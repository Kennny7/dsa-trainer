import { HttpClient, HttpParams } from "@angular/common/http";
import { Injectable, inject } from "@angular/core";
import { Observable } from "rxjs";
import {
  AstAnalysisReport,
  ExecuteCodeRequest,
  ExecuteCodeResponse,
  HealthSummaryResponse,
  MentorChatMessage,
  MentorChatRequest,
  MentorChatResponse,
  MentorProbeRequest,
  MentorProbeResponse,
  OnboardingPreset,
  OnboardingRequest,
  ProblemDetail,
  ProblemListResponse,
  ProgressSummaryResponse,
  PublicSettingsView,
  SelfHostedModelPreset,
  UserProfileResponse
} from "../models/trainer_models";

@Injectable({ providedIn: "root" })
export class TrainerApiService {
  private readonly httpClient = inject(HttpClient);
  readonly backendBaseUrl = "http://127.0.0.1:8000/api/v1";

  fetchHealthSummary(): Observable<HealthSummaryResponse> {
    return this.httpClient.get<HealthSummaryResponse>(`${this.backendBaseUrl}/health`);
  }

  fetchOnboardingPresets(): Observable<OnboardingPreset[]> {
    return this.httpClient.get<OnboardingPreset[]>(
      `${this.backendBaseUrl}/onboarding/presets`
    );
  }

  fetchProfile(): Observable<UserProfileResponse> {
    return this.httpClient.get<UserProfileResponse>(`${this.backendBaseUrl}/profile`);
  }

  completeOnboarding(request: OnboardingRequest): Observable<UserProfileResponse> {
    return this.httpClient.post<UserProfileResponse>(
      `${this.backendBaseUrl}/onboarding/complete`,
      request
    );
  }

  fetchProgressSummary(): Observable<ProgressSummaryResponse> {
    return this.httpClient.get<ProgressSummaryResponse>(`${this.backendBaseUrl}/progress`);
  }

  fetchProblems(filters: {
    provider?: string;
    topic?: string;
    difficulty?: string;
    search?: string;
    limit?: number;
    offset?: number;
  }): Observable<ProblemListResponse> {
    let queryParams = new HttpParams();
    if (filters.provider) {
      queryParams = queryParams.set("provider", filters.provider);
    }
    if (filters.topic) {
      queryParams = queryParams.set("topic", filters.topic);
    }
    if (filters.difficulty) {
      queryParams = queryParams.set("difficulty", filters.difficulty);
    }
    if (filters.search) {
      queryParams = queryParams.set("search", filters.search);
    }
    queryParams = queryParams.set("limit", String(filters.limit ?? 30));
    queryParams = queryParams.set("offset", String(filters.offset ?? 0));
    return this.httpClient.get<ProblemListResponse>(`${this.backendBaseUrl}/problems`, {
      params: queryParams
    });
  }

  fetchProblemDetail(providerName: string, externalId: string): Observable<ProblemDetail> {
    const queryParams = new HttpParams()
      .set("provider_name", providerName)
      .set("external_id", externalId);
    return this.httpClient.get<ProblemDetail>(`${this.backendBaseUrl}/problems/detail`, {
      params: queryParams
    });
  }

  saveCodeSnapshot(
    problemIdentifier: string,
    providerName: string,
    sourceCode: string,
    isBookmarked?: boolean
  ): Observable<{ saved: boolean; problem_identifier: string; is_bookmarked?: boolean }> {
    const encodedIdentifier = encodeURIComponent(problemIdentifier);
    return this.httpClient.put<{
      saved: boolean;
      problem_identifier: string;
      is_bookmarked?: boolean;
    }>(`${this.backendBaseUrl}/problems/${encodedIdentifier}/snapshot`, {
      provider_name: providerName,
      source_code: sourceCode,
      is_bookmarked: isBookmarked ?? null
    });
  }

  executeCode(request: ExecuteCodeRequest): Observable<ExecuteCodeResponse> {
    return this.httpClient.post<ExecuteCodeResponse>(
      `${this.backendBaseUrl}/executions/run`,
      request
    );
  }

  analyzeAst(
    sourceCode: string,
    problemTitle: string,
    problemTags: string[]
  ): Observable<AstAnalysisReport> {
    return this.httpClient.post<AstAnalysisReport>(
      `${this.backendBaseUrl}/executions/analyze-ast`,
      {
        source_code: sourceCode,
        problem_title: problemTitle,
        problem_tags: problemTags
      }
    );
  }

  fetchMentorPresets(): Observable<SelfHostedModelPreset[]> {
    return this.httpClient.get<SelfHostedModelPreset[]>(
      `${this.backendBaseUrl}/mentor/presets`
    );
  }

  fetchMentorHistory(problemIdentifier: string): Observable<MentorChatMessage[]> {
    const encodedIdentifier = encodeURIComponent(problemIdentifier);
    return this.httpClient.get<MentorChatMessage[]>(
      `${this.backendBaseUrl}/mentor/history/${encodedIdentifier}`
    );
  }

  sendMentorMessage(request: MentorChatRequest): Observable<MentorChatResponse> {
    return this.httpClient.post<MentorChatResponse>(
      `${this.backendBaseUrl}/mentor/chat`,
      request
    );
  }

  probeMentorEndpoint(request: MentorProbeRequest): Observable<MentorProbeResponse> {
    return this.httpClient.post<MentorProbeResponse>(
      `${this.backendBaseUrl}/mentor/probe`,
      request
    );
  }

  fetchSettings(): Observable<PublicSettingsView> {
    return this.httpClient.get<PublicSettingsView>(`${this.backendBaseUrl}/settings`);
  }

  updateSettings(partialSettings: Record<string, unknown>): Observable<PublicSettingsView> {
    return this.httpClient.put<PublicSettingsView>(
      `${this.backendBaseUrl}/settings`,
      partialSettings
    );
  }

  clearProblemCache(): Observable<{ cleared: boolean; deleted_keys: number }> {
    return this.httpClient.post<{ cleared: boolean; deleted_keys: number }>(
      `${this.backendBaseUrl}/settings/cache/clear`,
      {}
    );
  }
}
