# Legal RAG v2 — front end

Chat page for questions about four Indian laws: the BNS, BNSS, BSA, and the DPDP Act 2023. This folder is only the front end. It calls the existing API. There are no secrets here.

The API address is the public environment variable `NEXT_PUBLIC_API_URL` (for example `http://localhost:8000`).

## Run locally

From this `frontend` directory:

```bash
npm install
cp .env.example .env.local
npm run dev
```

`npm run dev` reads `NEXT_PUBLIC_API_URL` from `.env.local`. You can also pass it inline:

```bash
NEXT_PUBLIC_API_URL=http://localhost:8000 npm run dev
```

Open [http://localhost:3000](http://localhost:3000).

Start the API from the repository root before asking questions. The header dot shows **Online** when `GET /health` returns `{"status":"ok"}`.

The browser calls the API directly, so the API must allow this site's origin (CORS). A blocked request shows as offline, and a question shows a retry message.

## Deploy on Vercel

1. Import the GitHub repository.
2. Set **Root Directory** to `frontend`.
3. Add the environment variable `NEXT_PUBLIC_API_URL` with the public API address (for example `https://api.example.com`).
4. Deploy.

`NEXT_PUBLIC_API_URL` is visible in the browser. Do not put API keys or other secrets in the front end.
