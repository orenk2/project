#write functions and use proper variables name
import socket
# import struct  # will be import once we start sending more complex packets to server
# import pygame  # will be important

# data base


def player_movement():
    pass  # replace with code


def main():
    # connecting to the server, tcp connection
    client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    client.connect(("127.0.0.1", 65432))
    while True:
        # 1st part should be about doing things in game (moving,attacking...)
        # 2nd part should be about sending the changed data into server (new position, inflicting damage...)
        # 3rd part should be about receiving data from server (players + monsters locations, loot, damage...)- thread?
        # 4th part should be about rendering all new data (showing it on player screen)
        # 5th part, IDK where yet. should be about delay and music (music might be a thread) once we add it
        player_movement()
        data = "0"  # the data should be the client's new location
        client.sendall(data.encode())  # sends the client new location to the server
        break  # this is for testing, delete this once the player movement is updated
    client.close()


if __name__ == '__main__':
    main()