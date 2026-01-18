# MMO RPG – 9-Week Development Plan

**Team:** 7 Programmers
**Time Investment:** ~1 hour per day per programmer
**Total Duration:** 9 weeks
**Goal:** Fully playable MMO RPG prototype meeting all required criteria

---

## Overview

This document describes a **week-by-week development schedule** for building an MMO RPG with a small team.
Work is **parallel**, roles are **flexible**, and all systems are integrated incrementally.

---

## Week 1 – Core Setup & Local Gameplay

**Goal:** A player moves in a world, server exists.

### Tasks (parallel):

* Client project setup
* Server project setup
* 1 man work

* Docker container for Windows server
* 2/3 work

* Player movement (input + physics)
* Camera follow
* 4/5 work

* Fixed update / tick loop
* Basic EXE build pipeline
* free time work

**End of week result:**

* Player moves locally
* Server runs in Docker
* Client builds to EXE

---

## Week 2 – Map, Collisions & Networking Base

**Goal:** World is real, client can connect to server.

### Tasks:

* Large map system (toward 40×40 screen size)
* World objects with collision
* Collision debugging tools
* TCP/UDP networking layer
* Dynamic port connection (no fixed ports)
* Client–server handshake

**End of week result:**

* Player collides with world
* Client connects to server reliably

---

## Week 3 – Multiplayer Movement

**Goal:** Multiple players move together smoothly.

### Tasks:

* Server-side player state storage
* Client sends movement input
* Server broadcasts player positions
* Client-side interpolation
* Spawn and disconnect handling
* Respawn at start point

**End of week result:**

* Multiple clients visible
* Smooth synchronized movement
* Respawn works correctly

---

## Week 4 – Login, UI Base & Persistence

**Goal:** Sessions feel like a real game.

### Tasks:

* Login / sign-in screen
* Player identity system
* Save player state on exit (position, HP, inventory stub)
* Load state on login
* FPS counter
* UI framework (HP bar, panels)

**End of week result:**

* Login works
* Player state persists between sessions
* FPS is displayed on screen

---

## Week 5 – Combat & Weapons

**Goal:** Fighting exists and is server-authoritative.

### Tasks:

* Weapon system
* Three weapons (melee, ranged, extra)
* Basic attack logic
* Projectile handling
* Server-side damage validation
* Weapon switching

**End of week result:**

* Players can fight
* Server controls damage and combat logic

---

## Week 6 – Skills, Items & Inventory

**Goal:** Core RPG mechanics are functional.

### Tasks:

* Skill system
* Three distinct skills
* Skill cooldown logic
* Item definitions (at least four items)
* Inventory backend (server-side)
* Inventory UI

**End of week result:**

* Skills usable with cooldowns
* Inventory opens and updates correctly

---

## Week 7 – Enemies & AI

**Goal:** Living world without players.

### Tasks:

* Enemy spawning system
* Maintain 100 enemies active at all times
* Two enemy types (melee and ranged)
* AI movement (wander / chase)
* Enemy attack logic

**End of week result:**

* 100 AI enemies active
* Enemies fight players correctly

---

## Week 8 – Loot, Death, Chat & Auto-Move

**Goal:** Full gameplay loop.

### Tasks:

* Enemy death handling
* Random loot drops (minimum 2 items per enemy)
* Item pickup logic
* Player death and respawn with full HP
* Chat system (server + UI)
* Auto-move feature (button-triggered)

**End of week result:**

* Loot drops correctly
* Respawn works as required
* Chat works
* Auto-move works

---

## Week 9 – Integration, Stability & Delivery

**Goal:** Shippable prototype.

### Tasks:

* Full system integration
* Stress testing (players + 100 enemies)
* Network edge case handling
* Security checks (server authority only)
* UI polish (HP, inventory, weapons)
* Final Docker validation
* Final EXE build

**End of week result:**

* Fully playable MMO RPG prototype
* All required features implemented and stable

---

## Required Features Checklist

* Docker-based Windows server
* Client built as EXE
* Login screen
* Save state on exit
* Large map with collisions
* Three weapons (melee and ranged included)
* Three skills
* Four items
* 100 AI enemies simultaneously
* Two enemy types (melee and ranged)
* Random loot drops
* Auto-move feature
* UI (HP, inventory, weapon display)
* Chat system
* FPS counter
* Dynamic ports only (no fixed ports)
* Proper death and respawn behavior

---

## Status

This plan is designed to be achievable within **9 weeks** with **7 programmers working ~1 hour per day**, assuming disciplined scope control and parallel execution.
