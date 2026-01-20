import socket
# import struct  # will be important once we send packets from server to client (complex ones)

# database(players[class], monsters[class]...)


def main():
    # making the server itself, port and ip
    host = '127.0.0.1'  # currently sends to the same computer
    port = 65432
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.bind((host, port))
    server.listen()
    server.setblocking(False)  # makes the server into a non-blocking one
    print("server is online")
    while True:
        # try to accept new client
        try:
            # conn = socket used to communicate with ONE specific client
            # addr = (ip, port) of that client
            conn, addr = server.accept()
            conn.setblocking(False)
            print("new client:", addr)
            if conn:
                data = conn.recv(8)
                if data:
                    location = data.decode()
                    print("location is:", location)
                else:
                    conn.close()
        except BlockingIOError:
            pass  # no client trying to connect right now


if __name__ == '__main__':
    main()