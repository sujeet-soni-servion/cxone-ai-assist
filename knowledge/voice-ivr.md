# Voice and IVR design in CXone
Tags: voice, ivr

> Illustrative sample written for this training project. Not official NiCE documentation; verify against your tenant and current product help.

## Overview
Inbound voice contacts enter through a point of contact (phone number) that starts a Studio script. The script plays prompts, collects DTMF or speech input and hands the contact to an ACD skill.

## Implementation steps
- Create a point of contact for each inbound number and assign its Studio script.
- Define hours of operation and a holiday calendar, and branch on them at the start of the script.
- Keep IVR menus to at most two levels and offer a path to an agent from every menu.
- Define a fallback branch for invalid input and no input.

## Risks
- Number porting lead time can delay go-live.
