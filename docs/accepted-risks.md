# Accepted dependency risks

Open Dependabot alerts that cannot be fixed by upgrading, with the reasoning for why they do not affect this repo and what would change that. Re-check each entry when its trigger fires; remove it once the alert closes.

## chromadb (transitive, via hy-memory)

- **Alerts:** GHSA-f4j7-r4q5-qw2c (critical, pre-auth code injection), GHSA-36p7-vc44-83pf (critical, code injection), GHSA-2wm9-hf6c-p5cr (high, cross-tenant data access), GHSA-xph7-9rjv-w5fr (high, RBAC scope not checked).
- **Affected:** chromadb up to and including 1.5.9; no patched release as of 2026-12-05.
- **Why not exploitable here:** every advisory is in the Chroma *server* — its `/api/v2/...` HTTP endpoints and server-side authorization. hy-memory uses Chroma embedded (`chromadb.PersistentClient`, files under `~/.hy_memory`), so no Chroma server or network listener runs.
- **Conditions that would expose it:**
  - Running a Chroma server (`chroma run`, the Chroma Docker image) from this environment, especially one reachable from the network.
  - Setting `MEMORY_VECTOR_HOST`, which switches hy-memory to `chromadb.HttpClient` against a remote server. The agent is then only a client, but that server is vulnerable and must not be exposed.
- **Re-check when:** a patched chromadb ships (then `uv lock --upgrade-package chromadb`), hy-memory changes its Chroma usage, or either condition above becomes true.
