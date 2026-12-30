# Self-service and virtual agents
Tags: bot

> Illustrative sample written for this training project. Not official NiCE documentation; verify against your tenant and current product help.

## Overview
A virtual agent handles frequent intents over voice or chat and escalates to a live agent with context. It can be connected to CXone through Studio or a bot integration.

## Implementation steps
- Pick three to five high-volume, low-risk intents for the first release.
- Define escalation triggers: explicit request, repeated failure, negative sentiment.
- Pass collected data to the agent on escalation.
- Measure containment together with repeat contact rate.

## Risks
- Optimising containment alone can trap customers who need an agent.
