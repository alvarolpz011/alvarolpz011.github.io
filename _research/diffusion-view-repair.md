---
layout: writeup
title: Investigating geometric conditioning for neural rendering artifact correction
short_title: Geometry-aware diffusion view repair
context: University of Toronto · Computational Imaging · 2025
date: 2026-12-07
order: 3
people:
  - role: Co-authors
    names: Mohammadreza Tavasoli Naeini and Oleksii Nakhod
tldr: >-
  Difix3D+ uses a single-step diffusion model to repair artifacts in 3D Gaussian Splatting
  renders, looking only at RGB. We added depth and edge maps through T2I-Adapters to test
  whether geometry helps, and found that naive conditioning makes the 3D reconstruction
  worse: errors in the rendered geometry contaminate the conditioning signal, and the repair
  model solidifies artifacts instead of removing them, a failure we call Artifact Propagation.
tile_stat: Naive geometric conditioning made 3D repair worse
tile_figure: /assets/img/research/diffusion-view-repair/artifact-propagation.jpg
stats:
  - value: "32.13 vs. 31.86"
    label: Per-view PSNR, Canny conditioning against RGB-only, on clean synthetic scenes (Table 2)
  - value: "Worse"
    label: End-to-end 3DGS quality with geometric conditioning (Table 4)
pdf: /assets/reports/diffusion-view-repair.pdf
description: >-
  A course project testing whether depth and edge conditioning through T2I-Adapters improves
  Difix3D+ repair of 3D Gaussian Splatting renders, and why it does not: Artifact Propagation.
---
{% comment %}What I learned: draft for Alvaro to review{% endcomment %}

## The problem

Neural Radiance Fields (NeRF) and 3D Gaussian Splatting (3DGS) reconstruct a scene from photos and render it from new viewpoints. With sparse views or textureless regions, the renders show defects: "floaters" (density accumulated in empty space), foggy geometry, and aliasing or blur.

Difix3D+ repairs these renders with a distilled Stable Diffusion model, SD-Turbo, in a single forward pass, and the repaired images can then supervise the 3D representation. It works only in RGB, ignoring the scene geometry the pipeline already has. A common assumption is that more control helps a diffusion model, so depth or edge cues should guide it towards geometrically consistent repairs. We tested that assumption, especially when the 3D geometry is itself imperfect.

## What I built

This was a three-person course project with Mohammadreza Tavasoli Naeini and Oleksii Nakhod. The report does not divide the work by author, so this section describes what we built together.

- **Geometry-aware Difix.** We kept the SD-Turbo U-Net frozen and attached T2I-Adapter branches to its encoder. Each branch takes a normalized depth map or a Canny edge map and adds multiscale features to the matching encoder blocks; the depth + Canny variant sums two independent adapters. We trained the adapters and the VAE decoder end to end with the Difix losses: pixel-wise L2, LPIPS and a Gram-matrix style loss, weighted equally.
- **Training data.** To mimic rendering artifacts, we degraded clean images with random Gaussian blur and random downsampling followed by nearest-neighbour upsampling.
- **Real scenes first (DL3DV).** We took depth rendered from a trained 3DGS model or predicted by Depth Anything V2. The rendered depth was full of floaters, appearing as sharp, isolated objects at fixed depths; the monocular depth was cleaner but struggled with occlusions and view consistency. With noise in both the renders and the condition, we could not separate the two effects, so we moved to a controlled setting.
- **Controlled ablation (NeRF synthetic).** The Blender scenes provide perfect ground-truth RGB and depth. In Stage 1 we compared four variants on single-image restoration, each trained for 2,000 steps with the same hyperparameters: RGB-only (the Difix baseline), ground-truth depth, Canny edges from the degraded input, and depth + Canny. In Stage 2 we used the repaired images to supervise 3DGS on the Materials scene.
- **Zero-depth masking (ScanNet++).** Finally, we tried to teach the model to use depth only when it is reliable. A depth channel went straight into the U-Net, without an adapter: high-quality sensor depth on the clean-target path, and a zero tensor on the degraded-input path.

{% include figure.html src="/assets/img/research/diffusion-view-repair/geometry-aware-difix.png" alt="Two-part architecture diagram. Part A, the restoration architecture: a degraded RGB render passes through a frozen VAE encoder into the SD-Turbo U-Net, while a depth or Canny geometry map passes through a trainable T2I-Adapter whose output is added to the U-Net's encoder blocks; a VAE decoder with LoRA outputs the repaired view. Part B, the refinement loop: a 3DGS or NeRF model is rendered into noisy RGB and noisy depth, both feed the geometry-aware Difix3D+, and the cleaned view updates the 3D representation. The path from noisy depth into the repair model is drawn in red and labelled Artifact Propagation." caption="Figure 1 in the report: geometry cues enter the frozen SD-Turbo U-Net through trainable T2I-Adapters (A), and repaired views feed back into 3D optimization (B)." width=1560 height=830 %}

## Results

The central finding is Artifact Propagation: naive geometric conditioning degrades 3D reconstruction rather than improving it.

- **End to end, geometry made 3DGS worse.** When repaired images supervised 3DGS on Materials, depth + Canny produced worse accumulated geometry and lower-quality novel views than RGB-only, drifting away from the scene over 30,000 epochs while the baseline held it.
- **Per view, with perfect geometry, the effect was close to zero.** In the idealized Stage 1 setting, with clean ground-truth depth and simple degradations, every variant stayed very close to RGB-only. Canny and depth + Canny were slightly ahead on all four metrics; ground-truth depth alone was not. These small differences did not carry over to 3D.
- **Masking did not rescue it.** On ScanNet++ the zero-depth model trained stably (the report's training-progression example goes from PSNR 22.87 at epoch 0 to 27.20 at epoch 500) but still performed worse than the RGB-only Difix model.

| Variant (Stage 1, NeRF synthetic) | PSNR ↑ | SSIM ↑ | LPIPS ↓ | FID ↓ |
|---|---|---|---|---|
| RGB-only (baseline) | 31.86 | 0.9632 | 0.0279 | 15.53 |
| Depth | 31.85 | 0.9624 | 0.0282 | 15.95 |
| Canny | 32.13 | 0.9642 | 0.0272 | 14.70 |
| Depth + Canny | 32.11 | 0.9638 | 0.0273 | 15.50 |

Single-image restoration of artificially degraded scenes with ground-truth geometry. Table 2 in the report, PSNR and FID rounded to two decimals.
{: .table-note}

The mechanism is a conflict between priors. A floater, a dense blob in empty space, looks wrong to an RGB-only model, which paints over it with the background. With geometric conditioning, the floater also appears in the rendered depth map as a sharp discontinuity at a specific depth, and the adapter tells the U-Net there is an object there. The model then textures the floater instead of deleting it, and those repaired views reinforce the same error in the 3D model.

{% include figure.html src="/assets/img/research/diffusion-view-repair/artifact-propagation.jpg" alt="Grid of eight false-colour visualizations of the Materials scene at 2,000, 10,000, 20,000 and 30,000 training epochs. Top row, the RGB-only baseline: the spheres stay distinct, and the background is a noisy mix at 2,000 epochs and cooler by 10,000. Bottom row, depth + Canny: the two rows look alike at 2,000 epochs, but the background shifts to green and then red, the spheres fade, and by 30,000 epochs the image is almost entirely a uniform red field." caption="Table 4 in the report: accumulated 3DGS results on NeRF Blender Materials when supervised by the RGB-only model (top) and the depth + Canny model (bottom)." width=1380 height=630 %}

## What I learned

1. **Per-view metrics can hide end-to-end damage.** Depth + Canny scored slightly better than RGB-only on single frames and still made the 3D reconstruction worse. Evaluation has to include the downstream 3D result.
2. **A control signal is only as good as its source.** Adapters like T2I-Adapter are usually shown with clean, user-provided depth or edge maps. In repair, our depth was rendered from the same flawed 3D model we were trying to fix, so it carried the original bug, and Canny edges from blurred images add spurious lines that the adapter treats as real boundaries. Our simple sum of modalities had no way to discount a noisy channel.
3. **The RGB prior was the strongest part of the system.** It already recognized floaters as abnormal, and adding geometry overrode it. Geometry has to be validated or filtered before injection, or the model must learn to ignore it.
4. **Teaching a model when to trust geometry needs more than masking.** A zero depth map is itself a strong spatial signal, meaning empty space, and it conflicted with non-empty RGB content; the network also struggled to switch between full guidance and none. The directions we proposed are confidence-weighted fusion driven by depth uncertainty, depth from an independent monocular model such as Depth Anything V2, and an explicit geometric loss.
