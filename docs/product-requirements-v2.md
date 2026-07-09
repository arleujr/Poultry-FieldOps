# Product requirements — aligned scope

## Product statement

Poultry FieldOps is a mobile-first operational platform for broiler field production. The current scope connects farm workers and field technicians. It structures flock data, daily mortality, culls, weights, feed stock, feed arrivals, occurrences, and technical follow-up.

The manager workflow remains intentionally limited until reporting and management requirements are validated.

## Farm worker responsibilities

The farm worker can:

- submit daily mortality and culls;
- explicitly submit zero values;
- register scheduled weight measurements;
- register feed arrivals;
- update a silo by visible layer or estimated kilograms;
- report a problem under birds, feed, equipment, or other;
- attach a photograph or audio;
- read technician responses;
- view assigned activities.

A daily record contains no feed consumption, water consumption, temperature, weight, or occurrence field.

## Technician responsibilities

The technician can:

- manage assigned farms and active flocks;
- create and close flocks;
- view total estimated birds under responsibility;
- view cumulative mortality and culls across the portfolio;
- identify oldest, youngest, and heaviest active flocks;
- monitor missing daily records and overdue worker weighing;
- review feed stock and prepare formal feed requests;
- respond to occurrences;
- register visits, diary entries, necropsies, and swab collections;
- manage technical activities and follow-up.

The technician monitors routine worker activities but is not the normal executor of daily records or weighing.

## Manager status

The data and permission model supports team managers. The current user interface provides only a limited summary. Detailed management metrics, workload interpretation, documents, and exports are deferred until domain validation.

## Flock identity

Each flock stores:

- farm and poultry house;
- responsible technician and farm worker;
- code, sex, genetic line, and production type;
- placement date and time;
- birds received and placed;
- breeder farm and breeder flock;
- hatchery and hatch date;
- transport reference, driver, vehicle, and transport mortality;
- litter data and placement notes;
- expected withdrawal date.

## Operational metrics

Current metrics include:

- flock age;
- daily and cumulative mortality;
- cumulative mortality percentage;
- daily and cumulative culls;
- estimated birds remaining;
- latest average weight;
- accumulated and interval daily weight gain;
- current feed stock and data quality;
- estimated feed days remaining when sufficient history exists;
- pending and overdue activities.

Transport mortality is recorded separately. Missing data is never converted to zero.

## Feed stock by silo layer

A silo stores nominal capacity and a configurable number of visible layers. A worker may choose a layer or enter estimated kilograms. Layer conversion is marked as an estimate and uses:

```text
estimated stock = nominal capacity × selected layer ÷ total layers
```

This is an initial approximation. Calibration by silo model and measured history is planned.

## Problem reporting

The worker chooses one subject:

- birds;
- feed;
- equipment;
- other.

The worker describes the observation and may attach photo or audio. The worker does not classify urgency. Technician assessment and future objective triage remain separate.

## WhatsApp

Production uses Meta WhatsApp Business Platform. App and WhatsApp use the same backend use cases. Ambiguous writes require confirmation. A fake provider is retained only for development and testing.

## Non-goals

The current release does not include:

- daily feed consumption;
- water consumption;
- worker-selected severity;
- autonomous diagnosis or treatment;
- detailed manager performance monitoring;
- breeder production;
- microservices or Redis without measured need.
