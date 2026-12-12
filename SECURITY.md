# Security

ClipForge Studio uses JWT authentication, scrypt password hashing, workspace RBAC, Fernet encryption for stored OAuth/BYOK credentials, SSRF URL validation, and HMAC-signed media URLs.

Before hosting publicly:
- Set a strong random `CLIPFORGE_JWT_SECRET` (and optional `CLIPFORGE_ENCRYPTION_KEY`) in `.env`.
- Terminate TLS (HTTPS) in front of the Next.js and FastAPI services and restrict `CLIPFORGE_CORS_ORIGINS` to your production domain(s).
- Keep `CLIPFORGE_ALLOW_PRIVATE_URLS=false` so user-supplied URLs cannot reach internal/metadata networks.

Found a vulnerability? Please open a private security advisory on GitHub (Security tab) instead of a public issue.
If a secret or token is ever leaked, rotate `CLIPFORGE_JWT_SECRET` / `CLIPFORGE_ENCRYPTION_KEY` and revoke affected provider credentials immediately.
