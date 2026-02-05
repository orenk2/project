import asyncio
from aioquic.asyncio import serve
from aioquic.asyncio.protocol import QuicConnectionProtocol
from aioquic.quic.configuration import QuicConfiguration
from aioquic.quic.events import StreamDataReceived
# from pkg_resources import non_empty_lines # IDK what that, so I don't wanna delete it

class Player:
    # this constructor makes the player have its big DB's stats or create a new player
    def __init__(self,nametag, x,y,health,inventory,cooldowns):
        self.inventory = []
        if nametag is not None:
            self.nametag = nametag
        else:
            self.nametag = "unknown" # this is for now, until players will have an actual nametag, all players have name
        if x is None and y is None:
            self.x = 0
            self.y = 0
        else:
            self.x = x
            self.y = y
        if health is None:
            self.health = 100
        else:
            self.health = health
        if inventory is not None:
            self.inventory.extend(inventory)
        self.cooldowns = cooldowns
class Monster:
    def __init__(self,x,y):
        self.x = x
        self.y = y
enemies_list = []
players_list = []

connected_clients = set()
clients_coordinates = {}
def add_to_player(new_player): #  if a new player is joining it will add him into this server DB
    if len(players_list) < 20:
        # if the player already exist we will need to take the new knowledge from the all servers DB
        new_player = Player(new_player[0],new_player[1],new_player[2],new_player[3],new_player[4],new_player[5])
        players_list.append(new_player)
        print(players_list)
    else:
        print("Too much players in server")
        #  move the new player into a different server

class GameServer(QuicConnectionProtocol):
    def connection_made(self, transport):
        super().connection_made(transport)
        connected_clients.add(self)  # add this client
        print(f"Client connected. Total: {len(connected_clients)}")

    def connection_lost(self, exc):
        print(f"Client disconnected.") #need to do it sometime maybe you amit??

    def quic_event_received(self, event):
        if isinstance(event, StreamDataReceived):
            msg = event.data.decode().split(" ")
            try:
                print(msg)
                player_id = int(msg[0])
                x, y = float(msg[1]), float(msg[2])
                clients_coordinates[player_id] = (x, y)
                # broadcast updated positions
                self.broadcast_positions()
            except Exception as error:
                print("Error parsing message:", error)
    def broadcast_positions(self):
        # create a simple string of all positions
        # format: "id1 x1 y1;id2 x2 y2;..."
        data = ";".join(f"{pid} {x} {y}" for pid, (x, y) in clients_coordinates.items())
        data_bytes = data.encode()
        for client in connected_clients:
            stream_id = client._quic.get_next_available_stream_id()
            client._quic.send_stream_data(stream_id, data_bytes, end_stream=True)
            client.transmit()

async def main():
    print("Starting server")
    config = QuicConfiguration(is_client=False)
    config.load_cert_chain(certfile="cert.pem", keyfile="key.pem")

    await serve(
        "0.0.0.0",
        9999,
        configuration=config,
        create_protocol=GameServer
    )
    # keep server running
    await asyncio.get_event_loop().create_future()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as e:
        print(e)
        pass