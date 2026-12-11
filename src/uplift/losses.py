"""Factual and bag-level losses for uplift networks."""

import torch
from torch.nn import functional as F


def factual_response_loss(
    outcome_logits: torch.Tensor,
    treatment: torch.Tensor,
    outcome: torch.Tensor,
) -> torch.Tensor:
    """Binary cross-entropy on the potential-outcome head that was observed."""
    if outcome_logits.ndim != 2:
        raise ValueError("outcome_logits must have shape [batch, arms]")
    treatment = treatment.reshape(-1).long().to(outcome_logits.device)
    outcome = outcome.reshape(-1).float().to(outcome_logits.device)
    if outcome_logits.shape[0] != treatment.numel() or treatment.numel() != outcome.numel():
        raise ValueError("outcome_logits, treatment, and outcome batch sizes must match")
    if treatment.numel() == 0:
        raise ValueError("empty batches are not supported")
    if treatment.min().item() < 0 or treatment.max().item() >= outcome_logits.shape[1]:
        raise ValueError("treatment contains an arm outside outcome_logits")

    factual_logits = outcome_logits.gather(1, treatment[:, None]).squeeze(1)
    return F.binary_cross_entropy_with_logits(factual_logits, outcome)


def mil_bag_loss(
    outcome_logits: torch.Tensor,
    treatment: torch.Tensor,
    outcome: torch.Tensor,
    *,
    bag_size: int = 64,
    assignment_probabilities: torch.Tensor | None = None,
    min_arm_examples: int = 1,
) -> torch.Tensor:
    """Add the paper's bag-wise ATE regularizer, generalized to multiple arms.

    For each non-control arm, rows are sorted by predicted uplift and packed
    into equal-sized bags. A bag's factual treatment/control outcomes form a
    propensity-weighted estimate of its summed treatment effect. The same
    contrast is computed from the model's predictions and squared error is
    accumulated across valid bags.

    If ``assignment_probabilities`` is omitted, each arm's minibatch frequency
    is used as its assignment probability. That fallback is appropriate only
    for randomized data with stable arm assignment. For non-uniform known
    assignment, pass a ``[batch, arms]`` matrix with each user's probability
    of assignment to each arm. The original paper is binary-treatment; the
    per-arm extension here is a project adaptation and needs independent
    benchmark validation before being treated as established.
    """
    if outcome_logits.ndim != 2:
        raise ValueError("outcome_logits must have shape [batch, arms]")
    batch_size, n_arms = outcome_logits.shape
    if n_arms < 2:
        raise ValueError("at least control and one treatment arm are required")
    if bag_size <= 0 or min_arm_examples <= 0:
        raise ValueError("bag_size and min_arm_examples must be positive")

    treatment = treatment.reshape(-1).long().to(outcome_logits.device)
    outcome = outcome.reshape(-1).float().to(outcome_logits.device)
    if batch_size != treatment.numel() or treatment.numel() != outcome.numel():
        raise ValueError("outcome_logits, treatment, and outcome batch sizes must match")
    if batch_size == 0:
        raise ValueError("empty batches are not supported")
    if treatment.min().item() < 0 or treatment.max().item() >= n_arms:
        raise ValueError("treatment contains an arm outside outcome_logits")

    if assignment_probabilities is None:
        arm_counts = torch.bincount(treatment, minlength=n_arms).to(outcome_logits.dtype)
        arm_probabilities = arm_counts / float(batch_size)
        assignment_probabilities = arm_probabilities.unsqueeze(0).expand(batch_size, -1)
    else:
        assignment_probabilities = assignment_probabilities.to(
            device=outcome_logits.device, dtype=outcome_logits.dtype
        )
        if assignment_probabilities.shape != (batch_size, n_arms):
            raise ValueError("assignment_probabilities must have shape [batch, arms]")
        if torch.any(assignment_probabilities <= 0) or torch.any(assignment_probabilities > 1):
            raise ValueError("assignment probabilities must be in (0, 1]")
        probability_sums = assignment_probabilities.sum(dim=1)
        if not torch.allclose(probability_sums, torch.ones_like(probability_sums), atol=1e-3, rtol=1e-3):
            raise ValueError("each assignment-probability row must sum to 1")

    probabilities = outcome_logits.sigmoid()
    arm_losses: list[torch.Tensor] = []

    for arm in range(1, n_arms):
        scores = (probabilities[:, arm] - probabilities[:, 0]).detach()
        ordered = torch.argsort(scores)
        for start in range(0, batch_size - bag_size + 1, bag_size):
            bag_indices = ordered[start : start + bag_size]
            bag_treatment = treatment.index_select(0, bag_indices)
            treated_indices = bag_indices[bag_treatment == arm]
            control_indices = bag_indices[bag_treatment == 0]
            if (
                treated_indices.numel() < min_arm_examples
                or control_indices.numel() < min_arm_examples
            ):
                continue

            p_t = assignment_probabilities[treated_indices, arm]
            p_c = assignment_probabilities[control_indices, 0]
            observed_treatment = (outcome[treated_indices] / p_t).sum()
            observed_control = (outcome[control_indices] / p_c).sum()
            predicted_treatment = (probabilities[treated_indices, arm] / p_t).sum()
            predicted_control = (probabilities[control_indices, 0] / p_c).sum()
            arm_losses.append(
                (observed_treatment - observed_control - predicted_treatment + predicted_control).square()
            )

    if not arm_losses:
        return outcome_logits.sum() * 0.0
    return torch.stack(arm_losses).sum()


def uplift_training_objective(
    outcome_logits: torch.Tensor,
    treatment: torch.Tensor,
    outcome: torch.Tensor,
    *,
    mil_weight: float = 0.001,
    bag_size: int = 64,
    assignment_probabilities: torch.Tensor | None = None,
    min_arm_examples: int = 1,
) -> tuple[torch.Tensor, dict[str, torch.Tensor]]:
    """Combine factual outcome learning with the MIL bag regularizer."""
    if mil_weight < 0:
        raise ValueError("mil_weight cannot be negative")
    factual_loss = factual_response_loss(outcome_logits, treatment, outcome)
    bag_loss = mil_bag_loss(
        outcome_logits,
        treatment,
        outcome,
        bag_size=bag_size,
        assignment_probabilities=assignment_probabilities,
        min_arm_examples=min_arm_examples,
    )
    total_loss = factual_loss + mil_weight * bag_loss
    return total_loss, {"factual": factual_loss, "mil_bag": bag_loss}
