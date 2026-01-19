# MMORPG Server Requirements
The server is the authoritative part of the game. Its responsibilities include:

## 1. World State Management
- Keep track of:
  - Player positions
  - NPCs (monsters, AI)
  - Items, inventory, world events
- Update the world state every tick (e.g., 30–60 times per second)

## 2. Player Data
- Store usernames, stats, experience, inventory
- Save progress to a database or files

## 3. Networking / Communication
- Accept connections from clients
- Receive player actions (movement, attacks, chat)
- Send updated game state to clients

## 4. Game Logic
- Combat calculations
- Movement rules
- Collision detection
- Quest/event triggers

## 5. Security
- Validate all client actions (prevent cheating)
- Control who can connect

## 6. Persistence
- Save game state in database or file system
- Handle backups