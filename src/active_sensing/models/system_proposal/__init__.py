"""Context-age and acoustic-change variant of active sensing."""
import torch

from ..contrastive_gain.model import ActiveSensingModel


class SystemProposalModel(ActiveSensingModel):
    """Shared CfC fusion with observation-age-aware utility heads."""

    def __init__(self, cfg, dims):
        super().__init__(cfg, dims)

    def predicted_gains(self, states, arousal=None, *, observation_age=None,
                        audio_activity=None, motion_change=None):
        gains = super().predicted_gains(states, arousal)
        shape = states.shape[:-1]
        zeros = states.new_zeros(shape)
        def value(x):
            if x is None:
                return zeros
            return torch.as_tensor(x, device=states.device, dtype=states.dtype).expand(shape)
        age = value(observation_age)
        activity = value(audio_activity)
        motion = value(motion_change)
        uncertainty = torch.softmax(self.core.classifier(states), -1)
        entropy = -(uncertainty * uncertainty.clamp_min(1e-8).log()).sum(-1)
        if "camera" in gains:
            gains["camera"] = gains["camera"] + 0.02 * entropy + 0.01 * age + 0.02 * motion
        if "audio" in gains:
            gains["audio"] = gains["audio"] + 0.02 * entropy + 0.01 * age + 0.02 * activity
        return gains


def build_model(cfg, dims):
    return SystemProposalModel(cfg, dims)
