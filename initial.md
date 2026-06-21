# Modular Active Sensing for Wearable Context Understanding
### An IMU-Driven Framework for Selective Multimodal Perception

---

## 1. Concept Overview

This project introduces a **modular active sensing framework** where an always-on IMU backbone predicts when additional sensors (camera, audio, or future modalities) are worth activating. The system maintains a continuous belief state about the user's context and selectively senses the environment based on **contrastive information gain** — the measurable prediction improvement when a modality is added.

The core idea:

> A wearable system should not sense everything all the time. Instead, it should maintain a running understanding of context from cheap, always-available signals (IMU), and only activate expensive or privacy-sensitive sensors (camera, audio) when the expected information gain justifies it.

This is not a passive fusion pipeline. It is a **closed perception-sensing loop**: the model's own uncertainty drives sensing, and new observations update the model.

---

## 2. Motivation

Modern wearable and multimodal AI systems suffer from three core limitations:

1. **Always-on sensing inefficiency** — continuous camera/audio use is energy-heavy and privacy-invasive, especially in sensitive contexts (bathrooms, private conversations).
2. **Fragmented context understanding** — independent modality models fail to maintain a unified temporal understanding across sensor gaps.
3. **No principled sensor gating** — existing approaches either sense everything or use hand-crafted rules. There is no learned policy that decides *when* sensing is worthwhile based on the current state of understanding.

### Design Goals

- Minimize sensing cost (energy + privacy) while maintaining context accuracy
- Maintain coherent temporal context across sensor gaps
- Actively decide when sensing is useful, not just how to fuse
- Be extensible: new sensors can be added with only paired training data and a small adapter module

---

## 3. Core Contribution

We introduce a **modular active sensing framework** with three key contributions:

1. **Contrastive information gain formulation** — the system measures the gap between IMU-only and IMU-plus-modality context predictions. This quantifies exactly when a sensor is worth activating, replacing vague "uncertainty" with a directly computable metric.

2. **IMU-driven temporal context modeling via Liquid Neural Networks** — the LNN maintains a continuous latent state from irregular, sparse multimodal streams, preserving memory across modality switching and sensor gaps.

3. **Plug-in modality architecture** — each additional sensor (camera, audio, location, future sensors) requires only a gain head (decides whether to activate) and an adapter (processes the observation). This makes the framework extensible to new sensing configurations without retraining the core.

---

## 4. System Architecture

```
  IMU (always on)
       │
       ▼
┌──────────────┐
│   LNN Core   │  ← maintains context state h(t) from IMU
│   h(t)       │
└──────┬───────┘
       │
       ├──────────────────────────────────────┐
       │                                      │
  ┌────┴─────────────┐              ┌─────────┴───────────┐
  │  Gain Head (cam)  │              │  Gain Head (audio)  │
  │  "Do I need to    │              │  "Do I need to      │
  │   look?"          │              │   listen?"          │
  └────┬──────────────┘              └─────────┬───────────┘
       │                                      │
  gain_cam > θ_high?                    gain_audio > θ_high?
       │                                      │
       ▼ YES                                  ▼ YES
  ┌────────────┐                       ┌────────────┐
  │  ESP32-CAM │                       │  ESP32-MIC │
  │  captures  │                       │  captures  │
  │  frame     │                       │  audio     │
  └────┬───────┘                       └────┬───────┘
       │                                     │
       ▼                                     ▼
  ┌────────────┐                       ┌────────────┐
  │  Vision    │                       │  Audio     │
  │  Adapter   │                       │  Adapter   │
  └────┬───────┘                       └────┬───────┘
       │                                     │
       └─────────────┬───────────────────────┘
                     │
                     ▼
              ┌──────────────┐
              │   LNN Core   │  ← updates h(t) with new observations
              │  h(t+1)      │
              └──────────────┘
                     │
                     ▼
              Context Prediction
              + Next Gain Estimation
                     ↺ (feedback loop)
```

**Key property:** The system forms a closed loop between perception and sensing. The LNN's own state determines what to sense next, and new observations update that state.

### 4.1 Sensor Activation Policy (Hysteresis State Machine)

Each modality has an independent state machine:

```
DORMANT ──(gain_m > θ_high)──► ACTIVE
   ▲                              │
   │                              │
   └──(gain_m < θ_low OR timeout)─┘
```

- **Activate** when `gain_m(t) > θ_high`
- **Deactivate** when `gain_m(t) < θ_low` OR maximum sensing window expires (privacy safeguard)
- **Minimum sensing duration**: 1-2 seconds to prevent flickering
- **Maximum sensing duration**: configurable per modality (e.g., 10s for camera, 5s for audio)
- **`θ_low < θ_high`** creates a hysteresis zone that prevents rapid oscillation between ON/OFF states

---

## 5. Methodology

### 5.1 Phase 0 — Data Preparation

| Step | Description |
|------|-------------|
| Video frame extraction | Extract frames at 1-2 fps from egocentric glasses recordings for all participants |
| Frame embedding | Encode each frame with CLIP ViT (frozen) or DINOv2 → d-dimensional embedding |
| Unsupervised clustering | Aggregate all frame embeddings across all participants, cluster with HDBSCAN or k-means → each frame gets a cluster ID = "context label" |
| IMU alignment | Align IMU timestamps with frame timestamps |
| Audio alignment | Align audio spectrogram windows with frame timestamps |
| Attention event marking | Mark photo/video captures and object query timestamps as sparse attention labels |
| Gaze alignment | Align gaze fixation and saccade data per frame for agreement analysis |

**Output per timestep t:** `(IMU_t, optional: frame_emb_t, optional: audio_emb_t, context_cluster_t, attention_event_t, gaze_t)`

### 5.2 Phase 1 — Encoder Selection/Training

**IMU encoder:**
- Input: sliding window of IMU data (e.g., 2-5 seconds)
- Architecture: 1D-CNN or small Transformer
- Output: motion embedding `e_imu(t)`

**Vision encoder:**
- Backbone: frozen CLIP ViT (no training needed)
- Output: visual embedding `e_vis(t)`

**Audio encoder:**
- Input: short audio spectrogram window (e.g., 2 seconds)
- Architecture: small CNN or pretrained audio model (e.g., VGGish)
- Output: audio embedding `e_audio(t)`

### 5.3 Phase 2 — LNN Context State Model

The LNN core maintains a continuous latent state `h(t)` over context categories.

```
At each timestep t:
  If no sensors active:  x(t) = e_imu(t)                    [IMU always available]
  If camera active:      x(t) = concat(e_imu(t), e_vis(t))
  If audio active:       x(t) = concat(e_imu(t), e_audio(t))
  If both active:        x(t) = concat(e_imu(t), e_vis(t), e_audio(t))

  h(t) = LNN(h(t-1), x(t))

  Output:
    p(context_t | h(t)) = softmax → distribution over K context clusters
    uncertainty(t) = entropy(p(context_t | h(t)))
```

**Training objective:** Given available modalities at time t, predict `context_cluster_t`. The LNN learns to integrate sparse observations and maintain temporal continuity across modality gaps.

**Modality dropout during training:** Randomly drop sensor observations during training (e.g., 30% camera dropout, 20% audio dropout). This forces the LNN to function with incomplete modalities and provides natural training examples for the gain head.

### 5.4 Phase 3 — Contrastive Information Gain (Sensing Policy)

This is the core contribution. For each modality `m`, we train a **gain head** that predicts whether activating that modality would improve context understanding.

#### Training the Gain Head

We train two models:
- **Model A** (IMU-only): processes only IMU features → `context_pred_A(t)`
- **Model B** (IMU + modality m): processes IMU + sensor m features → `context_pred_B(t)`

The ground-truth gain for modality m at time t:

```
gain_m(t) = CE_loss(pred_A(t), context_t) - CE_loss(pred_B(t), context_t)
```

This directly measures: *"How much does adding modality m help right now?"*

The gain head is trained to predict this quantity from IMU-only features:

```
gain_head_m(e_imu(t), h(t)) → predicted_gain_m(t)
Loss = MSE(predicted_gain_m(t), actual_gain_m(t))
```

**At inference (phone, IMU only):**

```
h(t) = LNN(IMU_1:t)
predicted_gain_m(t) = gain_head_m(h(t))

if predicted_gain_m(t) > θ_high:
    activate sensor m
    x_m(t) = adapter_m(sensor_m(t), h(t))
    h(t) = LNN(h(t), x_m(t))  # update state with new observation
```

### 5.5 Extensibility: Adding New Modalities

To add a new sensor (e.g., GPS/location, smart home data, bench sensor):

1. Collect paired data (new sensor + IMU)
2. Train a new `gain_head_m` and `adapter_m` using the contrastive procedure in Phase 3
3. Plug into the existing LNN core — no retraining of the backbone required

This makes the framework applicable to diverse sensing configurations beyond the specific devices in this study.

---

## 6. Dataset

### 6.1 Source

Egocentric multimodal wearable dataset consisting of **50-60 participants**, each with:

| Modality | Data | Availability |
|---|---|---|
| **Video** | Egocentric camera (glasses-mounted) | All participants |
| **Audio** | Ambient audio | All participants |
| **IMU** | Accelerometer, gyroscope, quaternion (from glasses) | All participants |
| **Gaze** | Fixation positions, saccade events (from glasses) | All participants |
| **Attention events** | Photo captures, video recordings, object queries | All participants (sparse, ~20 per 2-3 hr session) |
| **Ring/Watch physiology** | PPG, accelerometer, gyroscope, temperature | Subset of participants |

Each recording is approximately 2-3 hours.

### 6.2 Label Derivation Strategy

| Label type | Source | Method |
|---|---|---|
| Context categories | Video frames | Unsupervised: CLIP/DINOv2 embeddings → HDBSCAN clustering |
| Attention events | Interaction logs | Explicit user actions (photo, video, object queries) |
| Gaze engagement | Gaze data | Fixation duration, dwell time, revisits (continuous) |

**No manual labeling is required.** Context is derived unsupervised from video; attention is logged by the system.

### 6.3 Dataset Availability Constraint

The dataset paper is currently under review. This project will be submitted to a venue **after** the dataset paper is published, ensuring clean data availability and citation.

---

## 7. Evaluation Methodology

### 7.1 Offline Simulation (Primary Evaluation)

Replay each participant's recording with sensor masking:

1. Always feed IMU to the LNN
2. Apply sensing policy to decide camera/audio activation at each timestep
3. Feed camera/audio only at policy-chosen moments
4. Measure performance against always-on ground truth

### 7.2 Metrics

| Category | Metric | Description |
|---|---|---|
| **Context accuracy** | Top-1 accuracy, Top-3 accuracy | Predicted context cluster vs. ground truth cluster |
| **Context temporal consistency** | Fragmentation score | How often predictions flip between distant clusters |
| **Sensing efficiency** | Camera duty cycle, Audio duty cycle | % of time each sensor is active |
| **Attention capture** | Attention event coverage | % of user photo/video moments where camera was active |
| **Privacy reduction** | Sensitive context exposure | % of time camera/audio active in privacy-sensitive clusters |
| **Compute** | FLOPs, latency on phone | End-to-end pipeline cost |

### 7.3 Ablation Study

| Condition | Modalities | Purpose |
|---|---|---|
| A1 | IMU only | Baseline: how far can IMU alone go? |
| A2 | IMU + Audio | Does audio add value over IMU? |
| A3 | IMU + Camera | Does camera add value over IMU? |
| A4 | IMU + Camera + Audio | Full pipeline |
| A5 | IMU + Camera + Audio + Ring/Watch | Full + physiology (subset) |

**Key ablation:** Compare each condition with and without the gain head (i.e., always-on vs. active-sensing). This proves the gain head makes intelligent gating decisions, not just random or trivial ones.

### 7.4 Agreement Analysis

Correlation between gain head activations and human attention signals:
- **Photo/video captures:** Do gain head spikes precede or coincide with user capture events?
- **Gaze fixations:** Does predicted information gain correlate with moments of prolonged gaze fixation or gaze revisits?

This validates that the system's sensing decisions align with what humans find worth observing.

### 7.5 Baselines

| Baseline | Description |
|---|---|
| B1: Always-on | All sensors active at all times |
| B2: Rule-based | Handcrafted IMU thresholds (motion → activate camera) |
| B3: Quality-aware gating | Activate sensors based on signal quality metrics |
| B4: Random gating | Activate sensors randomly with same duty cycle as our method |
| B5: Transformer/LSTM multimodal fusion | Fixed all-modality fusion without gating |

### 7.6 Optional: Live Deployment Study

If timeline permits:

- Deploy the trained model on an Android phone
- Phone reads IMU (internal or from smartwatch via BLE)
- Phone sends activation commands to ESP32-S3-CAM necklace via BLE
- ESP32-S3 captures photo/audio on command, returns data or stores locally
- Small user study (3-5 participants) wearing the prototype for 1-2 hours
- Measure: perceived privacy comfort, perceived intelligence, actual sensing coverage

**Hardware:** ESP32-S3-CAM module + battery + enclosure. The module has integrated camera, microphone, BLE, and WiFi — only battery and case need to be added.

---

## 8. Training Strategy

| Phase | Objective | Data | Duration estimate |
|---|---|---|---|
| **Phase 0** | Data preparation, frame extraction, clustering | All participants' video + IMU | 1-2 weeks |
| **Phase 1** | Encoder selection/fine-tuning | Subset for validation | 1 week |
| **Phase 2** | LNN context model training | All participants, modality dropout | 1-2 weeks |
| **Phase 3** | Contrastive gain head training | All participants, paired IMU+modality data | 1-2 weeks |
| **Phase 4** | Evaluation, ablation, agreement analysis | All participants | 1-2 weeks |
| **Phase 5** | Optional: live deployment | 3-5 new participants | 1-2 weeks |

---

## 9. Expected Outcomes

1. **Significant reduction in camera/audio duty cycle** (target: >70% reduction) while maintaining >85% context tracking accuracy
2. **Gain head activations correlate with human attention events** — the system captures moments humans care about
3. **Better privacy profile** — camera/audio are inactive during stable, predictable contexts
4. **Extensible framework** — new modalities can be added with only a gain head and adapter, no retraining of the core
5. **Deployable on phone** — the IMU-only inference path runs efficiently on mobile hardware

---

## 10. Innovation Summary

| Shift | From | To |
|---|---|---|
| Sensing paradigm | Always-on multimodal fusion | IMU-driven selective activation |
| Gain formulation | Abstract uncertainty estimation | Contrastive information gain (measurable, trainable) |
| Context modeling | Fixed-supervision activity recognition | Unsupervised context discovery + temporal belief maintenance |
| Architecture | Monolithic multimodal model | Modular plug-in framework with per-modality gain heads |
| Activation policy | Binary threshold or top-k | Hysteresis state machine with min/max sensing windows |
| Extensibility | Retrain entire system for new sensors | Add gain head + adapter for new modality |

Aligned with the **routine computation** vision:
- Sensing is justified, not indiscriminate
- Context is continuous across sensor gaps
- Perception is adaptive to informational needs
- The system behaves as a minimal, efficient observer of daily life

---

## 11. Open Questions and Risks

| Question | Status | Risk level |
|---|---|---|
| How many unsupervised context clusters (K) are meaningful? | TBD — needs experimentation on actual data | Medium |
| Does IMU contain sufficient signal for context prediction? | Needs empirical validation — the entire approach depends on this | High |
| Can LNN maintain context across long sensor gaps (minutes)? | LNNs handle irregular time steps, but long gaps are untested | Medium |
| Will contrastive gain actually learn meaningful activation patterns vs. trivial correlations? | Needs agreement analysis to validate | Medium |
| Dataset paper acceptance timeline? | Under review — project submission will wait for publication | Low (strategy decided) |
| Live deployment feasibility in remaining time? | Optional — primary evaluation is offline simulation | Low |

---

## 12. Target Venue

Submit to IMWUT (or equivalent venue) **after** the dataset paper is published. Target the next available deadline after dataset acceptance to ensure clean data citation and reviewer credibility.