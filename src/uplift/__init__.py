"""Optional PyTorch components for uplift research.

Install ``requirements-uplift.txt`` before importing this package. Keeping the
dependency separate prevents the daily paper-digest workflow from installing
PyTorch.
"""

from src.uplift.losses import uplift_training_objective
from src.uplift.model import MultiTreatmentTARNet

__all__ = ["MultiTreatmentTARNet", "uplift_training_objective"]
