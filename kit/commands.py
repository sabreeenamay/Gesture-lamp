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
    camera = bool(re.search(r"\b(camera|motion|movement)\b", words))
    microphone = bool(re.search(r"\b(microphone|mic|sound|loudness|volume)\b", words))
    wave = bool(re.search(r"\b(wav(?:e|es|ing))\b", words))
    if re.search(r"\b(gesture|clap|fist|palm|look|touch|then|speech|voice|words|face|gaze)\b", words):
        raise ValueError("Try “React to camera motion and microphone loudness.” This mode measures movement and volume.")
    if not (camera or microphone or wave) and re.search(r"\b(when|whenever|until|if|hand)\b", words):
        raise ValueError("Try “Brighten faster when I wave faster” or “React to camera motion and microphone loudness.”")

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

    if wave:
        if not re.search(r"\b(brighten\w*|brighter|fade in|light up)\b", words) or microphone:
            raise ValueError("Try “Brighten faster when I wave my hand faster.” Wave speed controls how quickly the lamp brightens.")
        return wave_behavior(command, color, brightness if percent else 100)

    if camera or microphone:
        if re.search(r"\b(blink|flash|breathe|pulse|off)\b", words):
            raise ValueError("Camera motion and microphone loudness control brightness. Try “React to sound in blue.”")
        return input_behavior(command, color, float(percent[1]) if percent else 100, camera, microphone)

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


def input_behavior(command, color, brightness, camera, microphone):
    return f"""{command!r}
import asyncio
from studio_inputs import levels

TITLE = "Reactive light"
COLOR = {color!r}
BRIGHTNESS = {brightness:g}
USE_CAMERA = {camera!r}
USE_MICROPHONE = {microphone!r}


async def run(lamps):
    brightness = 0.0
    while True:
        motion, sound = levels()
        camera_level = (motion or 0) if USE_CAMERA else 0
        mic_level = (sound or 0) if USE_MICROPHONE else 0
        target = BRIGHTNESS * (1 - (1 - camera_level) * (1 - mic_level))
        brightness += (target - brightness) * (0.32 if target > brightness else 0.13)
        for lamp in lamps:
            await lamp.set(COLOR, brightness)
        await asyncio.sleep(0.04)
"""


def wave_behavior(command, color, brightness):
    return f"""{command!r}
import asyncio
from studio_inputs import levels

TITLE = "Wave to brighten"
COLOR = {color!r}
BRIGHTNESS = {brightness:g}


async def run(lamps):
    clock = asyncio.get_running_loop().time
    previous = clock()
    last_motion = float("-inf")
    level = 0.0
    while True:
        now = clock()
        elapsed = min(0.1, now - previous)
        previous = now
        motion, _ = levels()
        if motion is not None and motion > 0.02:
            last_motion = now
            rise_per_second = 0.18 + 2.82 * motion ** 1.5
            level = min(1, level + elapsed * rise_per_second)
        elif now - last_motion > 0.3 or motion is None:
            level = max(0, level - elapsed * 0.45)
        for lamp in lamps:
            await lamp.set(COLOR, BRIGHTNESS * level)
        await asyncio.sleep(0.04)
"""
