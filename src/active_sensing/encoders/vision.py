"""Vision encoder: frozen frame backbone -> visual embedding e_vis(t).

Used in two places:
  * Phase 0: embed sampled video frames for unsupervised context clustering.
  * Phase 2/3: provide e_vis(t) when the camera modality is "active".

The backbone is FROZEN (no training) — DINOv2 (default) or CLIP. See IMPROVEMENTS.md §4
for why the choice of backbone materially affects cluster quality (DINO/CLIP can lock
onto background rather than hand-object interactions).
"""
from __future__ import annotations

from ..config import ContextConfig, EncoderConfig


def build_vision_encoder(ctx: ContextConfig, enc: EncoderConfig):
    """Return a callable that maps a batch of RGB frames -> embeddings [B, D].

    The returned object exposes ``.embed_dim`` and ``__call__(frames)`` where ``frames``
    is a FloatTensor[B, 3, H, W] (already normalized) or a list of PIL images.
    """
    if ctx.encoder == "dinov2":
        return _build_dinov2()
    if ctx.encoder == "clip":
        return _build_clip(ctx)
    raise ValueError(f"Unknown vision encoder: {ctx.encoder!r}")


def _build_dinov2():
    import torch

    class DINOv2Encoder:
        def __init__(self) -> None:
            # ViT-S/14 -> 384-d. Loaded via torch.hub (no extra dependency).
            self.model = torch.hub.load("facebookresearch/dinov2", "dinov2_vits14")
            self.model.eval()
            self.embed_dim = 384

        @torch.no_grad()
        def __call__(self, frames):
            return self.model(frames)  # [B, 384] CLS embedding

    return DINOv2Encoder()


def _build_clip(ctx: ContextConfig):
    import open_clip
    import torch

    class CLIPEncoder:
        def __init__(self) -> None:
            self.model, _, self.preprocess = open_clip.create_model_and_transforms(
                ctx.clip_model, pretrained=ctx.clip_pretrained
            )
            self.model.eval()
            self.embed_dim = self.model.visual.output_dim

        @torch.no_grad()
        def __call__(self, frames):
            return self.model.encode_image(frames)

    return CLIPEncoder()
