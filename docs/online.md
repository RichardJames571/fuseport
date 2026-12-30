# Playing together

fuseport brings back the game's **Local Multiplayer** (battles and Special Move trading) and **StreetPass**. Two players
can sit in the same home or anywhere in the world. There is no account and nothing to set up on your router.

> New in 0.7.0 and experimental. If a match goes wrong, please tell us what both players saw.

## At home

Both PCs are on the same home network (Wi-Fi or cable).

1. Both players open **Multiplayer Mode** on the Main Menu, then **Local Multiplayer**.
2. The first time, fuseport asks **"Look for other players?"** (while this version knows no relay: **"Look for players on
   your home network?"**). Choose **Home network only**, or **Yes**. Nothing is sent before you answer.
3. Choose **Multiplayer Battle** or **Trade Special Moves**, as on the 3DS.
4. One player picks **Wait for opponent.** The other one sees that player in the list and picks them.

"You have no teams ready to fight" means that you have no multiplayer team yet. In Adventure Mode, open Team Edit and fill
one of the teams under "Multiplayer Mode Only".

If you don't find each other: Windows may ask whether fuseport may use the network. Allow it for private networks. Guest
Wi-Fi often keeps devices apart.

"Home network" means whatever network your PC is in. In a café, at school or in a shared flat, others in that network can
read what is sent there.

## Over the internet

Choose the same things in the game, and answer the question with **Internet too**. Players from far away are then in the
same list as players at home. If you answered before this version knew a relay, fuseport asks once more, about the internet
alone.

The two PCs don't talk to each other directly. A small server, the *relay*, passes the messages on. If this version knows
no relay, the menu says "Not possible yet" and the question is only about your home network. Play at home works without one.

If the connection breaks, the match ends and you are back in the game.

While you play with somebody, these wait until you have left the room: quick saves, restoring a backup or a cloud save,
deleting the save, changing the profile, and restarting the game.

## StreetPass

Set up your StreetPass data in the game: **Register for StreetPass** in the StreetPass menu. The first time
you open that menu, fuseport asks once whether you want to **meet players over the internet too**. After a Yes, your card waits on the relay for other players,
and theirs come to you while you play.

## What is sent, and what is kept

Nothing is sent before you say Yes, not even inside your home network, and a Yes to one thing is not a Yes to the other.

| | What is sent | What the relay keeps |
|---|---|---|
| At home | Your player card (with your hero's name), your team and the match, only inside the network your PC is in, where others in it can read them | Nothing: no relay is used |
| Over the internet | The same, through the relay | Nothing after the match |
| StreetPass | The player card and team you registered | Your newest StreetPass data, until you replace it or switch it off |

- Other players never see your internet address. The relay has to see it while you are connected, like any server.
- Your hero's name is visible to the players you meet. Don't use your real name if you don't want them to read it.
- StreetPass: with your card goes a random number, so that other players' games know you again and don't show you every
  day. It is replaced every 30 days, so nobody can follow you by it for longer than that. Your hero's name and looks stay
  the same until you change them.
- Your save, your files and your settings are never sent.

## Switching it off

Press Esc and open **Playing together**. Each kind has its own switch: Home network, Play over the internet, StreetPass
over the internet. When you switch StreetPass over the internet off, your data on the relay is deleted. When you change to
another relay, it is deleted from the old one. If a relay cannot be reached then, fuseport tries again while you play; a
relay deletes it by itself after 60 days.

The first line of that page tells you what is going on right now: looking for a player, playing with somebody, or no
connection.

## Another relay

A group of friends can run a relay of their own. All of them enter its address under Esc > Playing together > Another
relay. Leave it empty to go back to the usual one.
