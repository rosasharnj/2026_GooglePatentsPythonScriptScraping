import sys


def main():
    # Prüfen, ob ein Argument übergeben wurde
    # sys.argv[0] ist der Skriptname, sys.argv[1] ist das erste echte Argument
    if len(sys.argv) > 1:
        # Argument nehmen und explizit als String behandeln
        eingabe = str(sys.argv[1])

        # String verdoppeln
        ergebnis = eingabe + eingabe

        # Ergebnis per print an VBA zurückgeben
        print(ergebnis)
    else:
        print("Fehler: Kein Argument erhalten")


if __name__ == "__main__":
    main()