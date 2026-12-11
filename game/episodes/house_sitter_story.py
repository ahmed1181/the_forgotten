"""Episode 1 - THE HOUSE-SITTER: every word the player reads.

Fictional. Inspired by the many real accounts of "phantom boarders": people found living
unnoticed inside someone else's home. No real case, person or place is depicted.
"""

TITLE = "THE HOUSE-SITTER"
TAGLINE = "Seven nights. A quiet house in the woods. Easy money."
CARD = ["The following story is inspired by true accounts.",
        "Names and places have been changed."]
WARNING = ["This episode contains stalking, home intrusion and moments of sudden fear.",
           "Play with headphones."]

NIGHT_CARDS = {
    1: ("NIGHT ONE", "FRIDAY, 8:40 PM"),
    2: ("NIGHT TWO", "SATURDAY, 6:50 PM"),
    3: ("NIGHT THREE", "MONDAY, 7:10 PM"),
    4: ("NIGHT FOUR", "TUESDAY, 8:30 PM"),
    5: ("NIGHT FIVE", "WEDNESDAY, 6:40 PM"),
    6: ("NIGHT SIX", "THURSDAY, 7:00 PM"),
    7: ("THE LAST NIGHT", "FRIDAY, 3:12 AM"),
}
NIGHT_TITLES = {1: "ARRIVAL", 2: "GROCERIES", 3: "THE NEIGHBORS", 4: "THE STORM", 5: "THE CAMERAS",
                6: "THE CALLS", 7: "THE LONG NIGHT"}
PROLOGUE_CARD = ("PROLOGUE", "FRIDAY, 8:05 PM  -  THE LAST GAS STATION ON ROUTE 9")
# the phone's clock: (hour, minute, "AM"/"PM") when each night starts; it runs a minute per 10 s
CLOCK = {1: (8, 5, "PM"), 2: (6, 50, "PM"), 3: (7, 10, "PM"), 4: (8, 30, "PM"), 5: (6, 40, "PM"),
         6: (7, 0, "PM"), 7: (3, 12, "AM")}

# tasks per night: (id, text). Later tasks appear when their 'after' task is done.
TASKS = {
    1: [("fuel", "Fill up the tank at pump 2", None),
        ("pay", "Pay inside", "fuel"),
        ("drive", "Drive to the Hallorans' house (gravel driveway on the left)", "pay"),
        ("bag", "Grab your bag from the car", "drive"),
        ("key", "Find the spare key (under the garden gnome)", "drive"),
        ("inside", "Let yourself in", "key"),
        ("note", "Read Diane's note in the kitchen", "inside"),
        ("plants", "Water the plants in the sunroom", "note"),
        ("trash", "Take the trash out to the bin by the road", "note"),
        ("bed", "Go to bed - guest room, upstairs", ("plants", "trash", "bag"))],
    2: [("list", "Diane texted. Check your phone (TAB)", None),
        ("to_store", "Drive to the gas station (turn right onto the road)", "list"),
        ("shop", "Get everything on Diane's list", "to_store"),
        ("pay2", "Pay at the counter", "shop"),
        ("drive", "Drive back to the house (driveway on the left)", "pay2"),
        ("groceries", "Put the groceries in the fridge", "drive"),
        ("dinner", "Heat up dinner in the microwave", "groceries"),
        ("mail", "Check the mailbox by the road", "dinner"),
        ("tv", "Watch some TV in the living room", "mail"),
        ("lock", "Lock the front and back doors", "tv"),
        ("bed", "Go to bed", "lock")],
    3: [("feed", "Feed Biscuit (her bowls are in the kitchen)", None),
        ("dish", "Take the casserole dish back to the Pruitts (across the road)", None),
        ("shed", "Fix the banging shed door (toolbox in the garage)", None),
        ("bed", "Go to bed", ("feed", "dish", "shed"))],
    4: [("shutters", "Close the storm shutters downstairs", None),
        ("feed", "Feed Biscuit", None),
        ("leak", "The roof is leaking upstairs. Bucket (laundry room)", "shutters"),
        ("cook", "Make some soup on the stove", "shutters"),
        ("power", "Power's out. Spare fuse (basement utility room), then the fuse box", "cook"),
        ("cat", "Where is Biscuit? Find her", "power"),
        ("listen", "Something in the storage room. Hold V at its door and listen", "cat"),
        ("bed", "Go to bed", ("leak", "feed", "listen"))],
    5: [("feed", "Feed Biscuit", None),
        ("to_store", "Drive to the gas station", None),
        ("buy", "Get a camera 3-pack by the register and pay", "to_store"),
        ("drive", "Drive back to the house", "buy"),
        ("mount", "Put the cameras up around the house", "drive"),
        ("watch", "Check the feed on your phone (TAB, then Q)", "mount"),
        ("bed", "Go to bed", ("watch", "feed"))],
    6: [("clip", "Watch last night's recording (phone, CAMERAS tab)", None),
        ("fixcam", "A camera was turned to face the wall. Turn it back", "clip"),
        ("sheriff", "Call the sheriff (house phone, hallway)", "clip"),
        ("diane", "Call Diane (house phone)", "sheriff"),
        ("answer", "The house phone is ringing", "ring"),
        ("deputy", "Let the deputy in (front door)", "answer"),
        ("wait", "Lock up and wait it out (guest room)", "deputy")],
    7: [("power", "The power is out. Find the fuse box in the basement", None),
        ("call", "Call 911 from the house phone (hallway)", "power"),
        ("escape", "Get your car keys and drive - hide until the police come - or lock him in", "power")],
}
FINALE = 7

# narration: things you think, shown as subtitles (no box, the game keeps running)
SAY = {
    "start1": ["Diane said the spare key would be under the gnome.",
               "Three nights, two hundred bucks. Water the plants, don't scare the cat, don't burn the place down."],
    "gnome": ["There it is."],
    "inside": ["Smells like old wood and lemon cleaner.", "It's really dark. Where are the light switches..."],
    "dark": ["I should turn on a light."],
    "note_read": ["Okay. Plants, trash, then sleep."],
    "plants": ["There. Nobody's dying on my watch."],
    "trash": ["Done."],
    "attic_light": ["...", "Was that light on before? That's the attic window.",
                    "Diane's note said it's all just old junk up there."],
    "attic_light_off": ["It's off now. Probably on a timer or something."],
    "storage": ["It's stuck. Diane said this one sticks."],
    "bed1": ["Long drive. Bed."],
    "start2": ["...", "I slept the whole afternoon away. Diane's going to think I'm a slob."],
    "home2": ["Back. Groceries in the fridge, dinner, some TV, early night."],
    "list": ["Milk, bread, eggs, coffee, batteries. The gas station will have all of it."],
    "list_first": ["Diane texted me something. I should check my phone."],
    "drive_store": ["Back to the gas station. Right at the road, then straight on."],
    "at_store": ["Tessa again, behind the counter. Let's be quick."],
    "shop_done": ["That's everything on the list. Pay and get back before it's properly dark."],
    "not_paid": ["I haven't paid yet."],
    "pro_start": ["Last gas station before the woods.",
                  "Diane said after this it's twenty minutes of trees, and then their place."],
    "pro_fuel": ["Three nights house-sitting for the Hallorans. Friends of Mom's, from church.",
                 "Two hundred bucks to water some plants and sleep in a big quiet house.",
                 "After the semester I've had, quiet sounds perfect.",
                 "And rent's due on the first."],
    "pro_full": ["Full. Now pay before they think I'm driving off."],
    "pro_fuel_first": ["The tank's nearly empty. Fill up first."],
    "pro_pay_first": ["I should pay first."],
    "pro_coffee": ["Gas station coffee. Tastes like a burnt penny. Perfect."],
    "clerk1": ["TESSA: Pump two? That's forty-one twenty.",
               "TESSA: Where you headed this late?",
               "YOU: The Halloran place. I'm house-sitting for the weekend.",
               "TESSA: Out on the forest road? Huh. Nice folks. Long way from anybody out there.",
               "TESSA: There's a guy walks in off that road some nights. No car. Never says a word.",
               "TESSA: Buys canned stuff, pays in quarters. Then walks back into the trees.",
               "TESSA: Probably nothing. Lock your doors, kid."],
    "clerk1_coffee": ["TESSA: And the coffee. Forty-two seventy, then."],
    # LAST ROUND, the arcade cabinet by the window
    "arcade_no_coin": ["TESSA: Machine takes tokens, not quarters. I think there's one by the register.",
                       "TESSA: Somebody's always leaving one."],
    "arcade_first": ["TESSA: First one's on the house. That thing's older than I am."],
    "arcade_token": ["An arcade token. LAST ROUND, it says on one side."],
    "arcade_coffee": ["TESSA: Level ten? Okay, sharpshooter. The coffee's on me."],
    "arcade_record": ["TESSA: Did you just beat the high score? Huh. Nobody's touched that in years.",
                      "TESSA: I'll put your score up on the wall."],
    "arcade_token_won": ["The machine clunks out a free token."],
    "clerk2": ["TESSA: Back again. They got you doing the shopping, huh?",
               "TESSA: Hey... that guy I told you about. He was in this morning.",
               "TESSA: Asked me if the Hallorans were away this weekend.",
               "YOU: ...What did you tell him?",
               "TESSA: Nothing. I didn't tell him nothing. Just... lock up tonight, okay?"],
    "groceries": ["Wait. There was half a casserole in here yesterday.",
                  "It's gone. Did I eat that? I didn't eat that."],
    "dinner_wait": ["Come on..."],
    "dinner_hot": ["Done. I'll eat in the dining room, like a grown-up."],
    "ate": ["Microwave meat loaf at somebody else's table.", "It's so quiet I can hear myself chew."],
    "steps_above": ["...", "That sounded like a footstep. Upstairs.", "Old houses settle. That's all it is."],
    "mail": ["Bills, a catalogue... a letter for the Hallorans. It's open already."],
    "figure": ["Someone's out there.", "Behind that tree."],
    "figure_gone": ["...it's gone.", "Was that a person? Out here? We're miles from anyone."],
    "tv": ["Let's see what's on. That couch looks comfortable."],
    "tv_off": ["Huh. The signal's gone."],
    "lock": ["Locked. Both of them."],
    "bed2": ["I'm locking the bedroom door too. Just because."],
    "bed_made": ["...", "The bed's made. Tight corners, pillow fluffed.",
                 "I didn't make the bed this morning. I never make the bed."],
    "start3": ["...", "Something woke me up.", "The power's out. And I can hear... nothing. Nothing at all."],
    "keys_gone": ["My keys were on the dresser. They're gone."],
    "storage_open": ["The storage room is open.", "It was stuck. It was stuck shut."],
    "breaker": ["There. Power's back."],
    "attic": ["Someone lives here.", "Someone has been living up here."],
    "photos": ["That's me.", "That's me asleep. That's last night."],
    "keys_found": ["My keys. He took my keys."],
    "he_wakes": ["He's here. He's right here. RUN."],
    "hide_tip": ["Hide. Wardrobe, under a bed. Hold your breath when he's close."],
    "police_close": ["Sirens. They're almost here. Stay quiet. Stay quiet."],
    "car": ["Go, go, go..."],
    "drive1": ["No GPS out here. Diane said theirs is the only driveway on the left.",
               "Gravel, a mailbox, a gnome. Past the houses, then nothing but trees."],
    "drive1_close": ["That has to be it."],
    "drive2": ["The bags are sliding around on the back seat.",
               "Their driveway's on the left. Easy to miss in the dark."],
    "car_start": ["Come on. Come on, start!"],
    "car_go": ["Go, go, go!"],
    "woods_edge": ["I can't see anything out here.", "If I keep going I'm going to get lost..."],
    "woods_far": ["Which way was the house?"],
    "no_keys": ["The car's locked. My keys - where are my keys?"],
}

# phone messages: (from, text)
TEXTS = {
    "diane_hi": ("Diane", "Hi!! Thank u so much for doing this. Key is under the gnome. Note in the kitchen. "
                          "Help yourself to anything in the fridge x"),
    "mom": ("Mom", "Did you get there ok? Text me when you're in."),
    "diane_list": ("Diane", "Hiii could u grab a few things for the house? Milk, bread, eggs, coffee + AA batteries "
                            "for Mark's camera. The gas station on the main road has it all. We'll pay u back!! x"),
    "diane_mail": ("Diane", "Oh and could u check the mailbox by the road for me? Waiting on a letter!! "
                            "Just leave it on the counter x"),
    "diane_thx": ("Diane", "Ur a lifesaver!! Keep the change lol"),
    "diane_nope": ("Diane", "Nope that's it! Oh and the casserole in the fridge is for u, eat it!"),
    "diane_2": ("Diane", "random q - did you go in the storage room? Mark's camera app pinged motion upstairs "
                         "at 2am last night lol. prob a raccoon"),
    "mark_cam": ("Diane", "Mark says the hallway camera died around midnight?? "
                          "Can u check its plugged in? No rush x"),
    "n7_diane": ("Diane's phone", "why is the power back on. go back to bed. its not morning yet x"),
    "unknown": ("Unknown", "you left the light on in the kitchen"),
    "unknown_dark": ("Unknown", "it's cold out tonight. you should go back inside"),
    "police": ("911", "Units are on the way, about four minutes. Stay on the phone. Hide if you can."),
    # answers to your replies
    "diane_ok": ("Diane", "Yay!! The house creaks a LOT, don't let it scare u haha. Night!"),
    "diane_wifi": ("Diane", "Password is on the fridge. Signal is awful out there tho, sorry!"),
    "diane_switch": ("Diane", "Next to the doors mostly! Old house. Mark keeps saying he'll fix it"),
    "mom_ok": ("Mom", "Good. Lock the doors. Love you."),
    "mom_huff": ("Mom", "Don't 'yes mom' me. Call me tomorrow."),
    "diane_stuck": ("Diane", "Ok weird. Mark says the camera's cheap anyway. Night!"),
    "diane_racc": ("Diane", "lol it's the woods, they get in the attic sometimes. Just keep that door shut"),
    "mark_sure": ("Diane", "Thx!! Its on the shelf in the upstairs hall, pointed at the storage door"),
    "mark_where": ("Diane", "Upstairs hall, pointed at the storage door. It was there Friday!"),
    "unknown_who": ("Unknown", "you know me. we met. you waved."),
    "unknown_mad": ("Unknown", "its not a joke. go to bed. i'll keep watch"),
    "unknown_police": ("Unknown", "they won't come out this far for a text"),
    "n7_know": ("Diane's phone", "shh. good guests stay in their rooms"),
}

# replies you can send: text id -> [(what you write, the answer it gets or None), ...]
REPLIES = {
    "diane_list": [("On it!", "diane_thx"), ("Sure. Anything else?", "diane_nope")],
    "diane_hi": [("Made it! Thanks Diane", "diane_ok"), ("Is there wifi?", "diane_wifi"),
                 ("Where are the light switches lol", "diane_switch")],
    "mom": [("I'm in. Love you", "mom_ok"), ("Yes mom. Go to sleep", "mom_huff")],
    "diane_2": [("The door's stuck, I didn't go in", "diane_stuck"), ("Raccoon?? UPSTAIRS??", "diane_racc")],
    "mark_cam": [("Sure, I'll check", "mark_sure"), ("I didn't see a camera?", "mark_where")],
    "unknown": [("Who is this?", "unknown_who"), ("Not funny. Who is this", "unknown_mad"),
                ("I'm calling the police", "unknown_police")],
    "unknown_dark": [("Who is this?", "unknown_who"), ("Not funny. Who is this", "unknown_mad"),
                     ("I'm calling the police", "unknown_police")],
    "n7_diane": [("I know it's you", "n7_know"), ("The real Diane called me", "n7_know")],
}

NOTES = {
    "note_diane": ("WELCOME!",
                   "Thank you SO much for this. We're back Monday night.\n\n"
                   "- Plants in the sunroom need water every day (the can is in there).\n"
                   "- Trash goes out to the bin by the road. Bears, so close the lid!\n"
                   "- Guest room is upstairs on the left. Fresh sheets.\n"
                   "- Biscuit (the cat) has food out. She hides from strangers.\n"
                   "- The storage room door sticks. Don't bother with it, it's just old junk.\n"
                   "- If the power goes, the fuse box is in the basement.\n\n"
                   "Make yourself at home! Love, Diane & Mark"),
    "note_bill": ("NORTHFIELD POWER & LIGHT",
                  "ACCOUNT: HALLORAN, D.\n\n"
                  "Your usage this period was 212% of the same period last year.\n\n"
                  "Unusual usage was recorded between 1:00 AM and 5:00 AM on most days.\n\n"
                  "If you did not expect this, please check for faulty appliances.\n\n"
                  "(Someone has written on it in pencil: 'heater upstairs?? we don't have one')"),
    "note_journal": ("NOTEBOOK",
                     "day 331. they went away. new one came. likes the guest room. "
                     "sleeps on the left side.\n\n"
                     "day 332. ate the casserole. it was good. the new one didn't notice. "
                     "watered the plants for them, they forgot one.\n\n"
                     "day 333. the new one saw me. in the trees. it's ok. "
                     "i don't think the new one will tell.\n\n"
                     "this is my house too."),
    "note_photos": ("PHOTOGRAPHS",
                    "Dozens of instant photos, pinned and taped everywhere.\n\n"
                    "The Hallorans at dinner, taken from the top of the stairs.\n"
                    "Diane asleep.\n"
                    "Mark in the shower, through the gap in the door.\n\n"
                    "The newest ones are of you. Getting out of your car. Reading Diane's note.\n"
                    "Asleep in the guest room. Last night."),
}

ENDINGS = {
    "drive": ("YOU GOT OUT",
              ["I drove until the sun came up, and then I kept driving.",
               "Police searched the house that morning. In the attic they found a sleeping bag, "
               "three hundred photographs and a key to the storage room.",
               "They believe he had been living there for almost eleven months.",
               "He was never found.",
               "The Hallorans sold the house that spring. I don't house-sit anymore."]),
    "police": ("THEY CAME",
               ["The police found me in the wardrobe, still holding my breath.",
                "They found him in the attic, sitting on his sleeping bag. He didn't fight.",
                "He told them it was his house too.",
                "He had been living there for almost eleven months.",
                "The Hallorans sold the house that spring. I don't house-sit anymore."]),
    "woods": ("THE WOODS",
              ["I ran. No light, no road, just trees.",
               "I heard him behind me for a long time. Then I didn't hear anything.",
               "A hunter found me two days later, eleven miles north, with no shoes.",
               "My car was still in the Hallorans' driveway. Someone had cleaned it.",
               "Nobody believed me about the attic until they looked."]),
}
CAUGHT = ("HE FOUND YOU", "Nobody heard a thing.")

# =====================================================================================================
# NIGHTS 3-7 (the seven-night version). Everything below adds to the tables above.
# =====================================================================================================
SAY.update({
    # night 3 - the neighbors
    "start3": ["Monday. Diane says they're back Friday now. Four more nights.",
               "Biscuit's been yelling at me since I woke up."],
    "feed": ["There you go, Biscuit. Dinner is served."],
    "feed_cat_late": ["She's not even hungry. Her bowl was already licked clean."],
    "dish_take": ["The Pruitts. Across the road, the white house with the porch light."],
    "shed_bang": ["That's the shed door. It's going to bang like that all night.",
                  "Diane said there's a toolbox in the garage. I could fix it."],
    "shed_fixed": ["Two screws and a new latch. Fixed. I'm basically a handyman now."],
    "shed_need": ["I need tools. Diane said there's a toolbox in the garage."],
    "back_from_pruitts": ["She's never heard of me. Diane never mentioned a sitter."],
    "bed3": ["Bed. Don't think about it."],
    # night 4 - the storm
    "start4": ["Tuesday. Listen to that wind.", "The radio said the storm hits around nine. I should close the shutters."],
    "shutter": ["One shutter closed."],
    "shutters_done": ["That's all three. Now the house sounds like the inside of a drum."],
    "leak": ["Drip. Drip. Drip. Great, the roof's leaking upstairs."],
    "bucket": ["There. Plink... plink... plink."],
    "cook_start": ["Can of soup, a pot, the stove. Gourmet."],
    "cook_stir": ["Stir it before it burns..."],
    "cook_done": ["Soup's ready. Smells okay, actually. I'll eat it in the dining room."],
    "ate_soup": ["Okay. That helped."],
    "power_cut": ["...", "And there goes the power. Of course it does."],
    "fuse_need": ["The fuse is blown. There should be a spare in the utility room."],
    "fuse_fixed": ["Lights. Thank God."],
    "cat_gone": ["Biscuit? Biscuit, where'd you go?", "Probably hiding from the thunder."],
    "cat_found": ["There you are. Under the bed. It's okay, it's just thunder."],
    "steps_thunder": ["...", "Those weren't the thunder. Those were steps. Above me."],
    "listen_hint": ["The storage room. If I put my ear to the door... hold V..."],
    "listen_storm": ["...", "Something shifted in there. Something heavy.", "Or the house. The house in the storm. That's all."],
    "footprints": ["Wet footprints. From the back door... to the stairs.", "Mine? I haven't been outside."],
    "bed4": ["I'm not sleeping. I'm just going to lie here with my eyes open."],
    # night 5 - the cameras
    "start5": ["Wednesday. I'm done guessing.",
               "The gas station had cheap cameras by the register. If someone's in this house, I'll see him."],
    "buy_pack": ["Three cameras. Plug in, connect to the phone, done. Hopefully."],
    "clerk5": ["TESSA: Cameras, huh? You're the second person this week.",
               "TESSA: The quarters guy bought the other two packs last week.",
               "TESSA: Paid in quarters. Took him ten minutes to count it out.",
               "YOU: ...He bought cameras.",
               "TESSA: Hey. You okay out there?"],
    "mount_one": ["One camera up."],
    "mount_done": ["That's all three. Now let's see what they see."],
    "watch_done": ["Grainy, but it works. If anything moves tonight, I'll have it."],
    "bed5": ["Cameras on. Phone charging. Door locked. Sleep."],
    # night 6 - the calls
    "start6": ["The camera app pinged at three twelve this morning. Motion.", "I haven't had the guts to watch it yet."],
    "clip_seen": ["That's not me. That's a man.", "He walked right past my door."],
    "cam_turned": ["That camera's facing the wall. I didn't do that."],
    "cam_fixed": ["Back where it was. He knows about them. He knows."],
    "sheriff_done": ["They'll 'have somebody swing by'. Great."],
    "diane_fast": ["She answered in two seconds. She said she was boarding a flight."],
    "ring": ["The house phone. Who calls a house phone?"],
    "twist_after": ["...", "Then who has been texting me?", "Who left the note? Who asked me to come here?"],
    "deputy_knock": ["That has to be the deputy. Thank God."],
    "not_diane": ["That's not Diane. Diane lost that phone two weeks ago.", "It was him. All week, every text. It was him."],
    "deputy_gone": ["He's gone. He's just... gone."],
    "lights_out_pruitt": ["The Pruitts' lights just went out. All of them."],
    "tree_down": ["A tree came down across the road. The road west is blocked."],
    "wait6": ["Lock the door. Wait for morning. Just wait for morning."],
    # night 7 additions
    "start7": ["...", "Something woke me up.", "The power's out. And I can hear... nothing. Nothing at all."],
    "padlock_take": ["A padlock. Heavy. If he's up there... I could lock him in."],
    "padlock_no": ["Not while he's out here. He has to be up there. In the storage room or the attic."],
    "confront_lock": ["Click."],
    "boards_seen": ["This end wall is newer than the rest. Boards nailed over boards."],
    "wall_heard": ["...", "There's a space behind these boards. I can hear the air moving in it."],
    "boards_pull": ["The guest book. Mrs. Pruitt's story. The room behind the wall.", "Pull."],
    "crawl": ["A little room.", "Someone lived in here. A long time ago... and not so long ago."],
    "cat_follows": ["Biscuit, stay with me. Stay close."],
    "cat_stares": ["She's staring at the ceiling. At the attic."],
    "noise_heard": ["...he heard that."],
})

TEXTS.update({
    # the twist is planted along the way: things Diane could not know, a misspelled name, replies too fast
    "n3_diane": ("Diane", "Hiii! Mrs Pruitt across the road lent us her casserole dish, could u take it back? "
                          "Its on the kitchen table. Oh and Biscuit eats at 7!! x"),
    "n3_diane2": ("Diane", "did u like the casserole?? I know mac and cheese is ur favourite x"),
    "n3_huh": ("Diane", "ur mom told me silly. anyway the shed door is driving me crazy from here lol, "
                        "can u fix it? toolbox in the garage"),
    "n3_fine": ("Diane", "good!! knew u would x"),
    "n4_diane": ("Diane", "Storm coming tonight!! Close the shutters downstairs please, the hooks are inside. "
                          "Bucket for the leak is in the laundry room. Love u for this - Dianne"),
    "n4_late": ("Diane", "dont go in the storage room in the dark ok. the floor is bad in there"),
    "n5_diane": ("Diane", "cameras?? that seems like a lot lol. but ok if it helps u sleep x"),
    "n5_how": ("Diane", "ur mom said u sounded scared on the phone. dont be scared. the house is safe x"),
    "n6_diane": ("Diane", "Cant talk!! Boarding a flight lol. Everything ok? x"),
    "n6_fast": ("Diane", "Its a big old house it makes noises!! U should go to bed early x"),
    "n6_pruitt_help": ("Mrs. Pruitt", "Saw the deputy leave in a hurry. Our power just went too. "
                                      "Frank's calling the sheriff again for you. Keep your door locked, honey."),
    "n6_unknown": ("Unknown", "no more phone calls. go to bed. we have one more night"),
    "n7_pruitt": ("Mrs. Pruitt", "Frank saw a light in your attic. Sheriff is on the way. Stay hidden."),
    "camera_motion": ("Cameras", "Motion detected"),
    "camera_offline": ("Cameras", "All cameras offline (no power)"),
})

REPLIES.update({
    "n3_diane2": [("How do you know that?", "n3_huh"), ("Loved it, thanks!", "n3_fine")],
    "n5_diane": [("Something's in the house", "n5_how"), ("Just being careful", None)],
    "n6_diane": [("Someone is in the house", "n6_fast"), ("Call me when you land", "n6_fast")],
})

# talks: [(who, line) or ("choice", [(text, value), ...])]
TALKS = {
    "pruitt": [
        ("Mrs. Pruitt", "Oh! Hello, honey. Can I help you?"),
        ("You", "Hi - I'm house-sitting for the Hallorans. Diane asked me to bring your dish back."),
        ("Mrs. Pruitt", "Diane did? Huh. She never said a word about a sitter."),
        ("Mrs. Pruitt", "Last one they had left in the middle of the night. Left his car and everything."),
        ("Mrs. Pruitt", "Eli, his name was. Nice boy. Waved every morning."),
        ("Mrs. Pruitt", "Is everything... all right over there?"),
        ("choice", [("Tell her everything", "tell"), ("Say nothing", "quiet")]),
    ],
    "pruitt_tell": [
        ("You", "Honestly? Things keep moving. Food goes missing. I think someone's getting in."),
        ("Mrs. Pruitt", "Lord. You call us if anything happens. Day or night. I'll give you our number."),
        ("Mrs. Pruitt", "And honey - when the Vances had that house, the boy had a little room at the back of the attic."),
        ("Mrs. Pruitt", "They boarded it up when the bank took the place. I always thought that was strange."),
    ],
    "pruitt_quiet": [
        ("You", "Everything's fine. It's an old house."),
        ("Mrs. Pruitt", "Mm. That it is. The Vances lived there before. The boy had a room behind the attic wall."),
        ("Mrs. Pruitt", "They boarded it up when the bank took the place. Well. Lock up, honey."),
    ],
    "sheriff": [
        ("Dispatch", "Sheriff's office, non-emergency. What's the address?"),
        ("You", "The Halloran house, out on the forest road. I think someone's living in the house."),
        ("Dispatch", "Living in the house. Are they there right now? Do you see anyone?"),
        ("You", "No. But I have a video of him. Walking through the hallway at three in the morning."),
        ("Dispatch", "Okay. Okay. We're pretty stretched with the storm damage tonight."),
        ("Dispatch", "I'll have a deputy swing by when he can. Could be a while. Lock your doors."),
    ],
    "diane_call": [
        ("You", "(It rings and rings. Voicemail.)"),
        ("Diane", "Hi, you've reached Diane! Leave a message!"),
        ("You", "Diane, it's me. Please call me back. Please. It's about the house."),
    ],
    "twist": [
        ("Woman", "Hello? Who is this? The alarm company called me. They said there are lights on in our house."),
        ("You", "I'm... the house-sitter. Who is THIS?"),
        ("Woman", "This is Diane Halloran. That is my house. I don't have a house-sitter."),
        ("You", "Diane? You hired me. You've been texting me all week."),
        ("Diane", "...Texting you? Honey, I lost my phone two weeks ago. At the gas station on Route 9."),
        ("Diane", "Mark had a heart attack that night. We've been at Northfield General ever since."),
        ("Diane", "We never asked anybody to house-sit. Not after the Marsh boy. Who told you to come here?"),
        ("choice", [("\"You did. Your texts. Your note.\"", "a"), ("\"My mom - your friend from church -\"", "b")]),
        ("Diane", "That wasn't me. I haven't had that phone in two weeks. Whoever took it has been writing to you."),
        ("Diane", "And he knows where you are, because he's the one who sent you there. Please, just leave."),
        ("You", "(The line clicks. Dead.)"),
    ],
    "deputy": [
        ("Deputy", "Evening. Deputy Ruiz. Got a call about a prowler?"),
        ("You", "He's in the house. I have it on camera. The storage room - the attic -"),
        ("Deputy", "Okay. Okay, slow down. Let me take a look at that video -"),
        ("Deputy", "(His radio crackles. A crash on the highway. Two cars. Somebody trapped.)"),
        ("Deputy", "I'm sorry. I have to take this. I'll be back in an hour, tops. Lock this door behind me."),
    ],
}

NOTES.update({
    "note_guestbook": ("GUEST BOOK",
                       "A leather guest book. Most pages are old: dinners, birthdays, a christening.\n\n"
                       "The newer entries are all the same handwriting:\n"
                       "'Thank you for having us. The house is so peaceful.'\n\n"
                       "The last real entry, in a different hand:\n"
                       "'House-sitting Sept 3-10. Thanks for the cocoa! - Eli Marsh'\n\n"
                       "The next page has been torn out. Pressed into the page under it, you can read:\n"
                       "'...behind the attic wall...'"),
    "c_photo": ("OLD PHOTO",
                "A faded photo of a family on this porch: a man, a woman, a thin boy of about ten.\n"
                "On the back: 'The Vances. Our first summer. 1994.'"),
    "c_foreclosure": ("LETTER", "FIRST NORTHERN BANK\n\nRE: 14 FOREST ROAD - NOTICE OF FORECLOSURE\n\n"
                                "Dear Mr. and Mrs. Vance,\nAs no payment has been received... the property "
                                "will be offered at public auction...\n\n(Someone has drawn over the bank's "
                                "logo again and again until the pen went through the paper.)"),
    "c_clipping": ("NEWSPAPER CLIPPING", "MISSING: ELI MARSH, 21\n\n"
                                         "Marsh was last seen at a house-sitting job on Forest Road. His car "
                                         "was found in the driveway with the keys in it. Police say there are "
                                         "no signs of a struggle and believe he left 'of his own accord'."),
    "c_list": ("LIST OF NAMES", "A list in neat pencil, the kind a child makes:\n\n"
                                "GUESTS\n  the Hallorans (they think it is theirs)\n  the girl in May (left)\n"
                                "  ELI (stayed)\n  the new one\n\n'Guests keep the house warm.'"),
    "c_drawing": ("CHILD'S DRAWING", "A crayon drawing of this house. Three people in front of it, holding hands.\n"
                                     "A fourth, small, is drawn in the attic window.\nIt says: 'MY ROOM' with an arrow."),
    "c_mother": ("LETTER", "Tommy,\n\nWe can't stay. The bank has the house now and Daddy has found work in "
                           "the city. I know you love it here. I know. But a house is just a house.\n\n"
                           "Please come down from the attic, sweetheart. The car is packed.\n\nMom"),
    "c_polaroid": ("POLAROID", "A young man asleep in the guest bed. The date in marker: SEPT 9.\n"
                               "On the back: 'He liked it here. I asked him to stay.'"),
    "c_receipt": ("RECEIPT", "GAS-N-GO, ROUTE 9.\n6x canned stew, 2x cheap cameras (2-pack), batteries.\n"
                             "PAID: $34.75 - CASH (QUARTERS).\nOn the back, in pencil: 'for the hall.'"),
    "c_phone": ("A DEAD PHONE", "A cracked phone in the leaves by the fire pit. It won't turn on.\n"
                                "The case has a sticker on it: a university crest and the name ELI."),
    "c_deed": ("OLD DEED", "A property deed, 1994: 14 Forest Road, to Robert and Ellen Vance.\n"
                           "Someone has written underneath, carefully: 'and Thomas'."),
    "c_eli": ("NOTE", "Torn from a notebook, pushed behind the radiator:\n\n"
                      "'if anyone finds this - there's someone in the walls. not a ghost. a man. he's been "
                      "taking pictures of me. I'm going to look in the attic tonight. - E.M.'"),
    "c_signed": ("PAGE", "A page from the guest book, the one that was torn out.\n\n"
                         "'Eli stayed. Eli is a good guest. He doesn't talk much anymore.\n"
                         "I will take care of the house for him. I take care of all of them.\n\n- T.'"),
})
COLLECTIBLES = ["c_photo", "c_foreclosure", "c_clipping", "c_list", "c_drawing", "c_mother", "c_polaroid",
                "c_receipt", "c_phone", "c_deed", "c_eli", "c_signed"]

ENDINGS.update({
    "police_evidence": ("THEY CAME",
                        ["The police found me in the wardrobe, still holding my breath.",
                         "They found him in the attic, sitting on his sleeping bag. He didn't fight.",
                         "My camera footage was all over the news that week: a man walking through a family's "
                         "house at three in the morning, as if he lived there.",
                         "His name was Thomas Vance. He had grown up in that house.",
                         "He had never really left."]),
    "confront": ("LOCKED IN",
                 ["I snapped the padlock shut and sat on the hallway floor with my back against the door.",
                  "He didn't bang on it. He didn't shout. Once, around five, I heard him humming.",
                  "The sheriff came at dawn. They took him out in handcuffs, blinking at the light.",
                  "He looked at me on the way past. He said: 'You were a good guest.'",
                  "I still can't sleep with a door unlocked."]),
    "secret": ("THE ROOM BEHIND THE WALL",
               ["Behind the boards there was a boy's room, kept exactly as it was the day the Vances left.",
                "And there were Eli's things. His glasses. His watch. His boots.",
                "They searched the house for three days after I called them. They found Eli in the spring, "
                "under the floor of the shed.",
                "Thomas Vance was arrested at the gas station on Route 9, paying in quarters.",
                "He asked the officers who would take care of the house now."]),
})
EPILOGUE_PET = {"with you": "Biscuit rode out with me, under my coat. She lives with me now.",
                "safe": "Biscuit was found under the guest bed, furious and fine. The Hallorans came back for her.",
                "left behind": "Biscuit was found the next day, hiding under the guest bed. She's fine.",
                "lost": "Biscuit turned up on the Pruitts' porch two days later. They kept her."}
STATS = {"nights": "NIGHTS SURVIVED", "details": "WRONG DETAILS NOTICED", "sightings": "TIMES YOU SAW HIM",
         "pet": "BISCUIT", "hide": "TIME SPENT HIDING", "warnings": "TIMES HE HEARD YOU",
         "collect": "THINGS YOU FOUND"}
SIGHTINGS_LINE = "You saw him {n} times. There were 12."
SIGHTINGS_ALL = "You saw him every time. He saw you every time, too."
CAUGHT_RETRY = "R  TRY THE LAST NIGHT AGAIN      ESC  MENU"
CAPTIONS = {"far_steps": "[footsteps above]", "thump": "[a thump]", "door_slam": "[a door slams]",
            "thunder": "[thunder]", "meow": "[the cat meows]", "hiss": "[the cat hisses]",
            "creak": "[a floorboard creaks]", "drip": "[dripping]", "phone_buzz": "[phone buzzes]",
            "siren": "[sirens]", "dog_bark": "[a dog barks, far away]", "breath": "[breathing]",
            "scratch": "[scratching inside the wall]", "ring": "[the house phone rings]",
            "killer_step": "[heavy footsteps]"}
