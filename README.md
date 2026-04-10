# Rate My F1 Team v5 (Subscription + Account-like Access)

This version switches premium from "one-time unlock" to a **monthly subscription**.

## What users experience
- Free: verdict + scores + share text + 3 small boards (value/upside/contrarian)
- Premium: full breakdown + 3 better move ideas + chip advice
- Access: premium is tied to the **email used at checkout** (no real login system yet)

## Paddle requirements
Set these secrets:

```toml
PADDLE_ENV = "sandbox" # or "production"
PADDLE_CLIENT_TOKEN = "test_..."  # for Paddle.js
PADDLE_API_KEY = "pdl_sdbx_..."   # for server-side subscription checks
PADDLE_SUBSCRIPTION_PRICE_ID = "pri_..." # monthly recurring price ID
APP_BASE_URL = "https://your-domain.com/"
```

## Why email-based access
- Fastest way to avoid "one-time unlock" confusion
- Makes it clear that paying users can come back and keep premium
- Avoids building a full auth system in the MVP

## Next upgrade (when traction exists)
- Proper authentication (magic link)
- Webhook-based subscription provisioning
- A lightweight database for entitlements
- Share image export
