import pyautogui, time, csv

FRAME_TIME = 1/60  # 60 FPS

with open("tas_inputs.csv") as f:
    inputs = list(csv.DictReader(f))

start = time.perf_counter()
for i, inp in enumerate(inputs):
    print(time.perf_counter() - start)
    while time.perf_counter() - start < i * FRAME_TIME:
        pass
    if inp["action"] == "down":
        pyautogui.keyDown(inp["key"])
    else:
        pyautogui.keyUp(inp["key"])