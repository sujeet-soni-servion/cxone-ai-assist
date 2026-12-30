# Call recording, PCI DSS, GDPR and HIPAA considerations
Tags: recording, compliance

> Illustrative sample written for this training project. Not official NiCE documentation; verify against your tenant and current product help.

## Overview
Recording and data retention must follow consent law and industry rules. Payment card data must not be stored in recordings or transcripts.

## Implementation steps
- Play a recording consent announcement before recording starts, per jurisdiction.
- Pause and resume, or mask, recording while payment card details are captured.
- Set retention periods and deletion procedures for recordings and transcripts.
- Restrict playback by role and review access logs.

## Risks
- Manual pause and resume is error-prone; prefer automated masking or a secure payment IVR.
