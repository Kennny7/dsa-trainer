import {
  AfterViewInit,
  Component,
  ElementRef,
  OnDestroy,
  effect,
  inject,
  input,
  output,
  viewChild
} from "@angular/core";
import loader from "@monaco-editor/loader";
import { ThemeService } from "../../core/services/theme.service";

interface MonacoEditorInstance {
  getValue(): string;
  setValue(nextValue: string): void;
  onDidChangeModelContent(callback: () => void): { dispose(): void };
  dispose(): void;
  layout(): void;
}

interface MonacoModuleApi {
  editor: {
    create(
      container: HTMLElement,
      options: Record<string, unknown>
    ): MonacoEditorInstance;
    setTheme(themeName: string): void;
  };
}

@Component({
  selector: "app-monaco-editor-host",
  standalone: true,
  template: `
    <div
      #editorContainer
      class="w-full h-full min-h-[260px]"
      aria-label="Python code editor"
    ></div>
  `
})
export class MonacoEditorHostComponent implements AfterViewInit, OnDestroy {
  private readonly themeService = inject(ThemeService);
  private readonly containerRef = viewChild.required<ElementRef<HTMLDivElement>>("editorContainer");

  readonly codeValue = input<string>("");
  readonly codeChange = output<string>();

  private editorInstance: MonacoEditorInstance | null = null;
  private monacoApi: MonacoModuleApi | null = null;
  private changeSubscription: { dispose(): void } | null = null;
  private resizeObserver: ResizeObserver | null = null;
  private suppressEmission = false;

  constructor() {
    effect(() => {
      const nextTheme = this.themeService.monacoThemeName();
      if (this.monacoApi) {
        this.monacoApi.editor.setTheme(nextTheme);
      }
    });

    effect(() => {
      const externalCode = this.codeValue();
      if (this.editorInstance && this.editorInstance.getValue() !== externalCode) {
        this.suppressEmission = true;
        this.editorInstance.setValue(externalCode);
        this.suppressEmission = false;
      }
    });
  }

  async ngAfterViewInit(): Promise<void> {
    loader.config({ paths: { vs: "vs" } });
    const loadedMonaco = (await loader.init()) as unknown as MonacoModuleApi;
    this.monacoApi = loadedMonaco;

    const hostElement = this.containerRef().nativeElement;
    this.editorInstance = loadedMonaco.editor.create(hostElement, {
      value: this.codeValue(),
      language: "python",
      theme: this.themeService.monacoThemeName(),
      automaticLayout: true,
      minimap: { enabled: true },
      fontSize: 13.5,
      fontFamily: "JetBrains Mono, Cascadia Code, Consolas, ui-monospace, monospace",
      fontLigatures: true,
      lineNumbers: "on",
      renderLineHighlight: "all",
      scrollBeyondLastLine: false,
      tabSize: 4,
      insertSpaces: true,
      padding: { top: 10, bottom: 10 },
      bracketPairColorization: { enabled: true },
      smoothScrolling: true,
      accessibilitySupport: "auto"
    });

    this.changeSubscription = this.editorInstance.onDidChangeModelContent(() => {
      if (!this.suppressEmission && this.editorInstance) {
        this.codeChange.emit(this.editorInstance.getValue());
      }
    });

    if (typeof ResizeObserver !== "undefined") {
      this.resizeObserver = new ResizeObserver(() => {
        this.editorInstance?.layout();
      });
      this.resizeObserver.observe(hostElement);
    }
  }

  ngOnDestroy(): void {
    this.changeSubscription?.dispose();
    this.resizeObserver?.disconnect();
    this.editorInstance?.dispose();
    this.editorInstance = null;
  }
}
