# Ledger: Personal Finance Management System
Pure HTML/CSS/vanilla JS app with LocalStorage (key `pfm_db_v1`). Open `index.html` (or use VS Code Live Server). Chart.js loads from a CDN; everything else works offline.

- `js/utils.js` helpers, dates, modal; `js/storage.js` persistence, sample data, recurring posting; `js/app.js` views and actions.
- Balances are derived (opening balance + income - expenses), so add/edit/delete can never drift.
- Recurring rules post once per due date (checked by rule id + date) and advance `next`.
- Settings: profile, theme, currency, payment methods, JSON export/import, reset, clear.
- First launch seeds sample data; it is never overwritten on normal startup.
