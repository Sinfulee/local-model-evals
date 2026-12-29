# photonic-apex 4.1 image generation on an Intel Arc Pro B60 (29 December 2026)

**Author:** SinfuLee Cerebral. I design and direct this lab; my AI team executes the runs and the analysis under my rules (see [CREDITS.md](../CREDITS.md)).

**Date:** 29 December 2026, 5:46 to 6:25 PM ET.

**Review status:** not yet hand-reviewed.

## Summary

We tested [photonic-apex](https://github.com/jacksonjp0311-gif/photonic-apex) 4.1.0 by James Jackson ([@unifiedenergy11](https://x.com/unifiedenergy11)), following [his post about the engine](https://x.com/unifiedenergy11/status/2137307590358876547). It is a Python front end built with NumPy and Pillow, with optional SciPy. It uses stable-diffusion.cpp to draw images on the GPU, then enlarges them to 4K or 8K and redraws selected parts. The author's description of it as a zero-PyTorch engine refers to this front end; the images themselves come from the Z-Image Turbo 6B model.

All 39 of the project's tests passed. The offline 8K benchmark reproduced every published quality metric. After a one-line change needed to run on Intel Vulkan, we made four images successfully. Both 8K presets finished faster than the author's published times on his AMD laptop: 34.8 seconds against 54.91 to 58.51 seconds for the fast preset, and 127.2 against 148.67 seconds for the Studio preset. GPU memory peaked at 13,818 MB.

## Setup

| Item | Details |
|---|---|
| Computer | Windows 11, Intel Core i5-14400F, 64 GB RAM |
| GPU | Intel Arc Pro B60 24 GB, driver 32.0.101.8976; detected as Vulkan0 with KHR_coopmat |
| Engine | photonic-apex 4.1.0, commit 84938a0, in S:\AI\sandbox-photonic-apex\repo |
| Python | 3.12.10 in a separate virtual environment; NumPy 2.6.0, Pillow 13.0.0, SciPy 1.18.1, pytest 9.2.0 |
| Image runtime | stable-diffusion.cpp master-1299-3972554, Windows Vulkan build, the version pinned by photonic-apex |
| Model | Z-Image Turbo pack z_image_turbo_hero, in S:\AI\models\photonic-apex |

The engine was reviewed on a separate Linux machine before installation, where the same tests and offline benchmark also ran. All downloads were checked against SHA-256 hashes. The eight Python packages were installed from local wheels with hash checking.

The default data folder is on C:. We set PHOTONIC_APEX_HOME, PHOTONIC_APEX_MODELS_DIR and PHOTONIC_APEX_BIN_DIR so that the engine, its runtime and its models used S:.

## Method

### Offline checks

We first ran the project's test suite and two CPU benchmarks, bench-8k and bench-4k, without loading a model. Both benchmarks use the author's published Dolomites image, assets/showcase/apex_02_dolomites_alpe_dawn_8k.webp. That file is a reduced 1920x1088 WebP; bench-8k processes it at 7680x4320 and bench-4k at 3840x2160. We compared our bench-8k receipt with the receipt published in the author's repository and checked the integrity of the receipts with verify-receipt.

### Failed starts and the local change

Two attempts failed before the first successful render:

1. The first used --optics leica_clean, the camera style listed for the author's Dolomites image and used in his README example. Version 4.1.0 rejected that option. It accepts only anamorphic, cinema_35mm, documentary and raw. We used cinema_35mm for all four renders.
2. The second failed when the image server started, with the error "SageAttention is unavailable on Vulkan0". Line 156 of src/photonic_apex/arbiter.py hard-codes the attention setting off,diffusion=sage.

We changed only that value in our copy, to auto, and kept a backup of the original file. This lets stable-diffusion.cpp choose the attention method. SageAttention is an optimized attention method; we could not compare against it on this card.

### Renders

We rendered four presets in this order: 1k, 4k, then the two 8K presets. All used the prompt from the author's README:

> Alpe di Siusi in the Italian Dolomites at first golden sunrise above silver valley mist

Every render used seed 4202, the 16:9 aspect ratio, the z_image_turbo_hero pack and cinema_35mm. None used --keep-warm, so each started the image server from scratch and the measured time includes loading the model.

GPU memory was sampled every 0.5 seconds for the whole graphics card, including about 0.2 to 0.4 GB used by the desktop.

## Results

### Offline benchmark

All 39 tests passed in 20.8 seconds.

| bench-8k metric (author's name) | Our result, same as author |
|---|---|
| Detail mass | 39.53%, 1.21 times a regular grid; 6 of 60 hotspots |
| Curl | 0.00010182 reduced to 5.687e-10, a 99.9994% reduction |
| White-balance error (RMSE) | 2.85 times lower |
| Mixed chroma error | 1.81 times lower |
| Silhouette bleed | 76.94 times lower |
| Drift | 49.8 times lower |
| MSC_hi / s_focus | 0.8797 / 0.625 |
| Depth-of-field area | 40.2% |
| Bow-tie W1 | 50.98 times closer |

The only differences between the two 8K receipts were timings, the timestamp, the path separator in the source filename, and the receipt hash that depends on those fields. Our PC used 23,541.5 ms of CPU time, against 15,584.7 ms in the author's receipt, so it was about 1.5 times slower. Elapsed time was 24.4 seconds.

bench-4k refined 5 of 15 tiles (skipping 66.7%), measured drift of 0.00045 against 0.05025 for plain Hann blending, and reported a seam value of 0.0792. It took 6,092.7 ms. The author's repository has no 4K benchmark receipt to compare with.

verify-receipt reported the author's 8K receipt and image manifest, our two benchmark receipts, and our four render receipts as valid. This check confirms that a receipt has not been altered; it does not independently establish image quality.

### GPU renders

| Preset | Output size | Engine time | Elapsed time | Peak GPU memory | Engine quality / sharpness scores | Author's time |
|---|---|---:|---:|---:|---:|---:|
| 1k | 1280x720 | 30.8 s | 31.6 s | 12,891 MB | 0.759 / 0.514 | not published |
| 4k | 3840x2176 | 67.3 s | 68.2 s | 13,818 MB | 0.829 / 0.613 | not published |
| atlas-8k (fast) | 7680x4352 | 34.8 s | 35.5 s | 13,564 MB | 0.929 / 0.844 | 54.91 s, 56.25 s, 58.51 s |
| 8k (Studio) | 7680x4352 | 127.2 s | 128.1 s | 13,589 MB | 0.916 / 0.806 | 148.67 s |

Compared with the author's closest matching images, atlas-8k took 37% less time than his 54.91-second Dolomites image, and Studio 8k took 14% less time than his 148.67-second Studio image.

| Preset | Refinement recorded in receipts |
|---|---|
| 4k | 5 of 15 tiles refined |
| atlas-8k | 1 GPU refinement pass; 4 of 252 tiles refined (98.4% skipped); seam value 0.0015 |
| Studio 8k | First a 4K stage refining 5 of 15 tiles, then 6 GPU refinement passes; 6 of 60 final tiles refined (90% skipped); seam value 0.0034 |

The fast 8K preset was quicker than the 4K preset because the presets follow different routes. The two 8K presets also use different tile sizes, so their tile counts are not directly comparable. The 8K output is 7680x4352, slightly taller than an exact 16:9 frame.

### Image inspection

All four images show mountain scenes with valley mist and sunrise light. We saw no seams or tiling lines. The 4K and Studio 8K images share nearly the same composition, with chalets in the foreground. The 1K image has clouds covering most of its lower half. The atlas-8k image has a different composition, with snow around the foreground chalets.

Both full-size center crops, which fall on distant forest and rock, look quite soft. Some softness fits the mist in the prompt, but these crops do not show fine detail at the full 8K pixel size.

The author's Dolomites image is sharper and more saturated. His atlas-8k Dolomites image scored 0.971 for quality and 0.956 for sharpness with the engine's own scoring tool; his other two atlas-8k images scored 0.977 and 0.998 for quality. His Studio reference was a Tokyo portrait and scored 0.854, lower than our 0.916 on a different subject.

### Stability

There were no crashes, display-driver resets, or Windows system errors or warnings during the renders. The image server stopped after every render.

## Differences from the author's setup

| | Author | This test |
|---|---|---|
| Computer | ASUS ROG Flow Z13, AMD Ryzen AI MAX+ 395 with Radeon 8060S, 64 GB shared memory, on AC power | Desktop with Intel Core i5-14400F and Intel Arc Pro B60 24 GB |
| Graphics backend | Vulkan | Vulkan |
| Attention | SageAttention, as set by the unmodified code | Automatic attention, after our one-line change |
| Camera style | leica_clean for the atlas-8k Dolomites image; cinema_35mm for the Studio portrait | cinema_35mm for every render |
| Subject of Studio reference | Tokyo portrait, seed 4101 | Dolomites, seed 4202 |

The author's manifest does not record the exact prompts used for his images. Our images did not reproduce the composition of his Dolomites image despite using the same seed. We do not know whether his published times also include cold starts.

## Limits

- We ran each preset once, with one prompt and one landscape scene. Repeated runs, other scenes such as people or text, warm starts, video and the optional neural upscalers were not tested.
- This was not a controlled hardware comparison. The computers, attention settings and some image settings differed.
- The offline benchmark reproduces calculations using the engine's own metrics. Repeating those calculations shows that the code gives consistent results, but it does not show that the resulting images look better to a person.
- Quality and sharpness scores also come from the engine itself. We did not use an independent image-quality metric or a blind rating. The visual comparison used the author's reduced WebP copies rather than his original PNGs.
- We did not compare the engine with plain stable-diffusion.cpp or another upscaling tool.

## Conclusion

photonic-apex works on the Intel Arc Pro B60 after the attention setting is changed, and it has enough memory headroom on a 24 GB card for its 8K presets. Adding an automatic fallback for cards without SageAttention would let Intel users run it without editing the code. The atlas-8k preset is a practical choice for quick large images. Anyone who needs fine detail at full size should inspect the output closely.

## Figures

The full views above 1K are reduced copies. The two crops are 1280x720 sections taken from the center of the original 8K files without resizing.

**1K, 30.8 seconds**

![1K render](assets/photonic-apex-b60-2026-12-29/render-1k.jpg)

**4K, 67.3 seconds**

![4K render](assets/photonic-apex-b60-2026-12-29/render-4k.jpg)

**atlas-8k, 34.8 seconds**

![atlas-8k render](assets/photonic-apex-b60-2026-12-29/render-atlas-8k.jpg)

**Studio 8K, 127.2 seconds**

![Studio 8K render](assets/photonic-apex-b60-2026-12-29/render-8k.jpg)

**atlas-8k, full-size center crop**

![atlas-8k center crop](assets/photonic-apex-b60-2026-12-29/render-atlas-8k-crop100.jpg)

**Studio 8K, full-size center crop**

![Studio 8K center crop](assets/photonic-apex-b60-2026-12-29/render-8k-crop100.jpg)

## Reproducibility

- Engine: [84938a001a5c517fd6adcc78c0ed96cbd70e9917](https://github.com/jacksonjp0311-gif/photonic-apex/tree/84938a001a5c517fd6adcc78c0ed96cbd70e9917). All 57 source files matched the reviewed manifest at installation.
- Python test dependencies: iniconfig 2.3.1, packaging 26.4, pluggy 1.7.0 and Pygments 2.21.1. pytest ran without the optional colorama package.
- The three model files total 9,410,026,404 bytes (9.41 GB).

| File | SHA-256 |
|---|---|
| Source manifest (57 files) | 3004963b8a99bc97c0d212d47d95810feb4eacd7d78aa6515e8baed57371e2e4 |
| Original arbiter.py | 9aa77ef3dd85786c0c5735901d1dc6ccbaf449f89bd6cb01aed5b1a1bc36949a |
| Modified arbiter.py | d595f653803b60b5e413059cc3660e75f9bdb1f41998506564c4da93af12fc46 |
| sd-master-3972554-bin-win-vulkan-x64.zip | 82b5a1cecd91ac2e4fb07f0ec2644d1d394ee8d45d6f5261e8bb93e771c29988 |
| z_image_turbo-Q8_0.gguf (leejet/Z-Image-Turbo-GGUF) | df1c5baa86d1398c979495a6072dbcee79444fdb884a2445582ba0769c44e9a1 |
| Qwen3-4B-Q4_K_M.gguf (unsloth/Qwen3-4B-GGUF) | f6f851777709861056efcdad3af01da38b31223a3ba26e61a4f8bf3a2195813a |
| ae.safetensors, the image decoder (Comfy-Org/Z-Image-Turbo) | afc8e28272cd15db3919bacdb6918ce9c1ed22e96cb12c4d5ed0fba823529e38 |
| Offline benchmark input image | c49f8c5a832de6484affbd9074478762fe7b4617c25aa722e95e7852ce6b949e |

Commands, from the engine folder after setting the storage variables and applying the attention change:

~~~powershell
$env:PYTHONPATH = "src"
python -m pytest -q
python -m photonic_apex.cli bench-8k assets/showcase/apex_02_dolomites_alpe_dawn_8k.webp
python -m photonic_apex.cli render "Alpe di Siusi in the Italian Dolomites at first golden sunrise above silver valley mist" --preset atlas-8k --aspect 16:9 --optics cinema_35mm --pack z_image_turbo_hero --seed 4202 --out-img render-atlas-8k.png --brief --out render-atlas-8k-receipt.json
~~~

| Original output | SHA-256 |
|---|---|
| render-1k.png | 603c97baa812530818b2e202c34076c5fa49b7d7e202e31ddc8a0715992a97a2 |
| render-4k.png | dd3b721189b90f0ddd7cf97feb55e80acceb98a4d5397d116e3bf1243b652438 |
| render-atlas-8k.png | 88cb62507e61e6c1dd523142419f462b9f4a0e8d9d7f7e4b9a9134a95567dcf8 |
| render-8k.png | 1ceb6419a54bf550ba924ab402dca5dde556383257a8eb5e28c63e9f7cbe6d4e |

Copies of the benchmark and render receipts are in [receipts.json](assets/photonic-apex-b60-2026-12-29/receipts.json), with local output paths removed. Verify integrity with the original receipts in S:\AI\sandbox-photonic-apex\results\. That folder also holds the original PNGs, logs from the failed and successful runs, and memory measurements.
