# ClaudeTunes Phase 2 Roadmap — Review Summary

## Overall verdict
Your core direction is strong: **deterministic preprocessing (Python) + small-context reasoning (Haiku) + selective escalation** is a production-grade pattern that can deliver major wins in **cost, latency, and coaching frequency**.

## What’s great (keep as-is)
- **Clean three-layer architecture:** Layer 0 (signal shaping), Layer 1 (detection + compression), Layer 2 (reasoning + synthesis). This separation will scale.
- **“Context preparer” is the real breakthrough:** Python producing *decision-ready deltas* is what unlocks cheap, fast Haiku calls without losing quality.
- **Smart-triggering focus is correct:** Engineering time spent on *when* to call AI usually beats calling AI more often.
- **Baseline/learning mode is essential:** Prevents noisy dashboards and enables personalized coaching.

## Biggest risks (what can bite you)
### 1) JSON-on-disk @ 6Hz as the interprocess bus
This can be fragile:
- partial writes / read-while-write edge cases  
- jitter and timestamp drift (trend detection noise)  
- higher CPU/IO once you add UI + multiple agents  

**Mitigation:** atomic writes (tmp → rename) + include `seq` + `timestamp` so agents can ignore repeats/out-of-order.

### 2) “50 tokens” may be too small for consistent causal recommendations
For some issues (especially cross-domain), Haiku may need:
- a tiny bit of **context history** (e.g., last 2 anomalies)  
- relevant **setup state** (current settings that matter)  
- an explicit **confidence/uncertainty** channel  

Keep it cheap, but consider **50–200 tokens** as a practical bound.

### 3) Technique coaching vs setup tuning needs separation
Mixing these in the same loop can cause confusion:
- technique change alters telemetry  
- agents interpret as setup improvement/instability  

**Fix:** tag outputs as **TECHNIQUE**, **SETUP**, or **VALIDATION**, and display them differently.

### 4) Baseline learning assumptions (“first 3 laps”) can be unreliable
Out-laps, traffic, cold tires, experimentation, fuel differences can corrupt baselines.

**Better:** baseline by **conditions** (clean lap, temps stabilized, speed band) rather than fixed lap count.

### 5) Cost math depends on trigger policy
The architecture enables cheap calls; your **triggering policy** decides whether it stays ultra-cheap or creeps upward.

**Roadmap note:** treat trigger policy as a first-class deliverable earlier (not just “Week 3 polish”).

## Roadmap sequencing changes I’d make
### Week 1: build the “boring spine” first (non-negotiables)
Add:
1) **Common event schema** (shared shape for all agent insights)  
2) **Session state machine** (learning → active coaching → cooldown/validation)

This prevents a dashboard of unstructured one-offs.

### Week 2: do *one* domain end-to-end before building five
Instead of implementing five analyzers immediately:
- pick **one high-value domain** (tires or suspension)  
- ship detection → context → Haiku rec → dashboard → user action loop  
- then clone the pattern to other domains

You’ll discover the real payload and confidence rules faster.

### Week 3: synthesis after individual signals are trustworthy
Synthesis amplifies signal quality (or noise). Ensure each domain has:
- false-positive control  
- severity tied to lap impact  
- confidence estimates  
Then add the synthesizer.

## Two product touches that make it feel “magical”
1) **Single “Next action” line** (even with many alerts):  
   *NEXT: +5mm front ride height (confidence: high, expected: +0.4s)*

2) **Validation mode** after any recommendation:
- “hold setup constant for 2 laps”  
- “did metric improve? yes/no”  

This makes ClaudeTunes a *coach*, not just a commentator.

## Bottom line
- Architecture direction: **YES**  
- Roadmap: **nearly there**, but tighten around:
  - robust data bus + event schema  
  - conditions-aware baselines  
  - technique vs setup separation  
  - one-domain end-to-end first  
  - trigger policy earlier  
