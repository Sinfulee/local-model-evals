# Gemma 4 31B stress test

**STATUS: PENDING. Not run yet; it needs a person at the machine.**

Why: in Round 3, Gemma 4 31B peaked at 22.26 GB of the card's 23.8 GB with a 4096-token window, leaving about 1.5 GB.
A longer document could push it over and crash a run. A crash from running out of GPU memory usually just fails the
run and a reboot fixes it, but nobody can reboot an unattended machine, so this test waits for a person.

## Planned

| Part | What | Watch |
|---|---|---|
| Long run | About an hour of continuous summaries | Peak and drift in GPU memory; any server error |
| Window sweep | 4096, then 8K, then 16K tokens | The window size at which it fails or spills off the GPU |
| Smaller working memory | Ollama's option that packs the model's working memory (key-value cache) more tightly | Memory freed; whether quality changes on the same items |
| Smaller sibling | Gemma 4 26B side by side (Round 4 numbers already exist; this repeats it under load) | Memory headroom against quality given up |

Guard limit for this run: 22.5 GB (a person is present). Stop conditions: any device-lost or Vulkan error, a
model spilling onto the CPU, or the guard tripping.

## To fill in when run

- [ ] hour-long run: summaries completed, errors, memory curve (peak and median)
- [ ] window sweep table (window, peak GB, on GPU %, speed, pass/fail)
- [ ] key-value cache option: GB saved, effect on scores
- [ ] 31B versus 26B comparison
- [ ] the practical conclusion: what document length is safe on a 24 GB card, and what that says about the next hardware step
