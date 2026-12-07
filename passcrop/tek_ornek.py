"""Messages of the single-instance channel (a local named pipe): what a second start of the program tells the
first one before it leaves."""

GOSTER = b"goster"             # show your window
ETKINLESTIR = b"etkinlestir "  # followed by the licence key of a one-click activation link ([M] 5.16.5)
AZAMI = 512                    # the first instance reads no more than this from one message
