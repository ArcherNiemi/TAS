import keyboard
import time
import csv

OUTPUT_FILE = "tas_inputs.csv"
FRAME_TIME = 1/60  # 60 FPS

events = []
allowedKeys = ["up", "down", "left", "right", "z", "x", "c", "space"]
held = set()  # track which keys are currently down

def log_event(event):
    if event.name in allowedKeys:
        frame = int((time.perf_counter() - start_time) / FRAME_TIME)

        if event.event_type == "down":
            if event.name not in held:  # only log first down
                events.append([frame, event.name, "down"])
                held.add(event.name)
                print(f"{frame}: {event.name} down")

        elif event.event_type == "up":
            if event.name in held:  # only log if we thought it was held
                events.append([frame, event.name, "up"])
                held.remove(event.name)
                print(f"{frame}: {event.name} up")

print("Press ESC to stop recording.")
start_time = time.perf_counter()

keyboard.hook(log_event)
keyboard.wait("esc")

with open(OUTPUT_FILE, "w", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(["frame", "key", "action"])
    writer.writerows(events)

print(f"Recording saved to {OUTPUT_FILE}")
