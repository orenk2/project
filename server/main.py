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

def add_to_player(new_player): #  if a new player is joining it will add him into this server DB
    if len(players_list) < 20:
        # if the player already exist we will need to take the new knowledge from the all servers DB
        new_player = Player(new_player[0],new_player[1],new_player[2],new_player[3],new_player[4],new_player[5])
        players_list.append(new_player)
        print(players_list)
    else:
        print("Too much players in server")
        #  move the new player into a different server

#write functions and use proper variables name
def main():
    print("this is the server main")

if __name__ == '__main__':
    main()