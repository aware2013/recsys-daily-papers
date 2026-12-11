# Initial uplift model prototype

This folder documents the first model-structure change inspired by **Multiple
Instance Learning for Uplift Modeling** (Zhao et al., CIKM 2022,
[arXiv:2312.09639](https://arxiv.org/abs/2312.09639)). The paper adds a bag-wise
ATE regularizer to a two-model uplift learner: instances are grouped by nearby
predicted uplift, and the model is trained to match the observed treatment vs
control effect for each group.

The prototype lives in `src/uplift/`:

- `MultiTreatmentTARNet` shares a feature trunk and has one potential-outcome
  head per arm. Arm `0` is control; uplift for arm `k` is `mu_k(x) - mu_0(x)`.
- `uplift_training_objective` combines factual binary cross-entropy with a
  bag-wise ATE regularizer. It can accept known per-user assignment
  probabilities; otherwise it estimates constant arm probabilities from the
  minibatch, which is intended only for randomized assignments.
- The source paper studies binary treatment. The multiple-treatment version in
  this project is an adaptation, not a reproduced result.

The model is not connected to the daily paper workflow yet and has not been
trained or benchmarked. In particular, this does **not** show an improvement
over a baseline. Use the optional dependency file from the repository root:

```bash
python -m pip install -r requirements-uplift.txt
```

Next steps are to validate treatment encoding and assignment probabilities for
the chosen public dataset, add a reproducible CPU training entrypoint, and
compare the plain multi-head baseline with the MIL-regularized variant using
the fixed-budget policy-value metric. The paper's reported AUUC gains are not
evidence that this adaptation improves MT-LIFT or Lazada.
