"""
Fixed TAS helper script (complete)
- Records keydown/keyup tagged to a frame counter.
- Keeps hotkeys working while recording.
- Save / load JSON logs, playback with optional frame-advance stepping.

Requirements:
  pip install keyboard pyautogui
Run from terminal. Game window must have focus for playback events.
"""

import time
import json
import threading
from dataclasses import dataclass, asdict
from typing import List, Optional
import keyboard        # pip install keyboard
import pyautogui       # pip install pyautogui

# === CONFIG ===
FPS = 60
FRAME_INTERVAL = 1.0 / FPS
LOG_FILENAME = "tas_log.json"

RECORD_HOTKEY = "f9"            # toggle recording
PLAYBACK_HOTKEY = "f10"         # toggle playback
FRAME_STEP_HOTKEY = "f11"       # step one frame during frame-advance
TOGGLE_FRAME_ADVANCE = "f12"    # toggle frame-advance (playback waits for steps)

HOTKEY_NAMES = {RECORD_HOTKEY, PLAYBACK_HOTKEY, FRAME_STEP_HOTKEY, TOGGLE_FRAME_ADVANCE}

# === DATA STRUCTS ===
@dataclass
class InputEvent:
    frame: int
    event_type: str   # "down" or "up"
    key: str

# === GLOBAL STATE ===
log: List[InputEvent] = []
recording = False
playing = False
frame = 0

# handler refs so we can unhook exactly what we added
_press_hook_ref: Optional[object] = None
_release_hook_ref: Optional[object] = None

# frame counter thread controls
_frame_thread: Optional[threading.Thread] = None
_frame_thread_stop = threading.Event()

# playback thread controls
_playback_thread: Optional[threading.Thread] = None
_playback_thread_stop = threading.Event()

# frame-advance support
frame_advance_mode = False
_frame_step_event = threading.Event()


# === FRAME COUNTER ===
def _frame_counter_loop():
    """Increment the global `frame` at FPS until stop event set."""
    global frame
    last = time.perf_counter()
    while not _frame_thread_stop.is_set():
        now = time.perf_counter()
        elapsed = now - last
        if elapsed >= FRAME_INTERVAL:
            steps = int(elapsed / FRAME_INTERVAL)
            frame += steps
            last += steps * FRAME_INTERVAL
        else:
            time.sleep(max(0, FRAME_INTERVAL - elapsed))


def _ensure_frame_thread_running():
    """Start frame counter thread if not already running."""
    global _frame_thread, _frame_thread_stop
    if _frame_thread and _frame_thread.is_alive():
        return
    _frame_thread_stop.clear()
    _frame_thread = threading.Thread(target=_frame_counter_loop, daemon=True)
    _frame_thread.start()


def _stop_frame_thread():
    global _frame_thread_stop
    _frame_thread_stop.set()


# === RECORDING CALLBACKS ===
def _on_press(e):
    """Keyboard on_press handler."""
    global recording, frame
    # ignore hotkey presses so toggles keep working
    if e.name in HOTKEY_NAMES:
        return
    if not recording:
        return
    entry = InputEvent(frame=frame, event_type="down", key=e.name)
    log.append(entry)
    print(f"[REC] frame={frame} DOWN {e.name}")


def _on_release(e):
    """Keyboard on_release handler."""
    global recording, frame
    if e.name in HOTKEY_NAMES:
        return
    if not recording:
        return
    entry = InputEvent(frame=frame, event_type="up", key=e.name)
    log.append(entry)
    print(f"[REC] frame={frame} UP   {e.name}")


def start_recording():
    global recording, frame, log, _press_hook_ref, _release_hook_ref
    if recording:
        print("Already recording.")
        return
    log = []
    frame = 0
    recording = True
    print("Recording started. Press {} to stop.".format(RECORD_HOTKEY))
    _ensure_frame_thread_running()
    # register low-level handlers and save refs so we can unhook
    _press_hook_ref = keyboard.on_press(_on_press)
    _release_hook_ref = keyboard.on_release(_on_release)


def stop_recording():
    global recording, _press_hook_ref, _release_hook_ref
    if not recording:
        print("Not recording.")
        return
    recording = False
    # unhook only the handlers we added
    if _press_hook_ref is not None:
        keyboard.unhook(_press_hook_ref)
    if _release_hook_ref is not None:
        keyboard.unhook(_release_hook_ref)
    _press_hook_ref = None
    _release_hook_ref = None
    # if not playing, stop the frame thread
    if not playing:
        _stop_frame_thread()
    print(f"Recording stopped. Events recorded: {len(log)}")


# === PLAYBACK ===
def _simulate_event(ev: InputEvent):
    """Simulate a key event using pyautogui."""
    try:
        if ev.event_type == "down":
            pyautogui.keyDown(ev.key)
        else:
            pyautogui.keyUp(ev.key)
        print(f"[PLAY] frame={ev.frame} {ev.event_type.upper():4} {ev.key}")
    except Exception as ex:
        print(f"[PLAY ERR] {ev} -> {ex}")


def _playback_loop():
    """Threaded playback loop with optional frame-advance."""
    global playing, frame
    if not log:
        print("Playback log empty.")
        playing = False
        return

    frame = 0
    idx = 0
    log_sorted = sorted(log, key=lambda e: e.frame)

    _ensure_frame_thread_running()
    last_time = time.perf_counter()

    while playing and not _playback_thread_stop.is_set():
        if frame_advance_mode:
            # wait for user to step
            print(f"[FRAME ADVANCE] Waiting at frame {frame}. Press {FRAME_STEP_HOTKEY} to step.")
            _frame_step_event.clear()
            _frame_step_event.wait()
            frame += 1
        else:
            # advance based on wall clock
            now = time.perf_counter()
            elapsed = now - last_time
            if elapsed >= FRAME_INTERVAL:
                steps = int(elapsed / FRAME_INTERVAL)
                frame += steps
                last_time += steps * FRAME_INTERVAL
            else:
                time.sleep(max(0, FRAME_INTERVAL - elapsed))

        # dispatch all events scheduled up to current frame
        while idx < len(log_sorted) and log_sorted[idx].frame <= frame:
            _simulate_event(log_sorted[idx])
            idx += 1

        # finished
        if idx >= len(log_sorted):
            print("Playback finished.")
            playing = False
            break

    # stop frame thread if not recording
    if not recording:
        _stop_frame_thread()


def start_playback():
    global playing, _playback_thread, _playback_thread_stop
    if playing:
        print("Already playing.")
        return
    if not log:
        print("No log loaded to play.")
        return
    print("Playback started. Ensure game window is focused.")
    playing = True
    _playback_thread_stop.clear()
    _playback_thread = threading.Thread(target=_playback_loop, daemon=True)
    _playback_thread.start()


def stop_playback():
    global playing, _playback_thread_stop
    if not playing:
        print("Not playing.")
        return
    playing = False
    _playback_thread_stop.set()
    # wake step waiters in case frame-advance was blocking
    _frame_step_event.set()
    print("Playback stopped.")


# === SAVE / LOAD ===
def save_log(filename=LOG_FILENAME):
    data = [asdict(ev) for ev in log]
    with open(filename, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    print(f"Saved log to {filename} (events: {len(log)})")


def load_log(filename=LOG_FILENAME):
    global log
    with open(filename, "r", encoding="utf-8") as f:
        data = json.load(f)
    log = [InputEvent(**d) for d in data]
    print(f"Loaded log {filename} (events: {len(log)})")


# === FRAME-ADVANCE CONTROLS ===
def toggle_frame_advance():
    global frame_advance_mode
    frame_advance_mode = not frame_advance_mode
    print("Frame-advance mode:", frame_advance_mode)


def step_frame():
    """Signal to advance one frame when in frame-advance mode."""
    if frame_advance_mode:
        _frame_step_event.set()
        print("Stepped one frame.")
    else:
        print("Frame-advance mode is off. Toggle it with", TOGGLE_FRAME_ADVANCE)


# === SIMPLE EDITOR HELPERS ===
def print_log_summary(n=50):
    print("Log summary (first {} events):".format(n))
    for i, ev in enumerate(log[:n]):
        print(f"{i:03d}: frame={ev.frame} {ev.event_type} {ev.key}")


def edit_event(index, frame_val=None, event_type=None, key=None):
    if index < 0 or index >= len(log):
        print("Index out of range")
        return
    ev = log[index]
    if frame_val is not None:
        ev.frame = int(frame_val)
    if event_type is not None:
        if event_type not in ("down", "up"):
            print("event_type must be 'down' or 'up'")
            return
        ev.event_type = event_type
    if key is not None:
        ev.key = key
    print(f"Edited event {index}: {ev}")


def insert_event(index, frame_val, event_type, key):
    ev = InputEvent(frame=int(frame_val), event_type=event_type, key=key)
    log.insert(index, ev)
    print(f"Inserted at {index}: {ev}")


def delete_event(index):
    if index < 0 or index >= len(log):
        print("Index out of range")
        return
    removed = log.pop(index)
    print(f"Deleted event {index}: {removed}")


# === HOTKEY BINDING ===
def _bind_hotkeys():
    # toggle recording
    keyboard.add_hotkey(RECORD_HOTKEY, lambda: stop_recording() if recording else start_recording())
    # toggle playback
    keyboard.add_hotkey(PLAYBACK_HOTKEY, lambda: stop_playback() if playing else start_playback())
    # toggle frame advance mode
    keyboard.add_hotkey(TOGGLE_FRAME_ADVANCE, toggle_frame_advance)
    # step a frame when in frame-advance mode
    keyboard.add_hotkey(FRAME_STEP_HOTKEY, step_frame)


# === SHUTDOWN ===
def shutdown():
    global recording, playing
    print("Shutting down...")
    recording = False
    playing = False
    # unhook any recording hooks
    try:
        if _press_hook_ref is not None:
            keyboard.unhook(_press_hook_ref)
        if _release_hook_ref is not None:
            keyboard.unhook(_release_hook_ref)
    except Exception:
        pass
    keyboard.unhook_all_hotkeys()
    _frame_thread_stop.set()
    _playback_thread_stop.set()
    # wake any waiters
    _frame_step_event.set()
    print("Shutdown complete.")


# === RUN ===
if __name__ == "__main__":
    print("TAS helper running.")
    print(f"Hotkeys: record={RECORD_HOTKEY}, playback={PLAYBACK_HOTKEY}, toggle_frame_advance={TOGGLE_FRAME_ADVANCE}, step_frame={FRAME_STEP_HOTKEY}")
    _bind_hotkeys()
    try:
        # main loop to keep program alive
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        shutdown()