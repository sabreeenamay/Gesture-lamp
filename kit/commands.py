"""Convert supported light commands into standalone studio behaviors."""
import re

COLORS = {
    "amber": "#ffaa42", "blue": "#4488ff", "cyan": "#22dddd",
    "green": "#40d870", "orange": "#ff8028", "pink": "#ff72b8",
    "purple": "#a879ff", "red": "#ff4040", "teal": "#24b8a6",
    "warm white": "#ffd7a0", "white": "#ffffff", "yellow": "#ffe054",
}


def behavior_source(command):
    words = " ".join(command.lower().split())
    if re.search(r"\b(when|whenever|until|if|gesture|camera|wave|clap|fist|palm|hand|look|touch|then)\b", words):
        raise ValueError("Try a light command like “Breathe purple every 3 seconds.” Sensor commands need a custom behavior.py.")

    color_pattern = r"#[\da-f]{6}\b|\b(?:" + "|".join(COLORS) + r")\b"
    colors = re.findall(color_pattern, words)
    if "#" in words and not re.search(r"#[\da-f]{6}\b", words):
        raise ValueError("Use a six-digit color code, such as #4488ff.")
    if len(set(colors)) > 1 or re.search(r"\b(rainbow|cycle|alternate)\b", words):
        raise ValueError("Use one color per command.")
    color = COLORS.get(colors[0], colors[0]) if colors else COLORS["amber"]
    percent = re.search(r"(-?\d+(?:\.\d+)?)\s*(?:%|percent\b)", words)
    brightness = float(percent[1]) if percent else 85
    if not 0 <= brightness <= 100:
        raise ValueError("Choose a brightness between 0% and 100%.")
    duration = re.search(r"(-?\d+(?:\.\d+)?)\s*(?:seconds?\b|secs?\b|s\b)", words)
    interval = float(duration[1]) if duration else 4
    if not 0.2 <= interval <= 120:
        raise ValueError("Choose an interval between 0.2 and 120 seconds.")

    if re.fullmatch(r"(?:please )?(?:(?:turn|switch) (?:the lamp |the light |it )?off|(?:turn|switch) off (?:the lamp|the light|it)|off)[.! ]*", words):
        title, imports, loop = "Lamp off", "", "    for lamp in lamps:\n        await lamp.off()\n"
    elif re.search(r"\b(brighten(?:s|ing)?|gets? brighter|fade(?:s|ing)? in)\b", words):
        title, imports = "Gradual brightening", "import asyncio\n"
        if not duration and "slowly" in words:
            interval = 10
        loop = """    clock = asyncio.get_running_loop().time
    start = clock()
    while True:
        progress = min(1, (clock() - start) / INTERVAL)
        for lamp in lamps:
            await lamp.set(COLOR, BRIGHTNESS * progress)
        await asyncio.sleep(0.5 if progress == 1 else 0.04)
"""
    elif re.search(r"\b(breathe|breathes|breathing|pulse|pulses|pulsing|fade|fades|fading)\b", words):
        title, imports = "Breathing light", "import asyncio\nimport math\n"
        loop = """    clock = asyncio.get_running_loop().time
    start = clock()
    while True:
        phase = (clock() - start) * math.tau / INTERVAL
        level = BRIGHTNESS * (0.55 - 0.45 * math.cos(phase))
        for lamp in lamps:
            await lamp.set(COLOR, level)
        await asyncio.sleep(0.04)
"""
    elif re.search(r"\b(blink|blinks|blinking|flash|flashes|flashing)\b", words):
        if duration and interval < 1:
            raise ValueError("Choose a blink interval of at least one second.")
        title, imports = "Blinking light", "import asyncio\n"
        loop = """    while True:
        for level in (BRIGHTNESS, 0):
            for lamp in lamps:
                await lamp.set(COLOR, level)
            await asyncio.sleep(INTERVAL / 2)
"""
    elif colors or percent or re.search(r"\b(turn|switch) (?:the lamp |the light |it )?on\b", words):
        title, imports = "Steady light", "import asyncio\n"
        loop = """    while True:
        for lamp in lamps:
            await lamp.set(COLOR, BRIGHTNESS)
        await asyncio.sleep(0.5)
"""
    else:
        raise ValueError("Try “Make it blue at 40%,” “Breathe purple every 3 seconds,” “Blink pink every second,” or “Turn off.”")

    if title == "Lamp off":
        settings = ""
    else:
        settings = f"COLOR = {color!r}\nBRIGHTNESS = {brightness:g}\n"
        if title in {"Gradual brightening", "Breathing light", "Blinking light"}:
            if not duration and re.search(r"\bevery (?:a |one )?second\b", words):
                interval = 1
            settings += f"INTERVAL = {interval:g}\n"

    return f"{command!r}\n{imports}\nTITLE = {title!r}\n{settings}\n\nasync def run(lamps):\n{loop}"
