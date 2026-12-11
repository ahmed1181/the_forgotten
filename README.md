# THE FORGOTTEN

**A first-person horror game in short episodes, written from scratch in Python and OpenGL. No game engine.**

<!-- DEMO VIDEO: edit this file on github.com and drag the .mp4 (under 10 MB) onto the next line, then delete the line. -->
> *Demo video coming soon. To see it now, start the game and press **F10**: a hands-free tour of about 3 minutes.*

| | |
|---|---|
| ![A campfire by the lake at night](docs/screenshots/campfire.jpg) | ![Crossing the lake by canoe](docs/screenshots/canoe.jpg) |
| ![The gas station at night](docs/screenshots/gas-station.jpg) | ![The living room](docs/screenshots/house.jpg) |
| ![Your own camera, live on your phone](docs/screenshots/live-cameras.jpg) | ![LAST ROUND, the arcade cabinet](docs/screenshots/last-round.jpg) |

## Run it (Windows)

1. Install [Python 3.14](https://www.python.org/downloads/) (tick *Add to PATH*).
2. Download this project (**Code > Download ZIP**) and unzip it, or `git clone` it.
3. In the project folder:

```
py -m pip install -r requirements.txt
py main.py
```

**You need:** Windows 10 or 11 and a graphics card with OpenGL 3.3. It runs on Intel integrated graphics (UHD 630).
The first start of Episode 3 takes longer, because it builds its forest and saves it for next time.

## The episodes

### Episode 1 - The House-Sitter
Seven nights alone in a big house in the woods. Water the plants, feed Biscuit the cat, lock up. Nobody else has a
key. Five endings.

### Episode 3 - The Last Campfire
The last weekend at Lake Wren before it closes for good. Three friends, two tents, one campfire. Nobody goes in the lake
after dark. Five endings.

*(There is no Episode 2 at the moment: it was taken out of the game.)*

### Two arcade cabinets, inside Episode 1
- **LAST ROUND**: a 30-level shooting gallery in the gas station. While you play, the night waits for you.
- **SKY CANYON**: fly a plane through a canyon, with the keyboard or a home-made motion controller (MPU6050 over USB).

## Features

- **A hidden stalker.** One man who hides behind real things (trees, door frames, window edges) and steps back when you
  look at him. Twelve sightings to find.
- **Live home cameras.** Put them up, then watch them on your phone, with night vision. You can see yourself on them,
  and anything else that is really there.
- **A phone** with tasks, texts you can answer, cameras and notes.
- **Hiding.** Wardrobes, beds, a noise bar, and holding your breath. Optionally your real microphone counts too.
- **A cat** to feed and keep safe.
- **Driving**, shopping, and things in the house that change a little every night.
- **An open campground**: forest, lake, canoe, fishing, fire tower, weather and time of day.
- **Friends** who walk, sit and talk, with choices that change the story.
- **A creature that hunts by sound** and stays out of the firelight.
- **Footprints** to follow, notebooks and photographs to collect.
- **Comfort settings:** scare intensity, sound captions, camera shake, a highlight on usable things.
- **Four quality levels**, and a retro camcorder look.

## Controls

| Key | What it does |
|---|---|
| W A S D, mouse | Move, look (in the car: gas, brake, steer) |
| E | Use, pick up, open, hide, get in or out of the car. Hold it while hiding to slip out quietly |
| F | Flashlight |
| Shift | Run. **While hiding: hold your breath** |
| C or Ctrl | Crouch |
| TAB | Your phone (Episode 1) or notebook (Episode 3). Q switches the phone's tabs |
| 1 2 3 | Choose an answer; next camera |
| L | Lock or unlock a door (Episode 1) |
| V (hold) | Listen (Episode 1) |
| Q | Make everything useful glow for a moment (Episode 3) |
| Space | Hold your breath (Episode 3) |
| P or ESC | Pause, with all the controls listed |
| R | Try again after being caught |
| F3 | Show the frame rate |
| F10 | The demo tour (in the menu) |
| F11, M, [ ] | Fullscreen, mute, mouse sensitivity |

LAST ROUND: aim with the mouse, left button fires, right button uses the sights, R reloads.

**Settings** (menu > Settings): mouse sensitivity, volume, retro filter, fullscreen, brightness, graphics quality,
difficulty, scare intensity, highlight, Episode 3 look, captions, camera shake, microphone.
The microphone is off by default and needs `py -m pip install -r requirements-mic.txt`. The game only measures how loud
it is; nothing is recorded or sent anywhere.

## How it works

- **Renderer:** OpenGL 3.3 core, with hand-written GLSL shaders. Depth pre-pass, shadow maps, normal maps,
  instanced trees and grass with levels of detail, water reflections, fog, weather, skinned characters.
- **Culling:** back faces, rooms you cannot see, lights too far away to matter, and distant trees drawn as flat pictures.
- **Killer AI:** a finite state machine (patrol, investigate, chase, search, check hiding places) that hears your
  noise and remembers where you ran.
- **Pathfinding:** A* on a navigation grid built from the level, spread over several frames so it never stalls the game.
- **Levels are data:** rooms, doors, items, nights and dialogue are plain Python tables.
- **Story script:** Episode 3's scenes are Python generators, and a test robot plays the whole story to every ending.
- **Sound:** recordings with generated fallbacks, so the game still has sound if a file is missing.

## Project structure

```
main.py                 start here
game/                   the engine and Episode 1's house
  game.py               main loop, input, game states
  renderer.py, shaders.py   the OpenGL renderer
  world.py, house.py    rooms, doors, collision
  killer.py, nav.py     the killer's AI and pathfinding
  stalker.py            the man who hides
  demo.py               the F10 tour
  episodes/             Episode 1 (nights, story, cameras, cat) and Episode 3's dialogue
  campfire/             Episode 3 (its own renderer, forest, lake, story)
  minigame/             LAST ROUND
  skycanyon/            SKY CANYON
assets/                 textures, sounds, models (see CREDITS.md)
tests/                  automated tests
tools/                  asset importers, screenshot and benchmark tools
docs/                   design notes and screenshots
```

## Tests

```
py -m unittest discover -s tests
```

More than 350 tests, about 35 minutes. They need no graphics card: OpenGL is faked.

## Credits

Most textures, models and sounds are **CC0 (public domain)**:

- [Poly Haven](https://polyhaven.com): textures, furniture and props
- [Freesound](https://freesound.org): sound recordings
- [Kenney](https://kenney.nl): furniture and food models
- [OpenGameArt](https://opengameart.org): lantern, cars, pistol and other models
- [Quaternius](https://quaternius.com): the animated mannequin

Characters in Episode 3: bodies by [Renderpeople](https://renderpeople.com), animations by
[Adobe Mixamo](https://www.mixamo.com). These are not CC0: their own licences apply.

Every file, with its author and licence, is listed in **[assets/CREDITS.md](assets/CREDITS.md)**.

A university course project, made with the help of AI (Claude). All stories are fiction.
