import { CommonModule } from "@angular/common";
import { Component, OnInit, inject, viewChild } from "@angular/core";
import {
  Bot,
  Cpu,
  Moon,
  Play,
  Save,
  Send,
  Settings,
  SlidersHorizontal,
  Sun
} from "lucide-angular";
import { LucideAngularModule } from "lucide-angular";
import { ThemeService } from "./core/services/theme.service";
import { WorkspaceStateService } from "./core/services/workspace_state.service";
import { AiMentorDrawerComponent } from "./features/mentor_drawer/ai_mentor_drawer.component";
import { ExecutionConsolePaneComponent } from "./features/console_pane/execution_console_pane.component";
import { OnboardingWizardDialogComponent } from "./features/onboarding_wizard/onboarding_wizard_dialog.component";
import { ProblemStatementPaneComponent } from "./features/problem_pane/problem_statement_pane.component";
import { SettingsModalDialogComponent } from "./features/settings_modal/settings_modal_dialog.component";
import { RoadmapSidebarComponent } from "./features/sidebar/roadmap_sidebar.component";
import { BrandLogoComponent } from "./shared/components/brand_logo.component";
import { MonacoEditorHostComponent } from "./shared/components/monaco_editor_host.component";

@Component({
  selector: "app-root",
  standalone: true,
  imports: [
    CommonModule,
    LucideAngularModule,
    BrandLogoComponent,
    RoadmapSidebarComponent,
    ProblemStatementPaneComponent,
    MonacoEditorHostComponent,
    ExecutionConsolePaneComponent,
    AiMentorDrawerComponent,
    OnboardingWizardDialogComponent,
    SettingsModalDialogComponent
  ],
  templateUrl: "./app.component.html",
  styleUrl: "./app.component.css"
})
export class AppComponent implements OnInit {
  readonly state = inject(WorkspaceStateService);
  readonly themeService = inject(ThemeService);

  private readonly onboardingDialog = viewChild.required(OnboardingWizardDialogComponent);
  private readonly settingsDialog = viewChild.required(SettingsModalDialogComponent);

  readonly playIcon = Play;
  readonly submitIcon = Send;
  readonly cpuIcon = Cpu;
  readonly saveIcon = Save;
  readonly botIcon = Bot;
  readonly settingsIcon = Settings;
  readonly goalIcon = SlidersHorizontal;
  readonly sunIcon = Sun;
  readonly moonIcon = Moon;

  async ngOnInit(): Promise<void> {
    await this.state.initializeWorkbench();
    const activeProfile = this.state.profile();
    if (activeProfile && activeProfile.database_connected && !activeProfile.onboarding_completed) {
      this.onboardingDialog().openDialog();
    }
  }

  openOnboarding(): void {
    this.onboardingDialog().openDialog();
  }

  openSettings(): void {
    this.settingsDialog().openDialog();
  }

  handleCodeUpdate(nextSourceCode: string): void {
    this.state.editorSourceCode.set(nextSourceCode);
  }
}
