---
name: mlops-engineering
description: Design and operate ML model deployment, versioning, monitoring, and retraining pipelines — model registries, serving infrastructure, drift detection, and rollback strategy. Use when the user is deploying a trained model to production, setting up model versioning/registry, monitoring a live model for drift, or designing a retraining pipeline. Not for training the model itself or LLM-specific integration concerns.
---

# MLOps Engineering

Use this skill for the production-operations side of machine learning: getting a trained model served reliably, versioned, monitored, and safely updated. Not model training/experimentation itself, and not LLM-API-integration concerns (use llm-cost-optimizer/code-review-security-llm for those).

## When to Use
- Deploying a trained model to a serving endpoint
- Setting up model versioning or a model registry
- Monitoring a live model for data/prediction drift
- Designing a retraining or rollback pipeline
- Reviewing an ML deployment for reliability gaps before it ships

## When Not to Use
- The work is model training, feature engineering, or experiment design itself — that's a data science concern, not an ops one
- The system is an LLM API integration (prompt-based, not a custom-trained model), use llm-cost-optimizer for cost or code-review-security-llm for security instead
- Generic container/Kubernetes deployment mechanics unrelated to ML specifics, use docker-development/kubernetes-troubleshooting/aws-eks-ecs-ops instead — this skill covers what's different about serving a model, not container basics

## Steps

1. **Version the model artifact, not just the code.** A model registry (MLflow, SageMaker Model Registry, Vertex AI Model Registry, or a versioned artifact store) should track: model version, training data version/hash, training code commit, hyperparameters, and evaluation metrics at registration time. Without this, a production incident has no way to answer "what exactly is running and how was it produced."

2. **Design the serving path deliberately**:
   - **Batch inference** — for non-real-time scoring (nightly recommendations, periodic risk scoring). Simpler, no latency SLO to hit, but stale by the batch interval.
   - **Real-time/online serving** — for request-time predictions. Needs an SLO (latency, availability) like any other service — pair with slo-architect for that.
   - **Streaming inference** — for continuous scoring on an event stream. Needs backpressure and lag monitoring like any streaming consumer.
   - Don't default to real-time serving if batch would satisfy the actual latency requirement — it's simpler and cheaper to operate.

3. **Monitor for drift, not just uptime.** A model can be "healthy" (serving fine, low latency) while silently degrading in accuracy because the input distribution shifted from training data. Track:
   - **Data drift** — input feature distributions diverging from the training distribution (statistical distance metrics, or simpler: feature-level summary stats trending away from baseline).
   - **Prediction drift** — the distribution of model outputs shifting even without obvious input drift.
   - **Label/outcome drift** (when ground truth becomes available with a delay) — actual accuracy/error metrics on production traffic, compared against the training-time evaluation.
   - Alert on drift the same way as any other reliability signal — a silent accuracy regression is a production incident even if nothing "crashed."

4. **Plan the retraining trigger and pipeline before drift happens**, not after. Decide: scheduled retraining (fixed cadence) vs triggered retraining (drift threshold crossed) vs manual-only. Automated retraining needs its own safety net — a retrained model should go through the same evaluation gate as the original before replacing it in production, never auto-promoted on training completion alone.

5. **Design rollback the same way as any other deployment.** A new model version is a deployment — it needs the same rollback discipline as application code: canary/shadow-traffic evaluation before full rollout, a fast rollback path to the previous registered version, and a kill switch if predictions start causing harm (bad recommendations, incorrect risk scores) faster than a full rollback can execute. Cross-reference feature-flags-architect for the kill-switch pattern and argo-rollout-strategy for canary mechanics if the model is served as a standard workload.

6. **Track cost per prediction**, especially for GPU-backed serving — idle GPU capacity provisioned for peak load is a common silent cost sink. Right-size serving infrastructure to actual traffic patterns, and consider batching/dynamic batching for throughput-sensitive, latency-tolerant workloads.

## Reference Material
- Google's "Rules of ML" / MLOps maturity model — drift detection and retraining pipeline patterns
- Model registry tooling: MLflow, SageMaker Model Registry, Vertex AI Model Registry
- Composes with slo-architect (serving latency/availability SLOs), feature-flags-architect (kill switches for bad model rollouts), argo-rollout-strategy (canary deployment of a new model version)

## Notes
- A model with no registered training-data version is undebuggable when it misbehaves in production — treat this as a blocking gap, not a nice-to-have.
- Don't conflate "the endpoint is up" with "the model is working" — uptime monitoring alone misses the most common ML production failure mode (silent accuracy degradation).
- Auto-promoting a retrained model without an evaluation gate is the ML equivalent of auto-deploying untested code — never do it, regardless of how routine retraining has become.
