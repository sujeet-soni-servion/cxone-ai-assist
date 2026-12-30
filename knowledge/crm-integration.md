# CRM integration (Salesforce, ServiceNow, Dynamics, Zendesk)
Tags: crm

> Illustrative sample written for this training project. Not official NiCE documentation; verify against your tenant and current product help.

## Overview
CRM integration provides screen pop, click-to-dial, automatic activity logging and data lookups during routing. It can be delivered with a prebuilt agent integration or through CXone APIs.

## Implementation steps
- Agree the lookup keys (caller number, case number, account id) and the CRM objects to read and write.
- Use a dedicated integration user with least privilege in both systems.
- Configure screen pop and activity logging, then map dispositions to CRM fields.
- Set a timeout and a default route when a CRM lookup fails during a call.

## Risks
- CRM API limits can throttle lookups at peak volume.
