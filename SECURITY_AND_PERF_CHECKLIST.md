# Security & Performance Checklist (v5)

## Security
- [x] Server secrets are only read from env/secrets (never hard-coded)
- [x] Client-side token only used in Paddle.js checkout
- [x] Premium access requires server-side subscription status check
- [x] Email is used as an identifier — explain this clearly in UI to avoid confusion

## Performance
- [x] Driver/constructor maps cached
- [x] Paddle customer/subscription checks cached with TTL to reduce API calls
- [x] No heavy model inference or slow network calls in the default path

## Reliability
- [ ] Free Streamlit Community Cloud may sleep inactive apps
- Recommendation: always-on host for paid products
