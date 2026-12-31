# Spool B60 benchmark scripts

These are the scripts used for the [Spool test on the Intel Arc Pro B60](../README.md). For publication, machine-specific locations were changed to paths relative to this folder, references to unrelated work were removed, and the OpenRouter proxy was changed to read its key only from an environment variable. The edited copies were checked for syntax but have not been rerun on the GPU.

| File | Purpose |
|---|---|
| `run_spool_b60.ps1` | Windows launcher for the main local run |
| `spool_runner.py`, `summarize.py` | Main tests and summary, run in WSL2 |
| `bridge.py` | Connects WSL2 to the Windows model servers over localhost |
| `run_step.sh`, `stop_step.sh` | Start and stop a WSL2 step |
| `followup/run_followup.ps1` | Windows launcher for parallel teams, larger capacity tests and DeepSeek |
| `followup/followup_runner.py`, `followup/summarize_followup.py` | Follow-up tests and summary |
| `followup/or_proxy.py` | Local OpenRouter proxy with a spending limit and cost ledger |
| `followup/diag_9b.py` | Examines the 9B results from a main run |
| `followup/run_step_followup.sh`, `followup/stop_step_followup.sh` | Start and stop a follow-up step in WSL2 |
| `requirements-pinned-py312.txt` | Pinned Python dependencies for Python 3.12 |

## Setup

Copy the contents of this folder to a Windows folder whose path has no spaces. The launchers expect the default WSL2 distribution name `Ubuntu` and the default WSL2 drive mounts (`/mnt/<drive>`). Add Python 3.12 to the Windows PATH as `python.exe`.

Inside that folder, prepare:

- `downloads/`: the official llama.cpp b13774 release archives `llama-b13774-bin-win-sycl-x64.zip` and `llama-b13774-bin-win-vulkan-x64.zip`. The main launcher checks both archives.
- `llama-b13774-sycl/`: the extracted SYCL release. The main launcher can fall back to `llama-b13774-vulkan/` if you extract that release there too.
- `models/`: `Qwen3-0.6B-Q4_K_M.gguf`, `Qwen3.5-2B-Q4_K_M.gguf` and `Qwen3.5-9B-Q4_K_M.gguf`. Expected SHA-256 checksums are listed in `run_spool_b60.ps1`.
- `spool/`: a checkout of [Spool](https://github.com/matt-quant-heads-io/spool) at commit `7ca885a56ba408444b84cdc7463a742425912a55`, with its Rust router built in release mode so that `spool/target/release/spool` exists.
- `venv/`: a WSL2 Python 3.12 virtual environment with the pinned dependencies installed:

```bash
python3.12 -m venv venv
venv/bin/python -m pip install --require-hashes -r requirements-pinned-py312.txt
mkdir -p runs tmp
```

- `quality-questions.jsonl`: your own questions, one JSON object per line. The first run here used 30 questions that are not published. Each line needs an integer `id`, a `category`, a `question`, an `answer` and a `type` (`number`, `yesno` or `choice`). Choice questions also need an `allowed` list, for example:

```json
{"id": 1, "category": "arithmetic", "question": "What is 4 + 5?", "answer": "9", "type": "number"}
{"id": 2, "category": "logic", "question": "Is ice cold? Answer yes or no.", "answer": "yes", "type": "yesno"}
```

## Run

From PowerShell in that folder:

```powershell
powershell -ExecutionPolicy Bypass -File .\run_spool_b60.ps1
```

The optional follow-up makes paid OpenRouter calls. Set your key in the same PowerShell session before starting it:

```powershell
$env:OPENROUTER_API_KEY = "<your OpenRouter API key>"
powershell -ExecutionPolicy Bypass -File .\followup\run_followup.ps1
```

The launcher saves the key in memory, removes it from the environment used by local processes, and gives it only to the Windows proxy when that proxy starts. The proxy's spending limit defaults to $7 if no limit file exists; the original follow-up set its own limit of up to $13.

Both launchers restart themselves in a hidden window and write results under `results/`. Both runs take several hours. The main launcher unloads any models held by an Ollama server on port 11436, and both launchers refuse to start if they detect other GPU work.

To analyze the 9B results:

```bash
venv/bin/python followup/diag_9b.py results/<main-run>/sycl
```
