"""Original contrastive information gain architecture."""
from .model import ActiveSensingModel, ModelDims


def build_model(cfg, dims):
    return ActiveSensingModel(cfg, dims)
