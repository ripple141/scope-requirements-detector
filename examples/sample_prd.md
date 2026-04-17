# GPU Health Checks PRD — V1

## Overview
This document defines requirements for the NVIDIA GPU Health Check toolkit, targeting
data center operators validating GB200 and H100 deployments.

**Milestones:** V1 (GA), V1.1 (patch), V2.0 (next-gen)

---

## 1. Thermal Validation

| ID | Requirement |
|----|-------------|
| T-01 | GPU junction temperature must be reported and compared against TDP thresholds |
| T-02 | HBM temperature sensors must return valid readings within ±2°C tolerance |
| T-03 | Thermal throttling events must be logged with timestamp and duration |

## 2. Memory Integrity

| ID | Requirement |
|----|-------------|
| M-01 | ECC single-bit error counts must be retrievable per GPU |
| M-02 | ECC double-bit errors must trigger immediate alert |
| M-03 | Memory bandwidth must meet minimum spec under 80% load |

## 3. NVLink Connectivity

| ID | Requirement |
|----|-------------|
| N-01 | All NVLink lanes must be active and report correct link speed |
| N-02 | NVLink error counters must be below threshold (< 100 per hour) |

## 4. Installation and Distribution

- Toolkit must install via pip with no external C dependencies on target systems
- Package must be published to internal PyPI mirror (OSS version) and NGC (non-OSS)
- CLI entry point `nvhc` must be available after install
