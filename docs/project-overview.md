# Project overview

## Purpose and users

Dukaan Dost reduces repetitive sales/support work for Pakistani online sellers.
The first fictional shop sells clothing. Customers use WhatsApp in Roman Urdu,
Urdu or English. Sellers manage the catalog and eventually conversations and COD
orders in a separate dashboard.

## Customer journey

WhatsApp product/policy question -> verified intake -> persisted store-scoped
conversation -> n8n AI agent -> evidence/live catalog tool -> grounded reply
delivered on WhatsApp. Weak evidence or ambiguous products require clarification
or seller escalation. Ordering and images extend this route in later versions.

## Scope now

Version 0.0 establishes the catalog, persistence, dashboard shells, demo policies,
research fixtures and WhatsApp prerequisites without paid models. Version 0.1
will connect real WhatsApp and retrieval after 0.0 approval.

The website customer chatbot, courier integration, online payments, voice notes
and commercial multi-shop onboarding are not part of the current foundation.
The isolation store is a test fixture, not commercial multi-tenant onboarding.

## Research

Compare keyword and multilingual retrieval, Roman Urdu normalization, and live
verification of commercial facts. The 36 initial cases are synthetic and not yet
human reviewed. Provider choice, thresholds and results remain unmeasured.
See [protocol](../research/protocol.md).
