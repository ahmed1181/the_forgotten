"""All the words in the game: dialogue scenes and the notes you find.

Speaker "" = your own thoughts / narration (drawn without a name tag).
Edit freely - the game picks scenes by id, so changing the text never breaks anything.
"""

ME = ""

SCENES = {
    # ------------------------------------------------------------------ the intro (Phase 6)
    "intro_station": [
        (ME, "Two in the morning. Nothing but trees for the last eighty miles."),
        (ME, "The needle has been sitting on empty since the last town."),
        (ME, "Fill the tank, get a coffee, keep driving. I can be home by sunrise."),
    ],
    "intro_pumped": [
        (ME, "Full. Now pay, and get something to keep my eyes open."),
    ],
    "intro_clerk": [
        ("CLERK", "Evening. Or morning, I suppose."),
        ("CLERK", "Pump two? That's forty-one even."),
        (ME, "...and a coffee. The biggest you have."),
        ("CLERK", "Pot's fresh. I'll pour it myself."),
        ("CLERK", "Long road through the forest. Folks fall asleep on it all the time."),
        ("CLERK", "Here. On the house."),
        (ME, "Thanks."),
        ("CLERK", "Drive safe now. Nobody would ever find you out there."),
    ],
    "intro_coffee": [
        (ME, "Bitter. Strange aftertaste."),
        (ME, "Whatever. Back to the car."),
    ],
    "intro_drive": [                          # one line at a time, at points along the road
        (ME, "Twenty miles to the highway."),
        (ME, "The road keeps... blurring."),
        (ME, "My arms feel like sand. That coffee was supposed to help."),
        (ME, "I can't keep my eyes open. There's a rest area up ahead - just ten minutes."),
    ],
    "intro_truck": [                          # one of these after the truck has passed
        (ME, "A truck. First thing I've seen on this road in an hour."),
        (ME, "Idiot! He nearly - no. I was on the wrong side. Wake up!"),
    ],
    "intro_roadman": [
        (ME, "...Was someone standing in the trees?"),
        (ME, "No. Nobody's out here. I'm seeing things."),
    ],
    "intro_swerve": [
        (ME, "Whoa - WAKE UP!"),
    ],
    "intro_knock": [
        (ME, "...!"),
        (ME, "Somebody is knocking on the window."),
    ],
    "intro_figure": [
        (ME, "There's a man standing right next to the door."),
        (ME, "Tall. Some kind of sack over his head."),
        (ME, "He isn't saying anything. He's just... looking at me."),
        (ME, "Start the car. START THE CAR."),
    ],
    "intro_nostart": [
        (ME, "No, no, no - come on!"),
    ],
    "intro_smash": [
        (ME, "..."),
    ],

    # ------------------------------------------------------------------ the house
    "wake": [
        (ME, "...My head."),
        (ME, "Where am I? This isn't my car."),
        (ME, "An old house. It smells like rot and candle wax."),
        (ME, "The man at the window. He dragged me here."),
        (ME, "The front door is locked. I have to find another way out - before he comes back."),
    ],
    "killer_wakes": [
        (ME, "Footsteps. Heavy ones."),
        (ME, "He's here. If he sees me, I run. If he gets close, I hide."),
    ],
    "first_body": [
        (ME, "Oh god."),
        (ME, "Someone is sitting at the table. They have been sitting there for a long time."),
        (ME, "I'm not the first one he brought here."),
    ],
    "see_car": [
        (ME, "That's my car!"),
        (ME, "The hood is up. He pulled things out of the engine."),
        (ME, "If I can find what's missing, I can drive out of here. The big garage door must open somehow."),
    ],
    "cellar": [
        (ME, "A cellar. Damp and cold."),
        (ME, "If I lock the pantry behind me... no. He has the keys to everything here."),
    ],
    "first_key": [
        (ME, "A key. Real, heavy, cold."),
        (ME, "Now I just need to find what it opens."),
    ],
    "gate_key": [
        (ME, "A big old padlock key, hidden in a toy chest."),
        (ME, "The gate at the end of the driveway had a chain on it. This has to be it."),
    ],
    "garage_key": [
        (ME, "A key with a paper tag. It says GARAGE."),
    ],
    "pistol": [
        (ME, "A pistol. The man at the desk never got to use it."),
        (ME, "It won't stop him for good. But it might put him down long enough for me to run."),
        (ME, "Left mouse button to shoot, Q to put it away. Every bullet counts."),
    ],
    "first_part": [
        (ME, "This belongs in my car."),
        (ME, "Battery, spark plugs, fuel, keys. Find them all, put them back, and drive."),
    ],
    "car_keys": [
        (ME, "My keys. My actual car keys."),
        (ME, "My little keychain from home is still on them."),
    ],
    "first_medkit": [
        (ME, "A first aid kit. Press H when I'm hurt."),
    ],
    "first_rat": [
        (ME, "Rats. Big ones, fat from whatever they eat down here."),
        (ME, "If one comes at me, I'll swing the flashlight - left mouse button."),
    ],
    "first_shot": [
        (ME, "He went down!"),
        (ME, "He's already moving. Run. RUN."),
    ],
    "ending_foot": [
        (ME, "The gate is open. The road is right there."),
        (ME, "I don't look back. I don't stop running until I see headlights."),
        (ME, "Somewhere behind me, the house goes quiet again. Waiting for the next one."),
    ],
    "ending_car": [
        (ME, "The engine roars. The gate bursts open in front of me."),
        (ME, "In the mirror, a tall shape stands in the driveway, watching me go."),
        (ME, "I drive until the sun comes up. I never take the forest road again."),
    ],
}

# Notes lying around the house: id -> (title, body). Read them with E; they stay where they are.
NOTES = {
    "note_welcome": ("TO WHOEVER IS NEXT",
                     "If you are reading this, he brought you here too.\n"
                     "Don't run when he can see you - he is faster than you think. Find a wardrobe or "
                     "crawl under a bed, and hold your breath when he comes close.\n"
                     "He checks hiding places when he is angry. Don't let him see you get in.\n"
                     "- M."),
    "note_kitchen": ("SHOPPING LIST?",
                     "flour, lamp oil, rat poison (MORE)\n"
                     "He keeps the pantry locked. The key is upstairs by his bed, on the nightstand. "
                     "The way down to the cellar is behind that door.\n"
                     "The garage key hangs on the counter. He never bothers to hide it."),
    "note_study": ("DIARY, LAST PAGE",
                   "Found my father's pistol in the desk. Only two bullets in it. There must be more "
                   "somewhere in this house.\n"
                   "I shot him once. He went down like a sack of stones - and got back up twelve "
                   "seconds later. The second time, it was less. He learns.\n"
                   "Don't waste them. A shot is the loudest thing in this house."),
    "note_garage": ("HIS NOTES",
                    "Strip every car. Nobody comes looking for a car that can't leave.\n"
                    "Battery - cellar, on the crates.\n"
                    "Plugs - shed bench.\n"
                    "Fuel - drained into a can, greenhouse.\n"
                    "Keys - with the others, upstairs, the very top of the house."),
    "note_children": ("A CHILD'S DRAWING",
                      "a house, a big man, little stick people in a row.\n"
                      "Daddy says the gate key stays in my toy box so nobody can ever leave. "
                      "I am not allowed to play with it."),
    "note_cellar": ("SCRATCHED INTO A BOARD",
                    "THE RATS COME OUT OF THE WALLS. STAMP ON THEM. THEY BITE.\n"
                    "The front door key is on the workbench next door. He thinks nobody gets this far."),
    "note_attic": ("A LEDGER",
                   "Names, dates, license plates. Dozens of them, going back years.\n"
                   "The last column only says: NOBODY CAME.\n"
                   "At the bottom, in fresh ink, an empty line. Waiting for your name."),
}

# When something happens for the first time, play this scene (id of the moment -> scene id).
FIRSTS = {
    "room:dining": "first_body",
    "room:garage": "see_car",
    "room:cellar": "cellar",
    "item:pantry_key": "first_key",
    "item:front_key": "first_key",
    "item:gate_key": "gate_key",
    "item:garage_key": "garage_key",
    "item:pistol": "pistol",
    "item:battery": "first_part",
    "item:spark_plugs": "first_part",
    "item:fuel_can": "first_part",
    "item:car_keys": "car_keys",
    "item:medkit": "first_medkit",
    "rat": "first_rat",
    "shot": "first_shot",
    "killer": "killer_wakes",
}
