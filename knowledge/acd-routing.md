# ACD skills, teams and routing
Tags: routing

> Illustrative sample written for this training project. Not official NiCE documentation; verify against your tenant and current product help.

## Overview
ACD routing matches queued contacts to agents by skill and proficiency. Teams group agents for supervision and reporting. Priority settings control which queued contact is served first.

## Implementation steps
- Define one skill per queue and channel, using a consistent naming convention.
- Assign agents to skills with proficiency levels and group them into teams.
- Set service level thresholds and priority per skill.
- Define dispositions and unavailable codes before user acceptance testing.

## Risks
- Too many narrow skills fragment the queue and lengthen wait times.
