# Local code generation for an HTML5 game: v3 and v4 builds on one Intel Arc Pro B60 (17 to 18 December 2026)

**Author:** SinfuLee Cerebral. I design and direct this lab; my AI team executes the runs and the analysis under my rules (see [CREDITS.md](../CREDITS.md)).
Times are America/New_York (ET).
**Provenance, up front:**
- **Local Intel Arc Pro B60 24 GB:** all of the v3 and v4 game code and every code patch in this report were written by the local model `qwen3.8:27b` through Ollama, using two small harness scripts (one generates a whole file, one asks for JSON search-and-replace edits). Every row in both run logs names `qwen3.8:27b`. The build records state that no cloud model hand-edited the game code.
- **Cloud-crafted:** the 15-asset 2D sprite pack (corridor background plus character and enemy sprites) used by both builds. v4 reuses the v3 pack unchanged. No art is claimed as local output here.
- The prompts, the harness scripts and the browser test scripts were prepared by my AI team, not by the local model.

**Scope:** two iterative builds of a vertical-corridor tower-defense demo in plain HTML5, CSS and JavaScript, each built from the previous build by the local model. v3 ran from 11:51 PM ET on 17 December to 5:54 AM ET on 18 December 2026; v4 ran from 8:41 AM to 9:47 AM ET on 18 December 2026. Read the [known issues and errata](#6-known-issues-and-errata) before quoting any number.
**Review status:** not yet hand-reviewed.

---

## At a glance

| Measure | v3 | v4 |
|---|---|---|
| Logged cycles with timing (whole-file generations / patch cycles) | 15 (4 / 11) | 13 (1 / 12) |
| Logged error rows (no timing recorded) | 0 | 2 (the same erratum note recorded twice) |
| Patch edits applied / requested | 48 / 49 | 52 / 52 |
| Cycles ending with `done_reason: "stop"` | 15 of 15 | 13 of 13 |
| Sum of per-cycle wall time | 1,457.68 s (24.29 min) | 2,248.52 s (37.48 min) |
| Sum of per-cycle GPU generation time | 1,203.99 s (20.07 min) | 1,896.47 s (31.61 min) |
| Output tokens | 51,098 | 68,125 |
| Decode speed range | 38.63 to 46.56 tok/s | 14.17 to 47.34 tok/s |
| Final code size (7 files) | 2,782 lines | 3,561 lines |
| Browser checks on the final build (`http://` and `file:///`) | all button checks pass after the morning fix; 0 console or page errors | all checks pass; 0 console or page errors |

## 1. Question

Can one local 27B model on a single 24 GB Intel Arc Pro B60 keep building and repairing a growing modular HTML5 game, one file or one small JSON patch at a time, without cloud help on the code? And when the local model breaks something, can the same local model fix it from a specific, narrow repair prompt?

## 2. Test environment and provenance

| Component | Value |
|---|---|
| GPU | Intel Arc Pro B60, 24 GB, the only GPU |
| CPU / RAM | Intel Core i5-14400F, 64 GB DDR5 |
| OS | Windows 11 |
| Runtime | Ollama, sandbox instance on a separate localhost port (version not recorded in the run logs) |
| Model | `qwen3.8:27b`, local |
| Whole-file generation defaults | `num_ctx` 16384, `num_predict` 12000, temperature 0.2 |
| JSON patch defaults | `num_ctx` 16384, `num_predict` 4096, temperature 0.1, `format: json` |
| Method | One module per call. Larger changes are split into smaller, more specific patch prompts ("shrink and specify") |
| Run logs | v3 `telemetry.jsonl` SHA-256 `ed7bd403aef073e4` (first 16 hex); v4 `telemetry.jsonl` SHA-256 `38e658d1b8e40c6f` (first 16 hex) |
| Verification | Headless browser checks driven over the Chrome DevTools Protocol, run against both `http://` and `file:///` URLs |

The game itself is a private project and its source is not published here. This report gives the run records and check results only.

## 3. What each build added

- **v3** added three evolution lines with ranged attacks (a melee heavy, an archer and a splash caster), Star Level card choices, an uncapped mana pool with separate amount and speed boosts, spawner levels, three battlefield supplies, and steeper wave scaling with ranked enemies on milestone waves.
- **v4** added a deeper Star card pool (19 cards with rarities and stacking), spawner odds that shift toward larger summons as the spawner levels up, and giant enemies: a mini-boss on wave 5 and a colossal boss on wave 10.

## 4. Run records

### 4.1 v3 cycles

| Time (ET) | Cycle | Mode | File | Result | Output tokens | Wall s | tok/s | done_reason |
|---|---|---|---|---|---|---|---|---|
| 23:51:08 | `v3_01_patch_assets_loader` | patch | `assets_loader.js` | edits 2/2 | 1,742 | 41.506 | 42.18 | stop |
| 23:53:51 | `v3_02_gen_evolution_data` | gen | `evolution_data.js` | 136 lines, 7,928 B | 6,721 | 163.631 | 42.4 | stop |
| 23:57:51 | `v3_03_gen_game_sim` | gen | `game_sim.js` | 588 lines, 23,120 B | 8,459 | 230.475 | 40.95 | stop |
| 00:00:42 | `v3_04_gen_game_renderer` | gen | `game_renderer.js` | 512 lines, 15,178 B | 6,414 | 161.004 | 40.49 | stop |
| 00:02:21 | `v3_05_patch_index_html` | patch | `index.html` | edits 8/8 | 1,679 | 61.695 | 44.57 | stop |
| 00:05:34 | `v3_07_gen_main_js` | gen | `main.js` | 229 lines, 10,398 B | 3,452 | 82.944 | 42.77 | stop |
| 00:08:03 | `v3_06_patch_style_css_retry` | patch | `style.css` | edits 1/2, failed [0] | 4,496 | 138.432 | 42.83 | stop |
| 00:11:08 | `v3_08_patch_game_sim` | patch | `game_sim.js` | edits 11/11 | 3,545 | 96.314 | 43.77 | stop |
| 00:14:31 | `v3_09_patch_renderer` | patch | `game_renderer.js` | edits 13/13 | 6,153 | 142.586 | 46.56 | stop |
| 00:15:05 | `v3_10_patch_sim_cards` | patch | `game_sim.js` | edits 3/3 | 892 | 34.181 | 44.44 | stop |
| 00:15:26 | `v3_11_patch_css_badge` | patch | `style.css` | edits 1/1 | 306 | 21.32 | 41.6 | stop |
| 00:16:14 | `v3_12_patch_evo_queue` | patch | `evolution_data.js` | edits 1/1 | 1,048 | 47.27 | 44.95 | stop |
| 05:51:58 | `v3_13_patch_main_clickfix` | patch | `main.js` | edits 5/5 | 3,265 | 102.234 | 41.55 | stop |
| 05:52:57 | `v3_14_patch_index_mana` | patch | `index.html` | edits 2/2 | 1,350 | 58.326 | 41.47 | stop |
| 05:54:13 | `v3_15_patch_css_mana` | patch | `style.css` | edits 1/1 | 1,576 | 75.762 | 38.63 | stop |

Rows are in log order. `v3_07` finished before the `v3_06` retry. The first `v3_06` attempt is not a row in the log (see errata).

### 4.2 v4 cycles

| Time (ET) | Cycle | Mode | File | Result | Output tokens | Wall s | tok/s | done_reason |
|---|---|---|---|---|---|---|---|---|
| 08:41:40 | `v4_01_gen_evolution_data` | gen | `evolution_data.js` | 368 lines, 18,539 B | 9,787 | 266.896 | 40.87 | stop |
| 08:46:14 | `v4_02_patch_sim_core` | patch | `game_sim.js` | erratum: JSON decode error | not recorded | not recorded | not recorded | not recorded |
| 08:47:31 | `v4_02a_patch_sim_state_spawn` | patch | `game_sim.js` | edits 3/3 | 2,629 | 77.573 | 42.23 | stop |
| 08:51:35 | `v4_02b_patch_sim_cards_supplies` | patch | `game_sim.js` | edits 3/3 | 10,245 | 243.791 | 45.17 | stop |
| 08:56:15 | `v4_03a_patch_sim_boss_combat` | patch | `game_sim.js` | edits 5/5 | 10,440 | 279.728 | 40.23 | stop |
| 08:56:57 | `v4_02_patch_sim_core` | patch | `game_sim.js` | erratum: JSON decode error (same note again) | not recorded | not recorded | not recorded | not recorded |
| 08:57:44 | `v4_02a_patch_sim_state_spawn` | patch | `game_sim.js` | edits 0/0 | 979 | 46.339 | 39.7 | stop |
| 09:01:46 | `v4_03b_patch_sim_update_helpers` | patch | `game_sim.js` | edits 8/8 | 8,483 | 222.633 | 42.23 | stop |
| 09:03:56 | `v4_04_patch_renderer` | patch | `game_renderer.js` | edits 7/7 | 5,121 | 130.098 | 43.58 | stop |
| 09:05:13 | `v4_05_patch_index_html` | patch | `index.html` | edits 8/8 | 3,029 | 76.467 | 42.79 | stop |
| 09:09:26 | `v4_06_patch_style_css` | patch | `style.css` | edits 1/1 | 1,936 | 237.316 | 14.17 | stop |
| 09:14:55 | `v4_07_patch_main_js` | patch | `main.js` | edits 7/7 | 4,529 | 329.016 | 14.87 | stop |
| 09:17:41 | `v4_08_patch_main_polish` | patch | `main.js` | edits 3/3 | 1,356 | 56.675 | 47.34 | stop |
| 09:46:20 | `v4_09_patch_evo_restore_bands_waves` | patch | `evolution_data.js` | edits 4/4 | 6,911 | 193.911 | 43.15 | stop |
| 09:47:48 | `v4_10_patch_sim_targeting` | patch | `game_sim.js` | edits 3/3 | 2,680 | 88.074 | 41.4 | stop |

The two slow cycles, `v4_06` and `v4_07`, ran at 14.17 and 14.87 tok/s, about a third of the usual rate. The cause is not recorded.

## 5. Verification results

### 5.1 v3 overnight checks (12:16 AM ET)

- Assets loaded 15 of 15 on `file:///`; 0 console errors and 0 page errors on both `file:///` and `http://`.
- The Star Level modal opened with 3 choices.
- Spawner level rose from 1 to 3 over 11 uses, and spawn cost from 13 to 19. All four goblin lines were summoned. Arrows and orbs were seen; splash effects were not seen in this check.
- Supplies worked: wall HP went from 1,400 to 1,850 after Wall Repair, goblin HP from 21 to 45 after Health Salve, and mana from 48 to 85.5 after Mana Salve (mana went above 40, so it is uncapped).
- Wave scaling matched the design: 8, 16, 26, 45, 94, 145 and 196 enemies for waves 1, 2, 3, 5, 10, 15 and 20.
- Ceiling violations (goblins above the corridor ceiling): 0.

These overnight checks drove the game through its code. They did not click the buttons, and that missed a real bug (section 5.2).

### 5.2 v3 click test, before and after the morning fix

A click test at about 5:49 AM ET clicked each button for real, on both `file:///` and `http://`.

| Check | Before (5:49 AM) | After local fix (5:54 AM) |
|---|---|---|
| Spawn button | fail: uses stayed 0, mana stayed 28.5 | pass: uses 0 to 1, mana 28.5 to 15.5 |
| Page errors | `TypeError: sim.spawnEnemy is not a function` | none |
| Star card click | fail: modal stayed open, no line unlocked | pass: modal closed, Iron Warbrute unlocked |
| Reset button | fail: uses 3 and mana 99 afterwards | pass: uses 0, wave 1, Star Level 1 |
| Supplies, auto-spawn, speed, pause | pass | pass |

The local model fixed this in three patch cycles (`v3_13` to `v3_15`: `main.js` 5 of 5 edits, `index.html` 2 of 2, `style.css` 1 of 1). After the fix the mana display reads "Mana: 28".

### 5.3 v4 checks on the final build (9:49 AM ET)

Results were the same on `http://` and `file:///` unless noted.

- Assets loaded 15 of 15. Spawn click passed (uses 0 to 1, goblins 0 to 3). All three supplies passed. Auto-spawn, speed and pause passed. Reset passed.
- Spawner odds for summoning 3, 6 or 10 goblins: 89 / 10 / 1% at spawner level 1, 42 / 38 / 20% at level 10, and 10 / 35 / 55% at level 23. The odds sum correctly and shift as intended.
- Star card modal: opened with 3 cards, a click chose one and closed it, and the card pool holds 19 cards.
- Wave 5 mini-boss "Ironfang Alpha" present (9,940 HP, scale 1.9). Wave 10 colossal boss "Dread Behemoth" present (78,720 max HP, scale 2.4).
- 0 console errors and 0 page errors.
- Chase check: melee, archer and splash goblins all moved toward and damaged a target enemy placed lower in the corridor.

### 5.4 v4 regression and local recovery

After the first v4 build, a diagnostic found that the regenerated `evolution_data.js` had replaced the v3 movement bands and wave scaling. In the saved copy from before the fix, every goblin line had `minY: 0, maxY: 200, patrolY: 100`, and `MAX_WAVES` was 30 instead of 20. Because `maxY` 200 is above the corridor ceiling at y = 210, goblins were clamped to the top of the corridor.

| Movement diagnostic (30 natural-play samples per mode) | v3 baseline | v4 before fix | v4 after fix |
|---|---|---|---|
| Samples where the lowest goblin was stuck at y = 210 (`http://`) | 0 of 30 | 30 of 30 | 0 of 30 |
| Samples where the lowest goblin was stuck at y = 210 (`file:///`) | 0 of 30 | 30 of 30 | 0 of 30 |
| Downward chase: goblins moved down toward a lower enemy | not measured (harness error on v3) | no (ended at y = 210) | yes (ended near y = 451 to 454) |

The local model repaired this in two patch cycles: `v4_09` restored the v3 movement bands, `MAX_WAVES = 20` and the v3 wave scaling while keeping the v4 additions (4 of 4 edits), and `v4_10` hardened targeting so goblins hunt the enemy closest to the bottom wall (3 of 3 edits). In the final file, the movement bands match v3 and `MAX_WAVES` is 20.

## 6. Known issues and errata

1. **v3 `style.css` patch failed at the 4,096-token output limit.** The first `style.css` patch call failed with a JSON decode error at `num_predict=4096`. That failed call is **not a row** in the v3 log; this account comes from the build notes. The log holds only the retry, `v3_06_patch_style_css_retry`, which applied 1 of its 2 edits (edit index 0 failed to match). The requested v3 style selectors are present in the final `style.css`.
2. **v4 `game_sim.js` 6-method patch truncated at 8,192 tokens.** The log records `v4_02_patch_sim_core` as `erratum_json_decode_error`, with the note "6-method patch truncated at num_predict=8192; split into 2a/2b and 3a/3b at num_predict=16384". The work was then done as four smaller patches (`v4_02a`, `v4_02b`, `v4_03a`, `v4_03b`).
3. **Duplicate erratum row and a no-op rerun in v4.** The same `v4_02_patch_sim_core` erratum note appears twice (8:46:14 AM and 8:56:57 AM ET). A second `v4_02a_patch_sim_state_spawn` run at 8:57:44 AM ET returned 0 edits and applied 0. Whether the second erratum row is a second failure or a repeated log entry is not recorded.
4. **v4 regression from regenerating a whole file.** Regenerating `evolution_data.js` for v4 silently changed the movement bands and wave scaling (section 5.4). The local model fixed it, but the regression was found by a later diagnostic, not by the first v4 checks.
5. **The v3 overnight checks missed a click bug.** They reported no errors, but a real click test the next morning found the spawn button throwing `sim.spawnEnemy is not a function`, and the Star card and Reset clicks failing (section 5.2). Checks that call game functions directly can miss broken button handlers.
6. **Logging gaps.** Failed calls that raise an exception before the harness writes its record are missing from the logs (item 1). The token limits used per call, the Ollama version and the cause of the two slow v4 cycles are not recorded.
7. **Single runs.** Each cycle ran once. There is no repeat-run variance, and pass or fail comes from scripted browser checks, not from a human play session.
8. **Review status.** This report has **not yet been hand-reviewed**.

## 7. What this shows

- The local 27B model wrote and patched a growing modular game across two builds: 28 timed cycles, 100 of 101 requested patch edits applied, and every timed cycle ended normally.
- Large patch requests failed by truncation (4,096 tokens in v3, 8,192 in v4). Splitting them into smaller, more specific patches worked.
- The same local model repaired its own regressions and a click bug when given narrow prompts that named the exact values or functions to restore.

## 8. What's next

1. Hand-review this report against the run logs.
2. Make the harness log failed calls, and record `num_predict` per cycle.
3. Add real click tests to every build check, and compare regenerated files against the previous build to catch silent changes.

## 9. Data availability

Run records and check results only. The game source, prompts and art are private and are not published here.
