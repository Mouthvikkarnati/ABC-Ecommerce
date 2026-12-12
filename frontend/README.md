# React + Vite

## Application styling

The shared light theme is defined in `src/index.css`: navy headings, teal primary
actions, gold accents, and reusable colour, radius, and shadow variables.
Page styles live in `src/styles/` and use those variables for consistent forms,
cards, tables, and navigation. Layouts adapt to mobile screens; wide data tables
scroll within their containers. Keyboard focus indicators and reduced-motion
preferences are supported. No external fonts or styling packages are required.

Run `npm run build` to validate the production styles. Check shopping, account,
checkout, orders, and staff screens at both mobile and desktop widths after
changing shared theme variables.

## Super Admin

Users with the `super_admin` role open `/super_admin` after login. This page
provides a searchable, paginated user list with role assignment, plus links to
the existing Admin, Manager, and Delivery dashboards. Persistent staff navigation
allows switching workspaces without changing the account's role.

Role changes require confirmation and sign the affected user out. Super Admin
promotion is deliberately not available through registration or the role dropdown;
see [the PostgreSQL bootstrap instructions](../backend/README.md#super-admin).
Existing staff retain their original dashboard permissions.

## Email verification and recovery

- Registration opens `/verify-email`; new accounts must verify the emailed
  six-digit code before login. Login also links to verification/resend.
- `/forgot-password` requests an email code, verifies it, then asks for a new
  password and confirmation. The reset token is held only in page memory.
- Card/UPI checkout first requests an OTP after payment details, shows the total,
  then validates it before submitting payment. It is labelled **Payment authorization**,
  distinct from account email verification; it does not prove card/bank ownership.
  Resend has a cooldown; editing
  details requires another code. COD and pending-payment recovery are unchanged.
- Configure real SMTP and apply the email migration as described in
  [the backend setup guide](../backend/README.md#real-email-setup-and-account-verification).
  Never put SMTP credentials or the OTP secret in frontend environment variables.
  Public account-email requests use generic receipts to protect account privacy;
  they do not assert delivery. Backend validation enforces all OTP limits.

This template provides a minimal setup to get React working in Vite with HMR and some ESLint rules.

Currently, two official plugins are available:

- [@vitejs/plugin-react](https://github.com/vitejs/vite-plugin-react/blob/main/packages/plugin-react) uses [Oxc](https://oxc.rs)
- [@vitejs/plugin-react-swc](https://github.com/vitejs/vite-plugin-react/blob/main/packages/plugin-react-swc) uses [SWC](https://swc.rs/)

## React Compiler

The React Compiler is not enabled on this template because of its impact on dev & build performances. To add it, see [this documentation](https://react.dev/learn/react-compiler/installation).

## Expanding the ESLint configuration

If you are developing a production application, we recommend using TypeScript with type-aware lint rules enabled. Check out the [TS template](https://github.com/vitejs/vite/tree/main/packages/create-vite/template-react-ts) for information on how to integrate TypeScript and [`typescript-eslint`](https://typescript-eslint.io) in your project.
