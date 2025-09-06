# Pomo

A pomodoro timer for the M5Stack Core2, with rotation control. When the time is over, it will vibrate.

## Usage

Turn on and rotate to choose the time. The predefined durations are 25:00, 10:00, 5:00 and 0:10 (10 seconds). The last is for debugging/testing.

> [!IMPORTANT]
> There seems to be some hardware clock drift on longer timers. I'm still not sure if it's due to something going out of sync in the code, or a
> minor hardware issue yet. The device should wave just when it needs to buzz, but will actually wake up a bit earlier and show a countdown of a
> few seconds until it vibrates. I have not dug into it because it is a nice "feature".

> [!IMPORTANT]
> Sometimes the first run will have a weird very long int instead of the expected seconds, and the system will hang. Restart, it will work fine
> after that. No idea why this is happening, and is not consistent enough to reproduce.

https://github.com/user-attachments/assets/796d96e7-a30f-4701-a05d-ba0b1be1d818

## Installation

You need to flash (with [m5burner](https://docs.m5stack.com/en/uiflow/m5burner/intro)) UIFlow2 2.3.3 or 2.3.4 on your M5Stack (without the UI or
Wifi on startup), then just copy `timer.py` as your `main.py`

### M5Stack libraries

They seem to be a mess. Documentation is sparse, and figuring out how/if something works is hit or miss. Gemini (and I guess any other LLM) will
fail very hard to do anything autonomously with these, because it will pick a "reasonable assumption for the API" and not use the real one. If you
want to do something similar, `help(modules)` and `dir(M5)` are your friend, use them to guide the LLM, and if possible provide examples of whatever
you can find for that version… but try it before. More than once "something that should work", surprise, didn't.

I have a similar project (as an Arduino project, C++) on a Lilygo T-Watch, and there the situation is similar. I have not published that because I can't figure out what I did to get the build stack working (I had to download and set up a ton of things locally to get to a building point). So, it can be worse than M5stack.
