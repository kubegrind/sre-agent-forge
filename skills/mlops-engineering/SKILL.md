---
name: mlops-engineering
description: Design and operate ML model deployment, versioning, monitoring, and retraining pipelines — model registries, serving infrastructure, drift detection, and rollback strategy. Use when the user is deploying a trained model to production, setting up model versioning/registry, monitoring a live model for drift, or designing a retraining pipeline. Not for training the model itself or LLM-specific integration concerns.
---

# MLOps Engineering

Serve, version, monitor and safely update trained models.

## When to Use
- Deploying a trained model to a serving endpoint
- Setting up model versioning or a model registry
- Monitoring a live model for data/prediction drift
- Designing a retraining or rollback pipeline
- Reviewing an ML deployment for reliability gaps before it ships

## When Not to Use
- The work is model training, feature engineering, or experiment design itself — that's a data science concern, not an ops one
- The system is an LLM API integration (prompt-based, not a custom-trained model), use llm-cost-optimizer for cost or code-review-security-llm for security instead
- Generic container/Kubernetes deployment mechanics unrelated to ML specifics, use docker-development/kubernetes-troubleshooting/gpu-kubernetes-troubleshooting/aws-eks-ecs-ops instead — this skill covers what's different about serving a model, not container basics

## Steps

1. **Version the artifact, not only the code.** Register the model version, training data version or hash, training commit, hyperparameters and evaluation metrics (MLflow, SageMaker, Vertex AI or a versioned store).

2. **Choose the serving path:**
   - **Batch**: simplest, with no latency SLO, but stale by the batch interval.
   - **Online**: request-time predictions. Needs latency and availability SLOs; see slo-architect.
   - **Streaming**: continuous scoring. Needs backpressure and lag monitoring.
   - Prefer batch when it meets the latency need.

3. **Monitor drift as well as uptime.** A healthy endpoint can lose accuracy silently. Alert on:
   - **Data drift**: inputs diverging from the training distribution.
   - **Prediction drift**: outputs shifting.
   - **Outcome drift**: production accuracy against the training evaluation, once ground truth arrives.

4. **Plan retraining before drift happens.** Choose scheduled, triggered or manual. A retrained model passes the same evaluation gate as the original and is never promoted automatically on completion.

5. **Roll out like any deployment.** Use canary or shadow traffic, a fast path back to the previous registered version, and a kill switch. See feature-flags-architect and argo-rollout-strategy.

6. **Track cost per prediction.** Idle GPU capacity is a common waste. Size to real traffic, and consider dynamic batching for latency-tolerant work.

## Reference Material
- Google's "Rules of ML" / MLOps maturity model — drift detection and retraining pipeline patterns
- Model registry tooling: MLflow, SageMaker Model Registry, Vertex AI Model Registry
- Composes with slo-architect (serving latency/availability SLOs), feature-flags-architect (kill switches for bad model rollouts), argo-rollout-strategy (canary deployment of a new model version)
