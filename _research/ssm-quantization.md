---
layout: writeup
title: Timestep-aware mixed-precision quantization for state space models
short_title: Timestep-aware SSM quantization
context: University of Toronto · Visual and Mobile Computing Systems · 2026
date: 2026-12-07
order: 2
people:
  - role: Author
    names: Alvaro Lopez (single-author course project)
tldr: >-
  Existing quantization methods for Mamba models treat every timestep of the recurrent hidden
  state the same. I profiled that state directly in NVIDIA's MambaVision and found it grows
  predictably over the sequence, so early timesteps can run at INT4 and later ones at INT8. On
  ImageNette, a fixed schedule cuts the state's average bit width by 20.5% against uniform INT8
  for about a 1.1-point accuracy drop from FP32, and thresholds learned per layer reach 5.19 bits at
  90.14% top-1, both measured with simulated quantization.
tile_stat: 20.5% fewer bits than uniform INT8 for a 1.1-point drop from FP32
tile_figure: /assets/img/research/ssm-quantization/pareto-frontier.png
stats:
  - value: "20.5%"
    label: Fewer average bits on the hidden state than uniform INT8 (fixed schedule)
  - value: "5.19"
    label: Average bits with learned per-layer thresholds, at 90.14% top-1
  - value: "−0.41 to 0.86"
    label: Pearson correlation of scan-output and hidden-state magnitude across blocks
pdf: /assets/reports/ssm-quantization.pdf
repo: https://github.com/alvarolpz011/csc2210_project
description: >-
  A course project on timestep-aware INT4/INT8 quantization of the recurrent hidden state
  in NVIDIA's MambaVision, with fixed and learned per-layer precision thresholds.
---
{% comment %}What I learned: draft for Alvaro to review{% endcomment %}

## The problem

State space models (SSMs) such as the Mamba family keep a hidden state that is updated at every timestep. They have proven viable competitors to Transformers, whose attention is costly on long sequences. MambaVision, from NVIDIA, is a hybrid vision backbone: convolutional layers in its early stages, then Mamba blocks combined with self-attention.

Quantization lowers the numerical precision of a model to save memory and speed up inference, which matters most on edge devices, but rounding adds error. Prior work on quantizing Mamba models finds that methods designed for Transformers do not transfer well, and it treats all timesteps uniformly. It also profiles the scan output rather than the hidden state itself. My question was whether the hidden state evolves predictably enough over a sequence that early timesteps could run at lower precision than late ones.

## What I built

This was a single-author course project; the code is public at <https://github.com/alvarolpz011/csc2210_project>. I worked with MambaVision-L2 on the ImageNette validation set (3,925 images, a ten-class subset of ImageNet-1K), measuring top-1 accuracy on an NVIDIA RTX 4090.

- **Exposing the state.** In production, a fused CUDA kernel keeps the hidden state in GPU shared memory and only writes the scan output, so Python code cannot see it. I patched the MambaVisionMixer blocks to call the reference implementation instead, a pure PyTorch loop that produces numerically identical outputs, and profiled the state magnitude at every sequence position over 20 batches of 4 images. There are nine such blocks: six at Level 2 on 196 tokens and three at Level 3 on 49 tokens.
- **A two-phase INT4/INT8 schedule.** Each block quantizes its state to INT4 while the state's magnitude is below a per-layer threshold, and to INT8 after it. The threshold is a fraction α of the block's peak profiled magnitude; sweeping α from 0 to 1 runs from uniform INT8 to uniform INT4. I also tested a threshold defined relative to each layer's growth. All runs use fake quantization: values are rounded to the target precision but computed in floating point.
- **Learned thresholds.** I froze all 241 million backbone parameters and trained only the nine thresholds with quantization-aware training (QAT), starting from α = 0.6. The hard switch has no gradient, so training uses a sigmoid gate whose temperature is annealed towards the hard switch. A compression penalty in the loss stops every layer from drifting to INT8.

{% include figure.html src="/assets/img/research/ssm-quantization/state-magnitude.png" alt="Four line charts of mean magnitude against relative sequence position for MambaVision-L2 on ImageNette. Top row: the scan output for the six Level 2 blocks oscillates with no clear trend, and for the three Level 3 blocks it stays flat and then rises near the end. Bottom row: the hidden state rises gently for the Level 2 blocks and climbs steadily for the Level 3 blocks, from about 0.05 to 0.2 at the start to between about 0.57 and 1.07 at the end." caption="Figure 1 in the report: the scan output (top) against the hidden state (bottom) across the sequence, per block. Only the state grows steadily, and most strongly at Level 3." width=1300 height=987 %}

## Results

| Method (MambaVision-L2, ImageNette) | Average bits | Top-1 accuracy |
|---|---|---|
| FP32 baseline | 32 | 91.52% |
| Uniform INT8 | 8.00 | 91.41% |
| Fixed schedule, α = 0.6 | 6.36 | 90.39% |
| Learned thresholds (QAT) | 5.19 | 90.14% |
| Uniform INT4 | 4.00 | 87.80% |

Bits are the average precision of the SSM hidden state. Selected rows of Tables 3, 4 and 8 in the report.
{: .table-note}

- **The scan output is a poor proxy.** Across the nine blocks, the Pearson correlation between scan-output and state magnitude ranges from −0.41 to 0.86.
- **Growth depends on depth.** From early to late timesteps, the state grows 1.18–1.36× in Level 2 blocks and 2.09–3.95× in Level 3 blocks.
- **The profile is approximately input-independent.** Gaussian noise inputs produced growth curves very similar to real images, so a fixed schedule computed in advance is enough; no per-input switching logic is needed.
- **Fixed schedule.** α = 0.6 is the best point on the accuracy–compression frontier: 20.5% fewer bits than uniform INT8 for about a 1.1-point drop from FP32. Beyond it, accuracy falls quickly. The relative threshold gave a worse frontier at nearly every operating point.
- **Learned schedule.** QAT reached 5.19 bits at 90.14%, a point no single uniform threshold reaches: α = 0.75 uses a similar 5.22 bits but scores 88.71%. It converged to a per-layer assignment rather than switching within a layer: two Level 2 blocks stay at INT8 throughout and the other seven run entirely at INT4.

{% include figure.html src="/assets/img/research/ssm-quantization/pareto-frontier.png" alt="Line chart of validation accuracy against average bits per SSM state element. The fixed threshold sweep rises from about 87.8% at 4 bits to 91.4% at 8 bits, with a steep step between about 5.6 and 6.4 bits. The learned QAT point, a star at 5.19 bits and 90.14%, sits well above the sweep. A dotted line marks the FP32 baseline at 91.52%." caption="Figure 4 in the report: accuracy against average bits for the fixed threshold sweep and the learned thresholds." width=1034 height=733 %}

These savings are theoretical. Fake quantization keeps every value in 32-bit floats, and the reference scan is itself slower than the fused kernel (181 ms against 80 ms latency at FP32), so none of these runs is faster or smaller in memory.

## What I learned

1. **Measure the quantity you are quantizing.** The convenient signal, the scan output, does not track the hidden state. Getting at the real state meant swapping out the fused kernel, and that direct profiling is what showed the state's predictable growth and its approximate input-independence.
2. **Absolute magnitude matters, not relative growth.** Quantization error scales with how large the values are, so a threshold on absolute magnitude beat one on growth relative to each layer's starting point.
3. **A learnable threshold needs a counterweight.** Without the compression penalty, QAT drifts to uniform INT8, and the penalty's strength shapes the final layout. Getting gradients to flow at all took work: early runs trained nothing because assigning the thresholds through frozen modules dropped their gradients, and the gate saturated until I normalized it by a running average of each layer's magnitude.
4. **Simulated compression is not deployed compression.** The original plan included measuring the schedule on an edge device such as an NVIDIA Jetson Orin, but setting up Mamba's packages there proved too time-consuming, with no guarantee they would work. The next step is a fused kernel that implements the precision schedule natively, then validation on that hardware.

{% include figure.html src="/assets/img/research/ssm-quantization/learned-allocation.png" alt="Two bar charts. Left: per-layer average bits after QAT, with blocks L2.B0 and L2.B2 at 8 bits and the other seven blocks at 4 bits, against a QAT average of 5.19 bits. Right: accuracy and average bits for uniform INT8, the fixed threshold at 0.6, the learned thresholds and uniform INT4." caption="Figure 5 in the report: the per-layer bit allocation that QAT learned, and how it compares with the other methods." width=1446 height=699 %}
