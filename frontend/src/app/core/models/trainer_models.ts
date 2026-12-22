export type SkillLevel = "beginner" | "intermediate" | "advanced";

export type RoleTrackId =
  | "core_algorithms"
  | "design_patterns"
  | "optimization_dp"
  | "foundations"
  | "default_balanced";

export type ThemePreference = "dark" | "light" | "system";
export type DifficultyLabel = "Easy" | "Medium" | "Hard";
export type SandboxExecutionMode =
  | "docker_exec"
  | "docker_ephemeral"
  | "subprocess_restricted";
export type MentorProviderName =
  | "openai_compatible"
  | "openai"
  | "anthropic"
  | "gemini"
  | "ollama"
  | "offline_socratic";

export interface ServiceHealthItem {
  service_name: string;
  healthy: boolean;
  detail: string;
}

export interface HealthSummaryResponse {
  overall_status: "healthy" | "degraded";
  services: ServiceHealthItem[];
  timestamp: string;
}

export interface OnboardingPreset {
  preset_id: string;
  title: string;
  description: string;
  skill_level: SkillLevel;
  target_role_track: RoleTrackId;
  daily_target_problems: number;
  target_interview_weeks: number;
  topic_focus_list: string[];
}

export interface OnboardingRequest {
  display_name: string;
  skill_level: SkillLevel;
  target_role_track: RoleTrackId;
  daily_target_problems: number;
  target_interview_weeks: number;
  topic_focus_list: string[];
  preset_label: string;
  diagnostic_notes: string;
  preferred_theme: ThemePreference;
}

export interface UserProfileResponse {
  profile_id: string;
  display_name: string;
  skill_level: SkillLevel;
  target_role_track: RoleTrackId;
  daily_target_problems: number;
  target_interview_weeks: number;
  topic_focus_list: string[];
  preset_label: string;
  preferred_theme: ThemePreference;
  onboarding_completed: boolean;
  database_connected: boolean;
}

export interface RoadmapTopicProgress {
  topic_name: string;
  solved_count: number;
  due_review_count: number;
  attempted_count: number;
  priority_weight: number;
  mastery_percentage: number;
}

export interface SpacedRepetitionItem {
  problem_identifier: string;
  problem_title: string;
  topic_category: string;
  difficulty_label: string;
  interval_days: number;
  repetition_count: number;
  ease_factor: number;
  next_review_at: string;
  is_due_now: boolean;
}

export interface ProgressSummaryResponse {
  total_solved: number;
  total_submissions: number;
  average_typing_score: number;
  due_reviews_count: number;
  topics: RoadmapTopicProgress[];
  review_queue: SpacedRepetitionItem[];
}

export interface TestCaseDefinition {
  test_case_id: string;
  label: string;
  input_payload: Record<string, unknown>;
  raw_input_text: string;
  expected_output: unknown;
  expected_output_text: string;
  is_hidden: boolean;
}

export interface ProblemSummary {
  problem_identifier: string;
  provider_name: string;
  external_id: string;
  title: string;
  difficulty_label: DifficultyLabel;
  topic_category: string;
  tags: string[];
  acceptance_hint: string;
  role_relevance_score: number;
  is_solved: boolean;
  is_bookmarked: boolean;
  due_for_review: boolean;
}

export interface ProblemExample {
  example_label: string;
  input_text: string;
  output_text: string;
  explanation: string;
}

export interface ProblemDetail {
  problem_identifier: string;
  provider_name: string;
  external_id: string;
  title: string;
  difficulty_label: DifficultyLabel;
  topic_category: string;
  tags: string[];
  statement_markdown: string;
  constraints: string[];
  examples: ProblemExample[];
  starter_code: string;
  entry_function_name: string;
  target_time_complexity: string;
  target_space_complexity: string;
  reference_solution: string | null;
  source_url: string;
  system_design_tie_in: string;
  public_test_cases: TestCaseDefinition[];
  hidden_test_cases: TestCaseDefinition[];
  saved_code_snapshot: string | null;
  is_bookmarked: boolean;
  fetched_from_cache: boolean;
}

export interface ProblemListResponse {
  problems: ProblemSummary[];
  total_available: number;
  active_providers: string[];
  provider_notices: string[];
  cache_hit: boolean;
}

export interface AstDiagnosticFinding {
  category: "typing" | "paradigm" | "complexity" | "quality";
  severity: "info" | "warning" | "suggestion";
  line_number: number | null;
  title: string;
  explanation: string;
  recommendation: string;
}

export interface AstAnalysisReport {
  syntax_valid: boolean;
  syntax_error_message: string | null;
  typing_style: "Statically Typed" | "Partially Typed" | "Dynamically Typed";
  typing_score: number;
  typed_function_count: number;
  total_function_count: number;
  typed_parameter_ratio: number;
  uses_modern_union_or_generics: boolean;
  detected_paradigm: string;
  paradigm_evidence: string[];
  oop_recommendation: string | null;
  estimated_time_complexity: string;
  estimated_space_complexity: string;
  max_loop_nesting_depth: number;
  uses_recursion: boolean;
  uses_memoization: boolean;
  auxiliary_structures_detected: string[];
  single_letter_variable_warnings: string[];
  findings: AstDiagnosticFinding[];
}

export interface TestCaseExecutionResult {
  test_case_id: string;
  label: string;
  is_hidden: boolean;
  passed: boolean;
  input_preview: string;
  expected_preview: string;
  actual_preview: string;
  stdout_output: string;
  error_message: string | null;
  elapsed_milliseconds: number;
}

export interface ExecuteCodeRequest {
  problem_identifier: string;
  provider_name: string;
  problem_title: string;
  topic_category: string;
  difficulty_label: DifficultyLabel;
  entry_function_name: string;
  source_code: string;
  is_submission: boolean;
  test_cases: TestCaseDefinition[];
  custom_input_text?: string | null;
  expected_output_text?: string | null;
}

export interface ExecuteCodeResponse {
  execution_id: string;
  is_submission: boolean;
  sandbox_backend: string;
  passed_all_tests: boolean;
  passed_test_count: number;
  total_test_count: number;
  elapsed_milliseconds: number;
  peak_memory_kilobytes: number;
  timed_out: boolean;
  stderr_output: string;
  stdout_output: string;
  test_results: TestCaseExecutionResult[];
  ast_report: AstAnalysisReport;
  next_review_scheduled_at: string | null;
  review_interval_days: number | null;
}

export interface SelfHostedModelPreset {
  preset_id: string;
  display_name: string;
  provider: MentorProviderName;
  base_url: string;
  normalized_base_url: string;
  model_identifier: string;
  pros: string[];
  cons: string[];
  requires_api_key: boolean;
  recommended_for: string;
}

export interface MentorChatMessage {
  message_id?: string | null;
  sender_role: "user" | "assistant" | "system";
  hint_stage: number;
  provider_used: string;
  model_used: string;
  message_content: string;
  created_at?: string | null;
}

export interface MentorChatRequest {
  problem_identifier: string;
  problem_title: string;
  problem_statement: string;
  topic_category: string;
  difficulty_label: DifficultyLabel;
  user_code: string;
  user_message: string;
  requested_hint_stage: number;
  explicitly_reveal_solution: boolean;
  latest_ast_report: AstAnalysisReport | null;
  conversation_history: MentorChatMessage[];
  override_provider?: MentorProviderName | null;
  override_base_url?: string | null;
  override_model?: string | null;
}

export interface MentorChatResponse {
  message: MentorChatMessage;
  used_fallback: boolean;
  fallback_reason: string | null;
  active_hint_stage: number;
  normalized_endpoint_url: string;
}

export interface MentorProbeRequest {
  provider: MentorProviderName;
  base_url: string;
  model_identifier: string;
  api_key: string;
}

export interface MentorProbeResponse {
  reachable: boolean;
  normalized_url: string;
  discovered_models: string[];
  latency_milliseconds: number;
  detail: string;
}

export interface PublicSettingsView {
  enable_huggingface_provider: boolean;
  huggingface_api_token_configured: boolean;
  huggingface_api_token_preview: string;
  huggingface_primary_dataset: string;
  huggingface_fallback_dataset: string;
  enable_codeforces_provider: boolean;
  codeforces_api_base_url: string;
  enable_atcoder_provider: boolean;
  atcoder_kenkoooo_base_url: string;
  enable_leetcode_session_provider: boolean;
  leetcode_session_key_configured: boolean;
  leetcode_csrf_token_configured: boolean;
  enable_custom_problem_api: boolean;
  custom_problem_api_url: string;
  custom_problem_api_key_configured: boolean;
  sandbox_mode: SandboxExecutionMode;
  sandbox_timeout_seconds: number;
  sandbox_memory_limit_mb: number;
  ai_mentor_provider: MentorProviderName;
  ai_mentor_temperature: number;
  ai_mentor_max_tokens: number;
  openai_compatible_base_url: string;
  openai_compatible_normalized_base_url: string;
  openai_compatible_model: string;
  openai_compatible_api_key_configured: boolean;
  self_hosted_presets: SelfHostedModelPreset[];
  openai_api_key_configured: boolean;
  openai_model: string;
  openai_base_url: string;
  anthropic_api_key_configured: boolean;
  anthropic_model: string;
  anthropic_base_url: string;
  gemini_api_key_configured: boolean;
  gemini_model: string;
  ollama_base_url: string;
  ollama_model: string;
}

export const ALL_DSA_TOPICS: readonly string[] = [
  "Arrays & Hashing",
  "Two Pointers",
  "Sliding Window",
  "Stack",
  "Binary Search",
  "Linked Lists",
  "Trees",
  "Tries",
  "Heap / Priority Queue",
  "Backtracking",
  "Graphs",
  "Dynamic Programming",
  "Greedy"
];
