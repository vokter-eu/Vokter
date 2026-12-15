# Vokter

**Your agent. Your data. By right.**

🌐 **[vokterai.com](https://vokterai.com)** — [Manifesto](https://vokterai.com/MANIFESTO.html) — [GitHub](https://github.com/vokter-eu/Vokter)

Vokter (Norwegian: *guardian*) is a personal, sovereign AI agent that runs on **your** machine. No third-party cloud, no accounts, no telemetry. It only knows what you teach it, and you can audit every line of code that makes it work.

> There's a right older than the internet: what is yours cannot be taken. Norwegians call it *odel*. Vokter is its digital guardian.
> — [Read the full manifesto](https://vokterai.com/MANIFESTO.html)

## What Vokter does today (v1.2.0)

| Capability | Details |
|---|---|
| **Local chat** | Streamed conversation grounded in your documents and memory. Your past conversations are listed — reopen one and carry on, or delete it. History is SQLite-backed and encrypted. |
| **Document memory** | Ingest PDF, TXT, MD — chunked, embedded (bge-m3), stored locally. RAG answers cite their sources. Real deletion, embeddings included. |
| **Personal memory** | Vokter remembers facts you tell it ("remember that …") and builds a People view of who's who. Everything it knows about you is visible, editable, and deletable. |
| **On-device voice** | Whisper speech-to-text + local text-to-speech — Kokoro (English, Spanish, French, Italian, Portuguese) and downloadable Piper voice packs (German, Dutch, Catalan). Your voice never leaves the machine. |
| **In-app model management** | Vokter reads your hardware and recommends a model, downloads it with a live progress bar, and shows the active model — no config files. |
| **Languages** | English, Spanish, French, German, Italian, Portuguese, Dutch, and Catalan (via the Salamandra model). |
| **Encrypted at rest** | AES-256 via SQLCipher. The key is generated on first run and held in your OS keyring — it never leaves the machine. |

## Quick start

Vokter is a desktop app for **Linux**. No Docker, no accounts, no config files. macOS and Windows builds are coming; until then, *Build from source* (below).

### 1. Which file do I download?

On the **[latest release](https://github.com/vokter-eu/Vokter/releases/latest)** page:

- **Debian, Ubuntu, Mint, Pop!_OS** → the **`.deb`** (`vokter-desktop_<version>_amd64.deb`).
- **Any other Linux** (Fedora, Arch, openSUSE, …) → the **`.AppImage`** (`Vokter-<version>.AppImage`) — nothing to install, it runs as-is.

The other files (`SHA256SUMS`, `SHA256SUMS.asc`, and "Source code") are only for the optional verification step below — you don't need them to install.

### 2. Install

**`.deb`** — from the folder you downloaded it to:

```bash
sudo apt install ./vokter-desktop_*.deb
```

Then launch **Vokter** from your applications menu.

**`.AppImage`** — no install; make it executable and run it:

```bash
chmod +x Vokter-*.AppImage
./Vokter-*.AppImage
```

### 3. First run — what to expect

- **A one-time model download (~1.8 GB).** On first launch Vokter fetches its local AI model and multilingual embedder, with a progress bar. This is the *only* thing it downloads — nothing else leaves your machine — and it won't repeat.
- **The first reply is slower.** The model loads into memory the first time you ask something, so that one reply can take a while — tens of seconds on a CPU-only machine. Every reply after it is quick.

Your encryption key is generated on this first run and stored in your OS keyring — you never have to handle it. After the download, everything runs locally: no account, no cloud, no telemetry.

### Optional: verify your download is authentic

This is optional — **install first, verify only if you want to.** Releases are GPG-signed. The signature attests **authenticity** (the files really came from us), **not** reproducibility: the build toolchain isn't bit-for-bit reproducible, so rebuilding from source yields different hashes.

Import [`vokter-release-pubkey.asc`](vokter-release-pubkey.asc), confirm the fingerprint is exactly `775D 4008 FB7D 0EE1 D369 BF17 4F2E 21E6 78C2 4E4B`, then, in the folder holding the release files:

```bash
gpg --verify SHA256SUMS.asc SHA256SUMS && sha256sum -c SHA256SUMS --ignore-missing
```

Full walkthrough: [docs/VERIFY.md](docs/VERIFY.md) · [vokterai.com/VERIFY.md](https://vokterai.com/VERIFY.md).

### Choosing a model

Vokter reads your hardware and picks a model on first run; you can change it anytime in the in-app model manager:

| Your machine | Model | Size |
|---|---|---|
| Weak or CPU-only — most laptops (picked automatically) | `qwen3:1.7b` | ~1.4 GB |
| A GPU, Apple Silicon, or a strong CPU | `llama3.1:8b` | ~4.9 GB |
| A strong GPU / Apple Silicon | `qwen3:14b` | ~9.3 GB |
| Catalan | `salamandra-2b-instruct` | ~1.5 GB |

The recommendation is conservative on purpose: a bigger model is only suggested when your hardware can actually run it responsively.

### Build from source (developers)

Vokter is fully open source (AGPL-3.0). Clone the repo and build the desktop app from `desktop/` — a PyInstaller-frozen Python backend wrapped in an Electron shell. See [CONTRIBUTING.md](CONTRIBUTING.md).

## Configuration

There are no config files or API keys. Everything lives in the app's **Settings**:

- **Model** — pick and download chat models; follow Vokter's hardware-based recommendation.
- **Language & voice** — choose your language and voice pack.
- **Persona** — name, tone (formal / neutral / friendly), and mode.
- **Advanced** — point Vokter at your own Ollama instance via an Engine URL (optional; a local engine is bundled by default).

Your encryption key is created on first run and stored in your OS keyring — you never have to handle it.

## Roadmap

*A checked phase means the work is **built**. Some capabilities from the earlier phases — agent-to-agent interop, web actions, email, and scheduled tasks — ship in the code but are **not yet activated** in the app; what you can actually use today is listed in [What Vokter does today](#what-vokter-does-today-v120).*

- [x] **Phase 1 — Your agent on your machine**: local LLM, AES-256 encrypted memory, RAG chat, email connector.
- [x] **Phase 2 — Your agent goes out into the world**: 100% local voice (Whisper STT + local TTS), web browsing with allow-list permissions, multi-step task planner with streaming, identity layer.
- [x] **Phase 4 — Your agent works while you sleep**: scheduled background tasks with configurable intervals, run history, autonomous execution via the planner pipeline.
- [x] **Phase 5 — Make it yours**: desktop app (`.deb`) with in-app onboarding, model management, and agent personalisation (name, tone, language, model). SQLCipher encryption with the key held in your OS keyring.
- [x] **Phase 6 — Your agent talks to other agents**: MCP server adapter (connect to Claude Desktop and other MCP hosts), Nostr adapter (DMs as tool calls, identity derived from master key).
- [ ] **Phase 7 — Sovereign cloud compute (optional)**: for users without local hardware (mobile, old machines), opt-in confidential compute via TEE (Intel TDX / AMD SEV-SNP) — used without an account or identity. Remote attestation gives users cryptographic proof of privacy before sending anything. No trust required: the hardware itself signs the guarantee.
- [ ] **Phase 8 — Vokter Infrastructure**: own European datacenter with confidential compute hardware. Third-party security audits published openly. Operator (Vokter) is architecturally unable to access user data — verifiable, not promised.

## Non-negotiable principles

1. **Local first.** By default, everything is processed on your hardware.
2. **Zero hidden calls.** No requests to third-party AI APIs. Check the code — that's the point.
3. **Your keys, yours alone.** They never leave your device — what is yours cannot be taken.
4. **Real deletion.** Delete means delete, embeddings included.
5. **Open source.** We don't ask for trust; we give proof.
6. **For your life, not to retain you.** Vokter gives you back time and pushes you toward your real life. No engagement mechanics, ever.

## Security

- Database encrypted at rest with AES-256 (SQLCipher). The key is generated on first run and stored in your OS keyring — it never leaves the machine.
- Ships as a sandboxed desktop app (an AppArmor profile on Linux, plus the Chromium sandbox).
- No telemetry and no third-party AI calls. On a default install the only network traffic is the one-time model download from Vokter's own mirror — releases are reproducible-by-inspection: it's open source, and you can read exactly what it fetches.

## License

AGPL-3.0 — free forever, and improvements flow back to the community.

## Community

- Discussions: the Discussions tab of this repository
- [Contribute](CONTRIBUTING.md)

---

*Vokter is an independent European project. Not affiliated with any big tech, and that's exactly the point.*
