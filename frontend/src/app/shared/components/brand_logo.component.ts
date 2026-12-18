import { Component, input } from "@angular/core";

@Component({
  selector: "app-brand-logo",
  standalone: true,
  template: `
    <svg
      [attr.width]="pixelSize()"
      [attr.height]="pixelSize()"
      viewBox="0 0 64 64"
      fill="none"
      aria-hidden="true"
      class="shrink-0"
    >
      <rect width="64" height="64" rx="14" fill="#151821" />
      <rect x="2" y="2" width="60" height="60" rx="12" stroke="#3B82F6" stroke-width="2" />
      <path d="M18 42L32 18L46 42H18Z" stroke="#60A5FA" stroke-width="2.5" stroke-linejoin="round" />
      <line x1="32" y1="18" x2="32" y2="46" stroke="#93C5FD" stroke-width="2" />
      <line x1="18" y1="42" x2="32" y2="33" stroke="#38BDF8" stroke-width="2" />
      <line x1="46" y1="42" x2="32" y2="33" stroke="#38BDF8" stroke-width="2" />
      <circle cx="32" cy="18" r="5" fill="#3B82F6" />
      <circle cx="32" cy="33" r="4" fill="#38BDF8" />
      <circle cx="18" cy="42" r="4.5" fill="#60A5FA" />
      <circle cx="46" cy="42" r="4.5" fill="#60A5FA" />
      <circle cx="32" cy="46" r="3.5" fill="#E2E8F0" />
    </svg>
  `
})
export class BrandLogoComponent {
  readonly pixelSize = input<number>(28);
}
