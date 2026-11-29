# Deployed API Implementation Plan

> For agentic workers: use superpowers:executing-plans for inline execution.

Goal: Connect the supplied frontend to the documented deployed simulated Pulso instance without publishing access keys.
Architecture: existing Gateway + PulsoAdapter, configurable direct HTTPS transport, optional same-origin Node proxy with private server credential, cancellable authenticated long polling.
Tech Stack: browser ES modules, Node 20+ built-ins; existing Python Playwright QA.
Spec: docs/superpowers/specs/2026-11-28-deployed-api.md

## Global Constraints
- No real-money writes, no remote write tests, no API secrets in public files or generated bundles.
- Preserve existing explicit consent and double confirmation.
- No SSE; long polling waits 25 seconds.
- The user's ZIP is a separate extracted workspace; original archive stays untouched.

## Review Focus
- Cross-origin credential leakage, redirects, and accidental serving of .env.local.
- HTML tunnel errors misreported as success; 401 causing a retry storm.
- Stale local settings overriding deployment, malformed settings crashing startup.
- Live updates resetting an edited form or launching overlapping reads.
- Events cursors after restart, and cancellations leaving loops active.

## Tasks
1. Tests first for HTTP diagnostics, events, bootstrap settings, and server boundary. Run and observe missing behavior.
2. Implement private configuration + same-origin proxy + dynamic public configuration. Test header forwarding, multipart, method/origin restrictions, redirection, and credential exposure.
3. Implement events client and Gateway improvements. Test polling timeout, cursor, deduplication, backoff, abort, authentication failures.
4. Wire settings and live updates without changing core money flows. Test browser interactions against controlled HTTP service.
5. Rebuild, run full suite, visual review, document live-network limitations, secret scan, package source + dist without secrets.
