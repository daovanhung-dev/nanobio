Commit de xuat: docs(feature): document iPhone PWA parity

# Feature - iPhone Home Screen PWA parity

## Goal

Provide a temporary iPhone experience for released customer features while the
native app is not available through the App Store. The web app guides customers
to install it on the Home Screen before sign-in, onboarding or data entry so
they stay in the installed PWA storage context.

## Customer behavior

- Customer routes show the install guide in an iPhone/iPad browser and continue
  only when launched in standalone display mode. `/admin` is not gated.
- Food Scan and lifestyle schedule proof images use IndexedDB on web; native
  builds retain their existing local-file behavior.
- Onboarding text remains visible. Browser speech is optional and defaults off.
- Web Push reminders can open a same-origin task route or defer the reminder.
  When iOS does not show notification action buttons, the app displays an
  open/defer prompt and routes defer through the existing local notification
  handler.
- Checkout uses the existing VietQR/manual-review flow.
- Sleep Safety remains a foreground browser flow with user-initiated calling.

## Browser and iOS limits

- Home Screen PWA and Safari browser storage are separate. Customers should
  install before creating or editing account data.
- Web Push requires an installed PWA and iOS/iPadOS 16.4 or newer. The browser
  and OS control permission, delivery timing and whether action buttons appear.
- Browser storage is controlled by the OS and browser. Clearing or eviction can
  remove local media.
- Web cannot reproduce native background safety monitoring or all native-only
  device integrations. This release uses supported web equivalents and retains
  the foreground/manual safety boundary.
- Admin, internal pilots and placeholder screens are outside this customer
  parity scope.

## Production and acceptance

- Static web release: `/var/www/nanobio-web/releases/20261215-01`.
- Backend release: `/opt/nanobio/releases/nabi-web-20261215-01`.
- Database migration: `0012_web_push_target_path`, applied after a verified
  PostgreSQL backup.
- Production API/database readiness, cross-origin isolation headers, PWA asset
  responses, Web Push worker success and deployed service-worker hash were
  verified.
- Automated iPhone device acceptance remains pending. The implementation
  environment did not have a physical iPhone attached.
