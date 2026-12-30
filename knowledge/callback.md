# Queued callback
Tags: callback

> Illustrative sample written for this training project. Not official NiCE documentation; verify against your tenant and current product help.

## Overview
Queued callback lets a caller keep their place in queue and be called back when an agent is available, reducing abandonment at peak times.

## Implementation steps
- Offer callback in the Studio script when expected wait exceeds an agreed threshold.
- Confirm the callback number and allow the caller to enter a different one.
- Define retry attempts, retry interval and what happens at end of day.
- Report callback success rate separately from abandonment.

## Risks
- Callbacks outside permitted calling hours may breach local rules.
