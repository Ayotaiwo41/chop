# Setup

Create accounts yourself, and type keys only into `.env` files or a host's settings page. Never paste a key into a chat or commit one.

## Accounts, in this order

- [ ] **Kroger developer** ([developer.kroger.com](https://developer.kroger.com)). Register an app with the Products and Locations APIs. Do this first, because block 2 can't start without it. Read the terms on storing and showing prices.
- [ ] **Instacart developer** ([docs.instacart.com](https://docs.instacart.com/developer_platform_api)). Get a development key now. The production key needs a working app and a demo recording, so it comes after launch.
- [ ] **USDA FoodData Central** ([API guide](https://fdc.nal.usda.gov/api-guide), with the key signup link). Free.
- [ ] **Google AI Studio** ([aistudio.google.com](https://aistudio.google.com)). Gemini key.
- [ ] **Supabase** ([supabase.com](https://supabase.com)). New project. Save the database password in your password manager.
- [ ] **Google Cloud** ([console.cloud.google.com](https://console.cloud.google.com)). New project, add billing, then create a $5 budget alert. Needed by block 6.
- [ ] **Vercel** ([vercel.com](https://vercel.com)). Sign in with GitHub. Needed by block 6.
- [ ] **Pexels or Unsplash developer key.** For recipe photos. Needed by block 5.

## Tools on your Mac

- [x] Claude Code
- [x] Node.js (current LTS)
- [x] uv (installs Python too)
- [ ] Docker Desktop (optional: GitHub Actions tests the container, and Google Cloud can build it)
- [x] Git and the GitHub CLI (`gh`)

Claude Code can check which of these you already have.

## Keys

`backend/.env`
```
KROGER_CLIENT_ID=
KROGER_CLIENT_SECRET=
FDC_API_KEY=
GEMINI_API_KEY=
GEMINI_MODEL=
DATABASE_URL=
SUPABASE_URL=
SUPABASE_SERVICE_ROLE_KEY=
ALLOWED_ORIGIN=http://localhost:3000
```

`frontend/.env.local`
```
NEXT_PUBLIC_API_URL=http://localhost:8000
NEXT_PUBLIC_LIVE_KROGER=true
NEXT_PUBLIC_SUPABASE_URL=
NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY=
```

## First message to Claude Code

> Read CLAUDE.md, SPEC.md, SETUP.md and LEARNING.md. Check which tools from SETUP.md I already have and help me install the rest. Then start block 0. Explain as you go, and summarize what I should know before starting block 1.
