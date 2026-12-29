# Motion Cricket

A Wii Sports-style 3D cricket game. The laptop/TV shows the game, the phone is the bat (motion sensors).

## Working with server.py
- `server.py` is the whole game: FastAPI server, TV page (`TV_HTML`) and phone page (`BAT_HTML`).
- It is about 3.2 MB because of embedded base64 audio and 3D model data. Never read the whole file. Search for a function name, then read a small line range.
- Do not touch `BED_B64`, `FX_B64`, `VC_B64`, `VC_MAP`, `XBOT_B64`, `XBOT_META`, `HUMAN_B64`, `HUMAN_META`.
- TV page JavaScript must stay ES5 (`var` and `function` only; no arrow functions, `let`, `const` or template literals) so old TV browsers work. No CSS `inset`, `min()`, `clamp()` or flex `gap` there.
- `TV_HTML` is a raw triple-quoted string, so it cannot contain three double quotes in a row.
- The phone page may use modern JavaScript.

## Run
- `python server.py --cert cert.pem --key key.pem`
- Laptop: `https://localhost:8000/?low=1`. Phone, same Wi-Fi: `https://<laptop-ip>:8000/bat`
- Phone sensors need HTTPS. `cert.pem` and `key.pem` are self-signed, stay in `.gitignore`, and must never be committed.
- Stop the server before restarting it after a change.

## Where things are in server.py
- `var CK = (function()`: ball physics, fielders, runs, catches. `runsFor`: runs per shot. `setPowerplay`: field changes.
- `SQ`: real squads per team for t20, odi and test. Quick 5 uses t20. `setSquads()` applies them.
- `makePlayer` / `attachRig` / `syncRigs`: players. The game animates simple hidden limbs (`armL`, `armR`, `legL`, `legR`) and the human model's bones copy them. The old XBOT mannequin is only the fallback if the human model fails.
- `batterFeet` / `syncBatter`: the batter's stance, stride, backlift, follow-through and grip. `SHOT_PROFILES` and `BAT_POSES` hold the numbers per shot.
- `human` / `dressAll` / `lookFor` / `paintPlayer`: human bodies (MakeHuman, CC0), and each player's face, hair, beard, kit, name and number, made up from his name. `LOOKS` sets a player by hand. `tools/build_human.py` rebuilds the body.
- `GROUNDS` / `TIMES`: the six stadiums and day / evening / night. `buildGround` makes a stadium as a few merged meshes (`Batch`), `setWorld` applies the menu choice (`sel.ground`, `sel.time`). In a match N changes the time and G the stadium.
- `animateField`: fielders, keeper and umpire (ready crouch, dives, pick-ups, signals). A player's `ex` (bend, twist, crouch, head, arms, dive) is blended into his bones by `syncRigs`. `animateBowler`: run-up, leap, follow-through.
- `updateFx` / `puff` / `party`: dust, confetti and fireworks. `updateBlobs`: soft shadows. `drawScreen`: the big screen.
- `cullUnseen`: switches off crowd slices and players the camera cannot see.
- `LOW`: low mode for weak laptops (no shadows, small crowd, the smaller of the two human bodies). `?low=1`, `?low=0`, or press L in a match.
- `renderMenu`, `menuNav`, `openMenu`, `hideMenu`: menu and team select.
- Career mode: functions and data start with `cr` / `CR_`, state is in `career`, saved in the browser as `cricketCareer`. `CR_NETS`: academy goals. `CR_LV`: academy, Under 16 and domestic seasons. `crOffers`: who wants the player. `crPlay` starts a career game, `crSetup` changes the match for it, `crCatchUp` plays the balls the player does not face, `crRecord` saves the result, `crLeave` restores the quick match choices. Career teams sit in `TEAMS` after the first `NTEAM`, so loop over teams with `NTEAM`.
- Nets: `inNets()` is true in practice and academy nets. `buildCage` / `setNets` show the cage and hide the fielders, `netShot` stops the ball in the net and keeps what the shot was worth. `quiet()` mutes commentary in practice, nets and academy matches.
- `startMatch`, `bowl`, `frame`: match start, a delivery, the main loop.

## Rules the owner wants
- Real recorded sounds and the ElevenLabs commentary only. No computer or browser voice.
- No runs inside the 30-yard circle except on a misfield or dropped catch.
- Powerplay: 2 overs in Quick 5, 6 in T20, 10 in ODI, none in Test or practice.
- Speed matters. The owner's laptop has 4 GB of RAM, so test in low mode.
- Keep replies short and simple.

## Apps
- Pushing to GitHub makes Actions build the Android APK (phone bat) and the Windows .exe.
- `python tools/sync_bat.py` copies the phone page into the Android app. Run it after changing `BAT_HTML`; the phone then needs the new APK.
- **Do not commit or push unless the owner asks for it in that message.** Make the change, run the game, and let the owner test it first. The owner pushes.
- `build_windows.bat` builds the Windows .exe on this laptop without GitHub.
- Never force push.

## Career plan (agreed with the owner)
- Order: Academy, Under 16, Under 19, Domestic (made-up city team), National team with a World Cup. The player bats only as himself or herself; the rest of the innings is worked out.
- The player types his or her own name (laptop keys or the phone's name box); no ready-made names.
- Academy: pass 2 of 3 nets and play 3 academy matches, then offers open (Under 16 or domestic clubs). Staying in the academy is always allowed.
- Done: academy, offers, Under 16 season, domestic season. Next: Under 19, skills, national team with a World Cup. Bowling by the player comes later as its own job.

## Known gaps
- Three.js loads from a CDN, so the laptop needs internet to start the game.
- Idea, not started: run the server inside the phone app so no laptop program is needed.

## Website
Website: / is the home screen, /play is the game, /bat is the phone page. Hosted on Render using render.yaml. Every push to main updates the live site. python server.py --online gives every TV its own 5-character code; without --online there is one room and no code. Keep /tts off in online mode.
