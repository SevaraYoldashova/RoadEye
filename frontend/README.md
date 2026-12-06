# RoadEye frontend

React 18 + TypeScript + Vite + Tailwind. Talks only to the backend via relative `/api/v1` and `/uploads` URLs (see `docs/API_CONTRACT.md`).

```
npm install
npm run dev        # http://localhost:5173, proxies /api and /uploads to $VITE_API_PROXY (default http://localhost:8080)
npm run typecheck
npm test
npm run build && npm run preview
```

Docker: `docker build -t roadeye-frontend .` (nginx on port 80, proxies `/api/` and `/uploads/` to `http://backend:8080`, health at `/healthz`). The Docker image has not been built or run in this environment.

Demo data and AI demo mode are always labelled in the UI. Preferences (confidence, include-demo) live in localStorage.
