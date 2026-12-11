"""THE LAST CAMPFIRE - every line of Episode 3 (EPISODE3_STORY_BIBLE.md), keyed by segment and beat.

`SCENES[id]` = [(speaker, sentence), ...]. "1.greet" = segment 1, the greeting. Write lines as
`NAME: text`; a line starting with ">" is narration. Long speeches are cut at sentence ends so each
piece fits the dialogue box (about 95 letters). The game's font only has plain ASCII.
`BARKS[id]` = the same, but spoken while you keep walking (subtitles, never blocking).
`PAGES[id]` = pictures of paper: register pages and notes (drawn by campfire/kitparts.py).
"""
import re

TITLE = "THE LAST CAMPFIRE"
WARNING = ["This episode contains dread, drowning, grief, and the threat of violence.",
           "Seven jump scares. SETTINGS can soften them or turn them off.",
           "All people and places are invented."]
CARD = ["Lake Wren Campground. The last weekend of September.",
        "Three friends, two tents, one lake.",
        "The lake keeps a guest."]
BOX = 96                    # letters that fit the dialogue box

_TEXT = r"""
# 1.greet
PRYCE: You're the Moss party.
LEAH: That's us. Hi, Mr. Pryce. We spoke on the phone.
PRYCE: Three of you.
LEAH: Three.
> He counts you with his finger, slowly.
PRYCE: Three. Good. Register's inside. Every night before ten, you sign it. Name, site, how many in your party.
OMAR: Every night? Like homework?
PRYCE: Like homework.
TESSA: What happens if we forget?
PRYCE: Then I walk down to your site and count you myself. And I don't like walking.
# 1.signed
> He reads your signature.
PRYCE: Moss. ...You been here before?
LEAH: When I was a kid. With my dad.
> He looks at you a long time.
PRYCE: ...Lot of families come through. Rules.
PRYCE: Site 9, by the water. Keep your fire lit at night, I mean lit, not glowing. And nobody goes in the lake after the sun's down.
TESSA: Leeches?
PRYCE: Cold. Deep. Dark. Pick whichever one scares you.
OMAR: All three, honestly.
PRYCE: Good. Stay scared.
# 1.photo_corner
> Half behind the calendar: the corner of an old photo. A car. Ohio plates.
> He's watching you. Not now.
# 1.site
TESSA: Oh. Okay. You were right about the lake.
LEAH: Told you it goes pink.
OMAR: Five times, now.
# 1.tent_broken
OMAR: I want it on record that this tent is broken.
TESSA: You put the poles in upside down.
OMAR: Tents don't have an upside.
LEAH: That one does. It has a sticker that says "THIS SIDE UP".
OMAR: ...I want that sticker on record too.
# 1.dinner
> Omar cooks sausages. Omar burns sausages. The stars come out.
OMAR: These are not burnt. They're "campfire style."
TESSA: It's charcoal with a sausage inside.
OMAR: That's what campfire style means.
TESSA: Smile, chef.
# 1.dinner2
TESSA: Ugh, it'll take a minute to show.
> You look at the lake.
LEAH: My dad used to sit right there. On that rock.
LEAH: He'd whistle across the water, two notes, and if you whistled back from the other side of the camp, it meant "I'm okay".
TESSA: That's so cute. What else? Give me embarrassing dad stuff.
LEAH: He had a nickname for me.
OMAR: Oh no. Tell us.
LEAH: Absolutely not. I'm taking that one to the grave.
TESSA: We'll get it out of you.
LEAH: Never.
> You hold the brass whistle.
LEAH: This was his.
> Leah keeps the nickname to herself.
# 1.swim
> Later. Tessa stands and pulls off her hoodie.
TESSA: Okay. Night swim.
LEAH: Tess. The guy literally said no.
TESSA: The guy also counts people with his finger. Come on, it's our last weekend before real life.
OMAR: I'm in. If I die, tell my mother I was brave.
LEAH: I'll tell her you were stupid.
OMAR: Same thing in our family.
TESSA: Leah?
LEAH: I'll hold the flashlight. I'm not going in.
TESSA: Why?
LEAH: ...I fell in here once. When I was little. At night.
TESSA: Okay. Flashlight girl. You're important too.
# 1.surface
TESSA: Boo.
OMAR: Told you.
LEAH: That's not funny. You were down there forever.
TESSA: Was I? It's so peaceful down there.
OMAR: Peaceful? I can't feel my legs!
TESSA: I'm not cold at all.
# 1.register
> You write: Moss. Site 9. Party of 3.
> The page before yours is full of other families. One line, near the spine, in faded ink:
> "Aug 2012. Moss. Site 9. 3."
# 1.bed
> In the tent. Tessa's instant photo has developed on your sleeping bag. Omar, mid-bite. Perfect.
> Outside, the lake laps at the stones. You sleep.
# 2.morning
TESSA: Morning, Leah-bug.
LEAH: ...What did you call me?
TESSA: Leah-bug. That's your dad's nickname, right? You told us last night.
LEAH: I didn't.
TESSA: You did. By the fire.
> Omar crawls out of his tent.
OMAR: She didn't. She said she'd take it to the grave. I remember because it was dramatic.
> Tessa smiles, a little too long.
TESSA: Then I guessed. I'm a genius. Breakfast?
# 2.photo
TESSA: Your turn. Get one of me and Omar.
# 2.photo_look
> The picture comes up slowly. Omar is sharp. Tessa's face is smeared, like a wet thumb was dragged across it.
LEAH: Your face came out weird.
TESSA: Old film. Throw it out.
# 2.island
> Dozens of initials, all the way up the trunk. Low down: D.M. + L.M. 2012.
LEAH: He let me do the L myself. It's crooked.
TESSA: It's perfect.
> She isn't looking at the tree. She's looking at the water.
TESSA: He loved you a lot. I can tell.
LEAH: How can you tell?
TESSA: I just can.
# 2.sign
OMAR: "Fire tower, 2 km." Two kilometres! Uphill! On my breakfast of no fish!
LEAH: You can see the whole valley from the top.
OMAR: I can see the whole valley from down here. It's trees.
# 2.deer
LEAH: Deer. Two of them.
> Fresh tracks are sharp. Old ones are soft.
# 2.tower
OMAR: Okay. Fine. This is worth it.
> Tessa stands at the rail. She looks only at the lake.
TESSA: It looks so deep from here.
LEAH: Middle's like forty metres. Dad said there's a whole old forest down there. Trees that got flooded.
TESSA: Trees, and other things.
OMAR: Why would you say it like that?
TESSA: Ghost-story voice. Practising for tonight.
# 2.registers_locked
> Old trail registers, a hundred years of them. The shelf is padlocked.
# 2.radio_ok
> A ranger radio. It hums when you touch the dial. Somebody is talking about the weather, far away.
# 2.pryce
PRYCE: Good walk?
LEAH: Great. Thanks.
> He looks at each of you. He holds on Tessa.
PRYCE: You swam last night.
TESSA: No, sir.
PRYCE: Your hair was wet at eleven. I saw it from my porch.
OMAR: That was... a shower.
PRYCE: There's no showers at Site 9, son.
# 2.pryce_gone
OMAR: Okay, he's creepy. Officially. I'm saying it.
# 2.evening
> Evening. S'mores. Tessa sits outside the firelight, in the dark at the edge of the circle.
LEAH: Tess, come closer, you're freezing.
TESSA: I'm not cold.
OMAR: Marshmallow?
TESSA: Not hungry.
OMAR: You haven't eaten since yesterday.
TESSA: I had a big lunch.
LEAH: We didn't have lunch.
TESSA: ...Then I'm on a diet. Leave me alone, Mom.
# 2.register
> Moss. Site 9. Party of 3.
# 3.story
PRYCE: You're keeping it high. Good.
OMAR: Mr. Pryce! Join us. We have a burnt sausage with your name on it.
> He doesn't sit. He looks at the lake.
PRYCE: You want a story? You came to a campfire, you get a story.
LEAH: Sure.
PRYCE: Lumber camp, eighteen-ninety-something. Men here cut the whole valley. They'd swim at night to wash the sap off.
PRYCE: One spring, a man named Ellis went in. Came out fine. Next morning he's eating with his right hand. Ellis was left-handed his whole life.
PRYCE: His brother noticed. Nobody else did. Three nights later the brother's gone, and Ellis is sitting on the dock in the morning, wet to the waist, smiling.
> From the dark:
TESSA: What happened to Ellis?
PRYCE: They say he walked into the lake and the lake took him back. They say the lake keeps a guest. One at a time. It wears you like a coat.
OMAR: Okay. Cool. Love that. Never swimming again.
PRYCE: Come closer to the fire, miss.
TESSA: I'm fine here.
> A long silence.
PRYCE: Suit yourself.
PRYCE: You. Keep it burning. All night.
# 3.after
OMAR: Why was he looking at you like that, Tess?
TESSA: Because he's a lonely old man who tells ghost stories to college kids. Goodnight.
# 3.wake
> 02:13. Something is dripping. Footsteps on gravel. Slow.
# 3.prints
> Wet footprints. Bare feet. They come up out of the lake, circle both tents twice, stop at your tent flap...
> ...and go back to the water.
> Fresh. Barefoot. From the water.
# 3.prints_size
> You put your own foot beside one. Too small for Omar. Exactly Tessa's size.
# 3.cooler
> The cooler is open. The fish are gone. There's only water inside.
# 3.lake
LEAH: Tess! What are you doing?!
TESSA: Couldn't sleep. Water's nice.
LEAH: It's two in the morning. Pryce said-
TESSA: Pryce says a lot.
# 3.lake2
TESSA: Goodnight, Leah-bug.
> She goes into her tent. Omar's snoring stops for a second. Then it keeps going.
# 4.morning
LEAH: You okay?
OMAR: Didn't sleep. Had a dream about the swim.
LEAH: What about it?
> He looks at Tessa's tent.
OMAR: ...Nothing. Just a dream. Let's go to town and buy actual food. I'm done fishing.
# 4.car
> The engine clicks. And clicks.
OMAR: No. No, no, no. Come on, baby.
LEAH: Battery's dead?
> He opens the hood.
OMAR: Battery's not dead. The cable's gone. Like, gone. Someone took it.
> Tessa arrives, holding coffee she doesn't drink.
TESSA: Maybe it fell off on the road?
OMAR: Cables don't fall off, Tess.
TESSA: Then the creepy old man took it. He wants us to stay. He counts us, remember?
# 4.phone
> The landline is dead. Outside, the line hangs loose.
OMAR: Phone's dead. Cut. That's a clean cut, Leah. That's a knife.
LEAH: The fire tower has a radio. We saw it.
OMAR: Two kilometres. Uphill.
LEAH: Do you have a better idea?
OMAR: I have a worse idea. It's crying. I'll save it for later.
TESSA: I'll stay and watch the site. In case he comes back. Someone should keep the fire going.
LEAH: In the daytime?
TESSA: Pryce said all the time.
# 4.shed
> His shed. Locked with a chain.
# 4.weird
OMAR: Leah. Can I ask you something weird?
LEAH: Always.
OMAR: When Tess came up, the first night. In your light. Did she... look like Tess to you?
LEAH: What does that mean?
OMAR: I don't know what it means. Forget it. I'm tired.
# 4.radio
> The cabinet is smashed. The radio has been ripped out; wires hang from the hole.
> The padlock on the register shelf is broken too. The shelf is open.
# 4.trapdoor
PRYCE: Get away from those.
OMAR: Whoa, whoa! We didn't break it! It was like this!
> He looks at the smashed radio.
PRYCE: I know you didn't. Where's the girl?
LEAH: At camp. Keeping the fire.
PRYCE: In daylight. Course she is. Go home. Today. Walk out if you have to. Road's eleven kilometres.
LEAH: Our car was sabotaged. Your phone line's cut. Was that you?
PRYCE: If I wanted you stuck here, miss, you'd never have known it. Walk out. All of you, together. Before dark.
> He takes the registers and goes.
# 4.family
LEAH: That's us. That's my family.
OMAR: Why would he write about your family?
LEAH: I don't know.
# 4.lowfire
> Tessa sits with the fire almost out. The ashes are cold on the side she sits on.
LEAH: Tess, the fire's dying.
TESSA: Is it? I didn't notice.
OMAR: You were supposed to watch it.
TESSA: I was watching the lake.
# 4.road_yes
OMAR: Eleven kilometres. Fine. I've walked further for worse reasons.
# 4.road_no
OMAR: No. I'm not sleeping here again. We at least look at the road.
# 4.bridge
OMAR: That's a river. That used to be a road and now it's a river.
TESSA: We'll go tomorrow. Together. It's fine. We have each other.
# 4.register
> Someone has already written in tonight's line. A pencil "4". Then rubbed it out.
> Over it, you write: 3.
# 5.note
> 23:40. Omar's sleeping bag is empty. His shoes are gone. There's a note.
# 5.tell
TESSA: Then go get him. I'll keep the fire. Take the walkie.
# 5.lie
TESSA: ...Omar's not in his bag, is he.
> She sounds amused.
TESSA: Go get him. I'll keep the fire. Take the walkie.
# 5.cabin
> The door is open. Nobody home. The rifle rack is empty.
> Omar's phone is on the porch. The screen is cracked.
# 5.phone_prints
> Two sets of tracks, into the woods. Omar's trainers, running. Boots, following.
# 5.snare
OMAR: AAH! LEAH! It's me, it's me, get me down!
LEAH: Omar! What happened?!
OMAR: Pryce! Pryce happened! He jumped me at his cabin, he had a knife, he tried to cut my HAND, Leah!
OMAR: He said "let me see what you bleed"! I ran, and then, this!
# 5.free
LEAH: Can you walk?
OMAR: I can limp with style. Let's go. Don't go back by the lake path. I saw something there.
LEAH: What?
OMAR: Someone. Standing in the water. Up to the neck. Just... watching the camp.
LEAH: Pryce?
OMAR: Pryce doesn't have long hair.
# 5.back
> The fire is out. Cold ashes. Tessa sits next to it. Her hair is wet.
TESSA: You found him! Oh my god!
OMAR: Tess, you're soaking.
TESSA: I went to get water for the fire. In case it spread. I slipped.
LEAH: The fire's out.
TESSA: Then good thing I got the water.
LEAH: You said on the walkie you were by the fire.
TESSA: I was. Until I wasn't. Leah, what's wrong with you? We're all scared. Did that old man hurt you?
OMAR: He tried to cut me.
> Very quiet:
TESSA: He's going to hurt us. All of us. We should hurt him first.
# 5.relit
OMAR: It's going. It's going. Don't let it stop going.
# 5.register
> Tonight's line is already filled in. Pencil. Tessa's handwriting.
> "Moss. Site 9. 3." She was here tonight.
# 6.plan
OMAR: He's gone. Truck's not there. We go in, we find the battery cable, we find a phone, we find whatever he's hiding.
TESSA: I'll stay. Someone should watch the camp. If he comes back, I'll... I'll scream.
LEAH: You always stay.
> She holds your eyes.
TESSA: Somebody has to.
# 6.inside
> Neat. Old. Sad.
# 6.wedding
> A wedding photo. Young Walter. Ruth. The same dock.
# 6.wall
> Photos and register pages, pinned, joined with red string. In the middle: a family, a car, Ohio plates.
> The dad's hair is wet. The little girl holds a brass whistle.
LEAH: That's me.
OMAR: What?
LEAH: That's me. That's my dad. That's our car. 2012.
# 6.tape1
WALTER (tape): Testing. Ruthie, say something.
RUTH (tape): Something. Walt, why are you recording me?
WALTER (tape): Our anniversary. I want to remember your voice.
RUTH (tape): You'll hear it every day for fifty years.
WALTER (tape): Say "Happy anniversary, Walt." The way you said it last year.
RUTH (tape): Happy anniversary, Walt.
> Click.
# 6.tape2
WALTER (tape): Ruthie. Write your name for me. On this paper.
RUTH (tape): Why?
WALTER (tape): Humour me.
> A pen scratches. Then nothing, for a long time.
WALTER (tape): You wrote it with your left hand.
RUTH (tape): Did I? ...Walt, you're scaring me.
WALTER (tape): You're scaring me too.
> Click.
# 6.tape3
WALTER (tape): If anyone finds this. My wife went into Lake Wren on our anniversary. What came out was not my wife.
WALTER (tape): It walks like her. It knows our life. But it doesn't know the things she never told anyone, except the lake.
WALTER (tape): It doesn't get cold. It won't sit by the stove. It bleeds water.
WALTER (tape): I'm going to do what has to be done tonight. God forgive me.
WALTER (tape): Then I'm going to stay here. Every summer. Somebody has to count.
> Click.
# 6.confess
> Omar sits down hard.
OMAR: Leah. Leah, I have to tell you something.
LEAH: What?
OMAR: The first night. When your flashlight went off. I turned around. I saw Tess.
OMAR: She didn't dive. Something pulled her. Straight down, like a rope. And then she came up in your light, smiling.
OMAR: And I told myself she was joking. I've been telling myself that for three days.
LEAH: Why didn't you say anything?!
OMAR: Because it's crazy! Because she's my girlfriend!
OMAR: Because she kissed me goodnight last night and her mouth was cold, Leah. Cold like the lake.
# 6.pryce
PRYCE: That's my wife's voice you're playing.
OMAR: Don't shoot! Please! We know! We know about Ruth!
> He looks at you for a long time.
PRYCE: You're the girl. The whistle. I knew it at check-in.
LEAH: You knew my dad.
PRYCE: I never met your dad. I met what drove him home.
> He sits, slowly, the rifle across his knees.
PRYCE: I'm sorry, miss. Your father went into that water for you. He didn't come out.
PRYCE: The thing that took his place drove your family home to Ohio. I've had that picture on my wall fourteen years, wondering where it went.
LEAH: He changed. After that summer. He was never cold. He'd stand in the shower for hours. He stopped... looking at us.
LEAH: Then he left. Mom thought it was her fault. I thought it was mine.
PRYCE: It wasn't anybody's. He loved you enough to dive into the dark. That's the last thing your real father did.
> Nobody says anything.
OMAR: Mr. Pryce. The rope trap. The knife. Was that you?
PRYCE: The knife was to see what you bleed, son. I'm sorry I scared you. The trap was for something else.
PRYCE: ...Someone swam in your party. Which one?
> Omar looks at you. A long moment.
OMAR: ...Me.
LEAH: Omar-
> He whispers:
OMAR: If he thinks it's Tess, he'll kill her. What if I'm wrong? What if she's just... sick?
PRYCE: Then hold out your hand.
OMAR: No. No, no. Not until I'm sure.
# 6.ran
PRYCE: That boy has until dark to let me look at him. After dark, I won't ask.
LEAH: He's not- Mr. Pryce, he's not-
PRYCE: Then who is? ...Who's sitting at your fire right now, miss?
> You can't answer.
PRYCE: Take this. Real flame, not a battery. They don't like it. Keep it lit after dark.
# 6.hum
> Omar sits far from Tessa. Tessa braids her hair. She hums. Two notes.
LEAH: Where'd you learn that?
TESSA: Learn what?
LEAH: That tune.
TESSA: I don't know. It's just stuck in my head. Like I heard it a long time ago.
# 6.diary
> A diary page, in the drawer.
# 6.register
> Moss. Site 9. Party of 3.
# 7.hand
PRYCE: Son. Your hand.
OMAR: Leave us alone!
TESSA: He's crazy! Omar, run!
PRYCE: Miss, step into the light.
> She doesn't move.
TESSA: Omar, RUN!
# 7.split
TESSA: I'll go after Omar! Leah, stay with the fire!
> She goes into the dark. Toward the lake. Not toward the woods.
# 7.log
OMAR: Leah. I did it. I cut my own hand. Look.
> Red. It's red.
OMAR: I'm me. I'm me. So that means-
LEAH: Tess.
OMAR: Where is she?
LEAH: She went to the lake.
# 7.dock
PRYCE: Turn around, son. Slowly.
> The figure at the end of the dock doesn't move. It's wearing Omar's hoodie.
# 7.shout
LEAH: Mr. Pryce! It's not Omar! Omar's with me! He bled red!
PRYCE: Then-
# 7.alive
PRYCE: It used her voice. After forty years it still has her voice.
PRYCE: Thank you.
# 7.dead
PRYCE: The girl- it's the girl- keep the fire-
> His lantern rolls across the dock and stops at your feet.
> Beside it: his key ring.
# 7.vigil
> You run. You light the fire. You sit back to back until dawn.
OMAR: Was that her? Leah. Did you see her face?
LEAH: I saw it.
OMAR: Was it her?
LEAH: ...It was her face.
# 8.tessa
> Sunrise. Birds. It's beautiful. Tessa walks up out of the trees: dry, smiling, a bandage on her shoulder.
TESSA: Guys! Oh my god, you're okay. I was lost all night. Pryce SHOT at me. Look! He's insane, we need to go, now.
> Omar steps between you.
OMAR: Tess. Show me your hand.
TESSA: What?
OMAR: Show me your hand. Let me prick it. One drop.
TESSA: You think I'm- Omar. It's me. It's ME.
TESSA: Remember the night we met? You spilled coffee on my portfolio and cried more than I did.
OMAR: ...Yeah.
TESSA: Remember our song?
OMAR: Yeah.
TESSA: So who else would know that?
LEAH: The lake would.
> For a split second her face is cold. Then it's warm again.
TESSA: Leah-bug. Please.
# 8.bandage
> You look closely. A single drop runs out from under the bandage. It isn't blood. It's clear.
# 8.cable
> Under the dock, in the shallows: something black and coiled. The battery cable.
> You kneel and put your arm in. The water is warm. Why is the water warm?
# 8.cable2
> Got it.
# 8.installed
> The cable goes on. But it's a long way to the road, and it's getting late. Tonight we hold the fire. Tomorrow morning, we drive.
# 8.kerosene
> Kerosene. Enough for the lantern. Enough for tonight.
# 8.pryce
PRYCE: Fire, big. Bigger than you think you need. It'll come at you all night. When the sun's up it can't stay out of the water.
PRYCE: You'll have maybe ten minutes at dawn to drive. Don't stop for anything on the road. Not her. Not anyone.
LEAH: Will you come with us?
PRYCE: Forty years I've counted every party in and every party out. I'm not leaving till the last one's out. That's you.
PRYCE: Here. One flare. They'd see it from the ranger station, if you got high enough.
# 8.flare_dead
> His key fits the drawer. Inside: a flare gun. One shell.
# 8.omar
OMAR: I keep thinking, what if Pryce shot a real person last night and she's just... in shock?
LEAH: Omar.
OMAR: I know. I KNOW. I just need to see it. With my own eyes. Not a story, not a tape.
LEAH: Then we'll test her. Tonight. At the fire.
OMAR: And if she's real?
LEAH: Then I'll apologise for the rest of my life.
OMAR: And if she's not?
> You hold the whistle.
LEAH: Then she isn't. And Tess has been gone since the first night, and we never got to say goodbye.
# 8.call
LEAH: Tess. Come sit with us. By the fire.
TESSA: I'm fine here.
OMAR: Please, babe. Just come here. Just sit next to me. Please.
> A long pause. The sun touches the trees.
TESSA: ...Okay.
# 8.list
LEAH: You paddled with the wrong hand. You don't eat. You don't shiver. You're not in the photograph.
LEAH: You stood in the lake at two in the morning. You told me you were by the fire and your hair was wet.
LEAH: You called me something I never told you.
> Omar is looking at the ground.
OMAR: I saw all of it. I saw all of it and I said nothing.
# 8.warm
TESSA: I'm warm, Omar. See? I'm so warm.
OMAR: Stop. Stop. Tess. Stop.
# 8.truth
> She steps back into the dark. Her face snaps back.
TESSA: ...You were supposed to want me to stay.
LEAH: Where is she? Where's the real Tessa?
TESSA: She's with your father, Leah-bug. They're all together down there. It's quiet. Nobody leaves.
TESSA: I just want to see where the road goes. Your father's one did. Why can't I?
LEAH: Because you're not her.
TESSA: Then I'll wait. The fire always goes out.
# 8.skip
LEAH: ...Never mind. It's been a long day.
TESSA: It has. Goodnight, Leah-bug. We'll drive out together in the morning.
OMAR: Leah. You said we'd test her.
LEAH: I know what I said.
# 9.start
> Night. The last one.
OMAR: Ten logs. That's what we've got. That's the whole night, in a pile.
# 9.dad
DAD: Leah-bug?
OMAR: ...Who is that? Leah, who IS that?
DAD: Leah-bug, is that you? I can see your fire.
DAD: I'm sorry I left. I didn't leave. I've been right here.
DAD: The water's warm, sweetheart. It's not like you remember. Come swim. Like before.
> Two notes, whistled, from the water.
# 9.whistle
> You blow the whistle. The lake goes silent.
> Then, very far across, from the island: two notes. It sounds real. It sounds like him.
> Then nothing.
# 9.nowhistle
> You close your hand around the whistle until it hurts.
# 9.low
OMAR: That was the last one. Leah. That was the last log.
LEAH: There's wood at the boathouse. Against the wall.
OMAR: By the water.
LEAH: By the water.
# 9.under_warn
OMAR: LEAH! What are you doing? Get back here!
# 9.under_warn2
> The lantern flickers. The water is warm on your fingers.
# 9.out
> The fire goes out. There's a smell of wet stones. Somebody is standing next to you.
TESSA: There. That's better.
# A.start
OMAR: It started. It started!
# A.after
OMAR: ...Goodbye, Tess.
# A.lookout
> At the last lookout you stop the car. You get out. You blow two notes.
> From across the water, two notes come back.
LEAH: I'm okay, Dad.
LEAH: I'm okay.
# B.drive
TESSA: Thank you for taking me home, Leah-bug.
> In the mirror: Omar, in the back seat, very still. Omar's hair is wet.
OMAR: Can't wait to see Ohio.
# B.stop
> You brake. She gets in. She smells like the lake.
# C.flare
> Red light over the whole valley.
> Below you, for a moment: figures. Dozens of them. Standing in the shallows, all the way round the lake.
> All of them looking up at you.
# C.dawn
> Dawn. A truck horn on the road below.
RANGER: Hello? Anyone up there? We saw a flare!
# C.omar
OMAR: We're here. We're here.
# C.alone
> At camp they find cold ashes and two tents. "Party of 1."
# C.register
RANGER: Moss, Site 9... says three. Where's the third?
# D.start
> You set the lantern in the bow and push off.
# D.faces
> The water around you is full of faces, just below the surface, looking up. Peaceful. One is Tessa.
> One is a man with your eyes.
DAD: Go on, Leah-bug. Paddle.
# D.end
> The far shore. You look back. On the dock, in the moonlight: Tessa, and a man. Both of them wave.
# E.under
DAD: That's my girl.
# E.dawn
> Dawn. You walk up out of the lake. You aren't cold.
OMAR: Leah? Where were you?
LEAH: Swimming.
OMAR: You... you hate swimming.
LEAH: Not anymore.
# E.register
> You sign the register. Moss. Site 9. 3.
> The pen is in your left hand.
> Through the window: Pryce, on his porch, the rifle in his hand. Watching you.
# E.register_dead
> You sign the register. Moss. Site 9. 3.
> The pen is in your left hand.
"""

_BARKS = r"""
# 1.arrive
TESSA: Okay, I've decided. This is the most beautiful place I've ever been, and I've been to Ikea.
LEAH: Wait till you see the lake. It goes pink at sunset.
TESSA: You said that four times.
LEAH: Because it does.
OMAR: Is there food? Is the food here?
TESSA: There's a lake, Omar.
OMAR: Can I eat the lake?
LEAH: You can fish in it.
OMAR: That's basically yes.
# 1.wet
TESSA: That one's wet. Bend it, if it doesn't snap, it won't burn.
# 1.half
OMAR: Halfway! I'm proud of us. Mostly me.
LEAH: You've picked up zero.
OMAR: Emotional support counts.
# 1.cold
OMAR: IT'S SO COLD. WHY DID NOBODY SAY IT WAS COLD.
LEAH: He said it. "Cold. Deep. Dark."
TESSA: Leah! Shine it over here! I found the deep bit!
# 1.where
LEAH: Tess? ...Tessa?
OMAR: She's messing with you.
LEAH: Tessa!
# 1.omar_face
LEAH: Omar's not laughing. He looks like he saw something.
# 2.fishing
OMAR: Okay, Leah. Fishing lesson. Step one: be quiet. Step two: be quieter.
LEAH: Step three?
OMAR: Step three: blame the fish.
# 2.fish_bark
OMAR: Come on, little buddy. Nobody's going to hurt you. ...That's a lie, I'm going to eat you.
OMAR: I'm naming this one Kevin.
# 2.fish_lost
OMAR: Kevin got away. Kevin's a legend now.
# 2.canoe
LEAH: You're paddling left-handed.
TESSA: Am I? Huh. Must be tired.
# 5.w1
TESSA (walkie): Leah, you there? Fire's good. I'm right by it.
# 5.w2
TESSA (walkie): I hear something by the water. It's probably nothing.
# 5.w3
TESSA (walkie): ...Still by the fire.
# 5.w4
TESSA (walkie): Leah. Where are you right now? Tell me where you are.
# 5.w5
TESSA (walkie): Leah?
TESSA: Leah?
# 7.pryce
PRYCE: Son! I don't want to hurt you! Just show me your hand!
PRYCE: It's in the woods with us. You hear it? That dripping? That's not me.
# 7.seen
PRYCE: Miss, go back to the fire. This isn't your fight.
# 7.omar
OMAR: Leah? Over here. The log. I'm in the log.
# 8.day
TESSA: Remember the island? You let me carve my initials.
TESSA: It's so warm today.
TESSA: When we leave, can I drive? I've never driven out of here.
TESSA: Leah-bug, your dad would have liked me.
TESSA: *two notes, hummed*
TESSA: Omar, don't look at me like that. You used to look at me like I was the sun.
TESSA: I can't remember my mom's name. Isn't that funny? It's right there.
TESSA: The water's so quiet. Everyone down there is so quiet.
# 9.tessa
TESSA: Omar. Omar, it's cold out here. Let me in.
TESSA: You said you loved me. Did you mean the outside of me?
TESSA: Leah, your fire's getting small.
TESSA: *two notes, sung*
TESSA: I'm not going to hurt you. I just need a ride.
# 9.omar
OMAR: Don't listen. Don't listen. Don't listen.
OMAR: How many logs left? Leah, how many?
# 9.dark
OMAR: LEAH. Get back in the light.
# 9.three
OMAR: She used to laugh with her whole face. That thing laughs with its mouth.
# 9.boards
DAD: Leah-bug.
# A.road
TESSA: Leah-bug! Wait! Take me home! Please!
OMAR: Don't stop. Leah. Don't stop.
# D.knock
OMAR: Something's under us. Something's UNDER us.
"""


def _split(text, limit=BOX):
    """Cut a long speech into box-sized pieces at sentence ends (or at a comma, then a space)."""
    out = []
    while len(text) > limit:
        head = text[:limit + 1]
        cuts = [m.end() for m in re.finditer(r"[.!?\"](?= )", head)]
        cut = max(cuts) if cuts and max(cuts) > 18 else 0
        if not cut:
            c = head.rfind(", ")
            cut = c + 1 if c > 30 else head.rfind(" ")
        out.append(text[:cut].strip())
        text = text[cut:].strip()
    return out + [text]


def _parse(src, split=True):
    scenes, cur = {}, None
    for raw in src.strip().splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("# "):
            cur = scenes.setdefault(line[2:].strip(), [])
        elif line.startswith(">"):
            cur += [("", t) for t in _split(line[1:].strip())]
        else:
            who, text = line.split(": ", 1)
            cur += [(who, t) for t in (_split(text) if split else [text])]
    return scenes


SCENES = _parse(_TEXT)
BARKS = _parse(_BARKS, split=False)

# ------------------------------------------------------------------ choices: (question, [label, ...])
CHOICES = {
    "2.keep": ("The photo", ["Keep it", "Throw it out"]),
    "4.read": ("Which register?", ["1891", "1986", "2012"]),
    "4.road": ("Walk out on the road before dark?", ["Yes. Now.", "No. It's getting dark."]),
    "5.tessa": ("TESSA: Leah? Everything okay?", ["Omar's gone. He went to Pryce's.", "Bathroom. Go back to sleep."]),
    "5.where": ("TESSA (walkie): Tell me where you are.", ["Tell her the truth", "Lie: \"At the car.\"", "Say nothing"]),
    "8.test": ("Tessa is at the edge of the light.", ["Call her to the fire", "Let it go"]),
    "9.whistle": ("Dad's whistle is in your hand.", ["Whistle back", "Don't"]),
}

# ------------------------------------------------------------------ objectives
LATE_REGISTER = "Optional: sign the register at Pryce's cabin"
OBJ = {
    "drive": "Drive to Lake Wren Campground", "checkin": "Check in with the host", "sign": "Sign the register in the host cabin",
    "site": "Follow the trail down to Site 9", "tents": "Pitch the tents", "branches": "Find dry branches",
    "light": "Light the campfire", "sit": "Sit down to dinner", "dock": "Go to the dock", "shine": "Keep the light on your friends",
    "register10": "Sign the register before 10", "bed": "Go to bed (your tent)", "tessa": "Talk to Tessa", "fish": "Catch breakfast",
    "photo": "Take a picture of Tessa and Omar", "canoe": "Paddle to Wren Island", "carving": "Look at the carved tree",
    "paddleback": "Paddle back to the dock", "hike": "Hike to the fire tower", "view": "Look at the view", "down": "Head back to camp",
    "evening": "Sit by the fire", "register": "Sign the register", "check": "Check outside", "look_dock": "Look at the dock",
    "omar": "Talk to Omar", "town": "Drive to town", "phone": "Use Pryce's phone", "radio": "Reach the fire tower radio",
    "registers": "Read the old registers", "camp": "Go back to camp", "road": "Walk out on the road", "findomar": "Find Omar",
    "hide": "Something is coming. Hide in the culvert", "breath": "Hold your breath", "tracks": "Follow the tracks",
    "cut": "Cut the rope", "escort": "Get Omar back to camp", "relight": "Relight the fire", "bed_back": "Go back to your tent and sleep",
    "breakin": "Get into Pryce's cabin", "search": "Look around the cabin", "tapes": "Listen to the tapes", "key": "Take the shed key",
    "hunt": "Find Omar before Pryce does", "boathouse": "Reach the boathouse", "day4": "Get ready for tonight",
    "firetest": "The fire test: call Tessa to the fire", "night5": "Keep the fire alive until dawn", "logs": "Fetch the last logs from the boathouse",
    "wait_dusk": "Go back to the campfire and wait for dark",
    "car": "First light. Get to the car", "leave": "Drive out", "signal": "Fire the flare from the tower", "cross": "Cross the lake",
    "wake": "Wake up", "story": "Listen to Mr. Pryce", "talk": "Talk to Omar by the woodpile",
}
HINTS = {
    "move": "W A S D  walk     SHIFT  run     C  crouch     MOUSE  look", "use": "E  use what you are looking at", "flash": "F  flashlight",
    "lantern": "F  flashlight / kerosene lantern / off", "hold": "Hold E", "noise": "It hears you. Walk, crouch, stay off the gravel.",
    "breath": "Hold SPACE: hold your breath", "free": "Tap or hold E to pull free", "drive": "W  gas     S  brake / reverse     A / D  steer     MOUSE  look",
    "canoe": "W  paddle     S  back     A / D  turn", "fish": "Wait for the float to go under, then E", "tab": "TAB  notebook",
    "tracks": "Fresh tracks are sharp. Old ones are soft.", "fire": "Put a log on before the fire burns low",
}
CAPTIONS = {"drip": "[something is dripping]", "drip_near": "[dripping, close]", "steps_stop": "[footsteps stop when you stop]",
            "zip": "[a zipper, slowly]", "whistle": "[two notes, whistled]", "splash": "[a splash]", "knock": "[knocking, under the hull]",
            "click": "[the engine clicks]", "walkie": "[walkie static]"}
PAUSE_CONTROLS = [("W A S D", "walk / drive / paddle"), ("SHIFT", "run"), ("C / CTRL", "crouch"), ("E", "use / hold"),
                  ("F", "flashlight / lantern"), ("SPACE", "hold your breath"), ("Q", "hint pulse"), ("TAB", "notebook")]

WRONG = {1: "She said \"Leah-bug\". I never told her.", 2: "Her face is smeared in the photo.", 3: "She paddles left-handed. She isn't.",
         4: "She won't come into the firelight.", 5: "She doesn't eat.", 6: "She was standing in the lake at 2 a.m.",
         7: "The wet footprints are her size.", 8: "She knew Omar was gone without looking.", 9: "Wet hair. The fire was out.",
         10: "She wrote in the register last night. She said she never left camp.", 11: "She hums Dad's whistle.",
         12: "Her bandage drips clear water."}

SEGMENTS = [("1", "NIGHT 1  -  ARRIVAL"), ("1b", "Night 1  -  the swim"), ("2", "DAY 1  -  LAKE DAY"), ("2b", "Day 1  -  the tower"),
            ("3", "NIGHT 2  -  GHOST STORY"), ("4", "DAY 2  -  STRANDED"), ("4b", "Day 2  -  the way back"), ("5", "NIGHT 3  -  OMAR IS GONE"),
            ("5b", "Night 3  -  the way back"), ("6", "DAY 3  -  PRYCE'S CABIN"), ("7", "NIGHT 4  -  THE HUNT"),
            ("8", "DAY 4  -  DAYLIGHT LIES"), ("8b", "Day 4  -  the fire test"), ("9", "NIGHT 5  -  THE LAST CAMPFIRE"),
            ("9b", "Night 5  -  04:00"), ("A", "ENDING A  -  DAWN"), ("B", "ENDING B  -  PASSENGER"), ("C", "ENDING C  -  SIGNAL"),
            ("D", "ENDING D  -  CROSSING"), ("E", "ENDING E  -  UNDER")]

ENDINGS = {
    "dawn": ("DAWN", ["Lake Wren Campground closed on October 1st.", "The lake was never drained."]),
    "passenger": ("PASSENGER", ["Two got out."]),
    "signal": ("SIGNAL", ["\"Moss, Site 9... says three.\"", "\"Where's the third?\""]),
    "crossing": ("CROSSING", ["Lake Wren has kept 41 guests in 140 years.", "It is very patient."]),
    "under": ("UNDER", ["Leah Moss was right-handed."]),
}
DAWN_ALL = ["Tessa Lind's jacket washed up on Wren Island in the spring.", "Leah went back to get it."]

# ------------------------------------------------------------------ paper: (text, hand) or a note
PAGES = {
    "page_register": dict(lines=[("Aug 2012 - Moss - Site 9 - 3", "camper"), ("Kowalski - Site 2 - 4", "camper"), ("Brandt - Site 6 - 2", "leah"),
                                 ("The Ibarras! - Site 3 - 5", "camper"), ("W. Pryce - Host - 1", "pryce")]),
    "page_night1": dict(lines=[("Aug 2012 - Moss - Site 9 - 3", "camper"), ("Brandt - Site 6 - 2", "camper"), ("W. Pryce - Host - 1", "pryce"),
                               ("Moss - Site 9 - 3", "leah")]),
    "page_night2": dict(lines=[("W. Pryce - Host - 1", "pryce"), ("Moss - Site 9 - 3", "leah"), ("Moss - Site 9 - 3", "leah")]),
    "page_night3": dict(lines=[("Moss - Site 9 - 3", "leah"), ("Moss - Site 9 - 3", "leah"), ("Moss - Site 9 -  4", "tessa"), ("Moss - Site 9 - 3", "leah")]),
    "page_tessa": dict(lines=[("Moss - Site 9 - 3", "leah"), ("Moss - Site 9 - 3", "leah"), ("Moss - Site 9 - 3", "tessa")]),
    "page_night4": dict(lines=[("Moss - Site 9 - 3", "leah"), ("Moss - Site 9 - 3", "leah"), ("Moss - Site 9 - 3", "leah"), ("Moss - Site 9 - 3", "leah")]),
    "page_last": dict(lines=[("Moss - Site 9 - in: 3. out: 2.", "pryce"), ("Last party of the season.", "pryce"), ("W. Pryce - Host - staying.", "pryce")]),
    "page_left": dict(lines=[("Moss - Site 9 - 3", "leah"), ("Moss - Site 9 - 3", "leah"), ("Moss - Site 9 - 3.", "old")]),
    "page_1891": dict(title="1891", lines=[("Ellis W. swam.", "old"), ("Ellis W. is not Ellis W.", "old")]),
    "page_1923": dict(title="1923", lines=[("Party of 6 came. Party of 5 left. The sixth sits on the dock at dawn. We do not look at him.", "old")]),
    "page_1958": dict(title="1958", lines=[("Boy Scouts Troop 41 - 12 boys.", "camper"), ("12 boys. One of them doesn't know the songs.", "old")]),
    "page_1986": dict(title="AUGUST 1986", lines=[("14th. W. & R. Pryce - Host - 2.", "tessa"), ("21st. W. Pryce - Host - 1.", "pryce")]),
    "page_2012": dict(title="AUGUST 2012", lines=[("9th. Moss - Site 9 - 3.", "camper"), ("10th. Moss left early. Man was wet. Counted 3. Should have been 3. Was it?", "pryce")]),
    "note_omar": dict(kind="note", lines=[("Going to Pryce's. Gonna make him tell us what's going on. Back in 20. DON'T tell Tess.", "omar", 46), ("- O", "omar", 46)]),
    "note_one": dict(kind="note", size=(780, 210), lines=[("THE ONE THAT GOT OUT.", "pryce", 70)]),
    "note_got_out": dict(kind="note", size=(640, 520), lines=[("THE ONE THAT GOT OUT.", "pryce", 48), ("Daniel Moss. Went in after the girl, Aug 9. Came up laughing, the wife said. Left next morning. I was in town. I missed it. Only one in 140 years. Where did it go.", "pryce", 34)]),
    "note_rules": dict(kind="note", size=(520, 520), lines=[("RULES", "pryce", 48), ("1. Count them in.", "pryce", 38), ("2. Count them out.", "pryce", 38), ("3. Anyone who swims, check the hand.", "pryce", 38), ("4. Fire. Always fire.", "pryce", 38), ("5. Never answer Ruth.", "pryce", 38)]),
    "note_gather": dict(kind="note", size=(620, 300), lines=[("They gather here. Deepest point. The old forest.", "pryce", 48)]),
    "note_diary": dict(kind="note", size=(640, 760), lined=True, lines=[("Forty seasons. I am tired. The state is selling the land. A company wants to build cabins, a swimming beach, night kayak tours.", "pryce", 34), ("Night kayak tours. God help them.", "pryce", 34), ("This is the last season. If I can count every party in and out this one last time, I will tell someone. Someone has to believe an old man.", "pryce", 34)]),
    "note_camp": dict(kind="note", size=(560, 420), lines=[("CAMP RULES", "print", 44), ("Sign the register every night before ten.", "pryce", 34), ("Keep your fire LIT.", "pryce", 34), ("Nobody in the lake after dark.", "pryce", 34)]),
}


def page_text(key):
    """A page's words, for the line of plain type under it."""
    return "   ".join(t[0] for t in PAGES[key]["lines"]) if key in PAGES else ""
