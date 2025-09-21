import keyboard

def handle_event(event):
    if event.name in ("left", "right"):  # Only care about left/right
        if event.event_type == "down":
            print(f"Pressed: {event.name}")
        elif event.event_type == "up":
            print(f"Released: {event.name}")

keyboard.hook(handle_event)
keyboard.wait('esc')  # Keeps the script running
