"""Shared-representation potential-outcome network for uplift experiments."""

from collections.abc import Sequence

import torch
from torch import nn


class MultiTreatmentTARNet(nn.Module):
    """Predict one binary outcome logit per treatment arm.

    Arm 0 is the control group. The shared trunk learns representations from
    all observations; each arm-specific head predicts that arm's potential
    outcome. For a binary outcome, the estimated uplift for arm ``k`` is
    ``sigmoid(logit_k) - sigmoid(logit_0)``.

    This is a compact research baseline, not a claim that the architecture is
    state of the art. The optional MIL objective in :mod:`src.uplift.losses`
    adds bag-level treatment-control regularization.
    """

    def __init__(
        self,
        input_dim: int,
        n_treatments: int = 2,
        hidden_dims: Sequence[int] = (128, 64),
        dropout: float = 0.0,
    ) -> None:
        super().__init__()
        if input_dim <= 0:
            raise ValueError("input_dim must be positive")
        if n_treatments < 2:
            raise ValueError("n_treatments must include control and at least one treatment")
        if not hidden_dims or any(width <= 0 for width in hidden_dims):
            raise ValueError("hidden_dims must contain positive layer widths")
        if not 0.0 <= dropout < 1.0:
            raise ValueError("dropout must be in [0, 1)")

        trunk: list[nn.Module] = []
        previous_dim = input_dim
        for width in hidden_dims:
            trunk.extend((nn.Linear(previous_dim, width), nn.ReLU()))
            if dropout:
                trunk.append(nn.Dropout(dropout))
            previous_dim = width

        self.input_dim = input_dim
        self.n_treatments = n_treatments
        self.trunk = nn.Sequential(*trunk)
        self.heads = nn.ModuleList(nn.Linear(previous_dim, 1) for _ in range(n_treatments))

    def forward(self, features: torch.Tensor) -> torch.Tensor:
        """Return potential-outcome logits with shape ``[batch, arms]``."""
        if features.ndim != 2 or features.shape[1] != self.input_dim:
            raise ValueError(
                f"features must have shape [batch, {self.input_dim}], "
                f"got {tuple(features.shape)}"
            )
        representation = self.trunk(features.float())
        return torch.cat([head(representation) for head in self.heads], dim=1)

    def predict_outcomes(self, features: torch.Tensor) -> torch.Tensor:
        """Return estimated potential-outcome probabilities for every arm."""
        return self(features).sigmoid()

    def predict_uplift(self, features: torch.Tensor, treatment: int = 1) -> torch.Tensor:
        """Return estimated outcome uplift for one treatment versus control."""
        if treatment <= 0 or treatment >= self.n_treatments:
            raise ValueError("treatment must be a non-control arm in range")
        outcomes = self.predict_outcomes(features)
        return outcomes[:, treatment] - outcomes[:, 0]
