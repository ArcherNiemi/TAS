import time
import keyboard
import pandas as pd
import pyautogui
import threading

# === SETTINGS ===
RECORD_HOTKEY = "f9"
PLAYBACK_HOTKEY = "f10"
END_HOTKEY = "1"
FRAME_RATE = 30

allowedKeys = ("up", "down", "left", "right", "c", "x", "esc")
keyIndex = {k: i for i, k in enumerate(allowedKeys)}  # fast lookup

dataPath = "C:/Users/archer/Documents/GitHub/TAS/data.csv"

# === STATE ===
recording = False
playing = False
running = True
frameCounter = 0

dataListPresses = []
dataListReleases = []
pressedKeys = set()   # replaces "released" + "down" lists


# === UTILS ===
def flushData():
    """Write press/release data to CSV once recording is done."""
    df = pd.DataFrame({"data": [dataListPresses, dataListReleases]})
    df.to_csv(dataPath, index=False)


# === FRAME LOOP ===
def startFrameLoop():
    global frameCounter
    frameCounter = 0
    while running:
        frameCounter += 1
        time.sleep(1 / FRAME_RATE)


# === RECORDING ===
def startRecording():
    global recording, dataListPresses, dataListReleases, pressedKeys
    print("Recording started.")
    recording = True
    dataListPresses.clear()
    dataListReleases.clear()
    pressedKeys.clear()

    keyboard.hook(onKey)
    threading.Thread(target=startFrameLoop, daemon=True).start()


def stopRecording():
    global recording
    recording = False
    keyboard.unhook_all()
    flushData()
    print("Recording stopped and saved.")


def onKey(event):
    """Handle key presses/releases during recording."""
    if event.name not in allowedKeys:
        return

    if event.event_type == "down" and event.name not in pressedKeys:
        pressedKeys.add(event.name)
        dataListPresses.append((event.name, frameCounter))

    elif event.event_type == "up" and event.name in pressedKeys:
        pressedKeys.remove(event.name)
        dataListReleases.append((event.name, frameCounter))


# === PLAYBACK ===
def startPlayBack():
    global playing
    print("Playback started.")
    playing = True

    # Load recorded data
    df = pd.read_csv(dataPath)
    presses = eval(df["data"][0])
    releases = eval(df["data"][1])

    threading.Thread(target=startFrameLoop, daemon=True).start()

    currentPress, currentRelease = 0, 0
    while currentPress < len(presses) or currentRelease < len(releases):
        if currentPress < len(presses) and presses[currentPress][1] <= frameCounter:
            pyautogui.keyDown(presses[currentPress][0])
            currentPress += 1

        if currentRelease < len(releases) and releases[currentRelease][1] <= frameCounter:
            pyautogui.keyUp(releases[currentRelease][0])
            currentRelease += 1

        time.sleep(1 / 100)  # small delay to avoid CPU burn

    print("Playback finished.")
    playing = False


def stopPlayBack():
    global playing
    playing = False
    print("Playback stopped.")


# === HOTKEYS ===
def bindHotkeys():
    keyboard.add_hotkey(RECORD_HOTKEY, lambda: stopRecording() if recording else startRecording())
    keyboard.add_hotkey(PLAYBACK_HOTKEY, lambda: stopPlayBack() if playing else startPlayBack())
    keyboard.add_hotkey(END_HOTKEY, shutDown)


# === INIT & SHUTDOWN ===
def startUp():
    df = pd.DataFrame({"data": [[], []]})
    df.to_csv(dataPath, index=False)
    print("Data file initialized.")


def shutDown():
    global running
    running = False
    keyboard.unhook_all_hotkeys()
    keyboard.unhook_all()
    print("Shutting down.")


# === RUN ===
if __name__ == "__main__":
    print("TAS helper running.")
    print(f"Hotkeys: record={RECORD_HOTKEY}, playback={PLAYBACK_HOTKEY}, quit={END_HOTKEY}")

    bindHotkeys()

    try:
        while running:
            time.sleep(1)
    except KeyboardInterrupt:
        shutDown()
