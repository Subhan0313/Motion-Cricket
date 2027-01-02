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
- Ball physics in `CK`: `airStep` (gravity, drag, spin curve), `groundHit` (bounce and grip), `flyDelivery` (bowls and aims a ball), `simulateFlight` (after the bat; `path.after` is what it does past the rope). `POWER` sets shot speeds, so check the share of 4s, 6s and catches after changing it.
- Bat on ball (owner's choice): `judgeContact` gives `off` (distance from the middle of the bat, 1 = its edge) and `part` (`batPart`: inside, outside, top, bottom). From the middle the ball goes where the bat swings; off an edge `edgeOff` sends it where it touched, whatever the swing. `REACH`: ball heights a pull, cut or sweep can reach, so yorkers cannot be pulled or cut (`j.why` says so on screen). `dragOn`: an edge onto the stumps. The ball is hit when it reaches the bat (`S.hit`, `S.hitAt`, `batOnBall`), not when the button goes down.
- `updateLoose`: the ball after the result (to the keeper, off the stumps, into the stand, thrown in). `blastStumps` / `updateStumps`: flying stumps and bails. `grassMat`: grass blades and cloud shadows. `drawTrail`: the streak behind the ball.
- `SQ`: squads per team for t20, odi and test. The names are made up, full names close to real ones (Jaspret Bumrak, Virad Kohly). `fullName` and `fitLine` put them on the score bar; on a narrow screen a long one shows the surname only. Never put real player names back: the owner wants to earn money with the game. Quick 5 uses t20. `setSquads()` applies them.
- `makePlayer` / `attachRig` / `syncRigs`: players. The game animates simple hidden limbs (`armL`, `armR`, `legL`, `legR`) and the human model's bones copy them. The old XBOT mannequin is only the fallback if the human model fails.
- `batterFeet` / `syncBatter`: the batter's stance, stride, backlift, follow-through and grip. `SHOT_PROFILES` and `BAT_POSES` hold the numbers per shot.
- `human` / `dressAll` / `lookFor` / `paintPlayer`: human bodies (MakeHuman, CC0), and each player's face, hair, beard, kit, name and number, made up from his name. `LOOKS` sets a player by hand. `tools/build_human.py` rebuilds the body.
- `GROUNDS` / `TIMES`: the six stadiums and day / evening / night. `buildGround` makes a stadium as a few merged meshes (`Batch`), `setWorld` applies the menu choice (`sel.ground`, `sel.time`). In a match N changes the time and G the stadium.
- `animateField`: fielders, keeper and umpire (ready crouch, dives, pick-ups, signals). A player's `ex` (bend, twist, crouch, head, arms, dive) is blended into his bones by `syncRigs`. `animateBowler`: run-up, leap, follow-through.
- `updateFx` / `puff` / `party`: dust, confetti and fireworks. `updateBlobs`: soft shadows. `drawScreen`: the big screen.
- `cullUnseen`: switches off crowd slices and players the camera cannot see.
- Shadows: `moveShadows` keeps the shadow area on the play, `inShadow` picks who casts, `updateBlobs` draws soft ones outside it. `bladeSets` / `moveBlades`: tiny 3D grass in two patches, fine ones near the camera and bigger ones beyond. `applyQ` cuts both if the game runs slowly.
- `LOW`: low mode for weak laptops (smaller shadows redrawn every other frame, less grass, small crowd, the smaller of the two human bodies). `?low=1`, `?low=0`, or press L in a match.
- `renderMenu`, `menuNav`, `openMenu`, `hideMenu`: menu and team select.
- Career mode: functions and data start with `cr` / `CR_`, state is in `career`, saved in the browser as `cricketCareer`. `CR_NETS`: academy goals. `CR_LV`: academy, Under 16, Under 19, club (`dom`) and national (`nat`) levels. He has a club (`me.club`, -1 none) and a country side (`me.cty`) at the same time; `crNext()` says which match is next (club and country take turns, then the league final, then the World Cup). `crOffers`: who wants the player. `CR_WANT`: what each club asks for in his last five innings (runs at a strike rate, 50s or a 100), checked by `crEarn` after every match; earned offers are kept in `me.got`. `crPlay` starts a career game, `crSetup` changes the match for it, `crCatchUp` plays the balls the player does not face, `crRecord` saves the result, `crLeave` restores the quick match choices. `renderCar` draws the career screens (`#mCar`) as cards like the main menu: `crHub`, `crNetsPage`, `crOfferPage`, `crNewPage`, `crHistPage`, `crSeasPage`, `crSkillPage`. `crLeague` / `crRound` / `crLeagueEnd`: club league and final (`me.sea`). `crCupNew` / `crCupRecord`: World Cup every second national season (`me.cup`, `me.wcY`). `crCall`: Under 19 and national call-ups (rules in `CR_CALL`). `CR_SKILLS`: skills, used in `crSetup` (`CK.setDiff` has `pow` for power). `crTick` ends a season, `crNewSeason` starts one. Saves are `v:3`; `crFill` upgrades older ones. History (`chist`) has My record, Teams, Matches and Seasons (`me.yrs`, honours in `me.hon`): `me.clubs` is the record per club, `me.been` the clubs he signed for, `me.log` the last 60 matches. `lo` and `hi` in `CR_LV` and `FORMATS` are runs an over for the target, set near real scores. Career teams sit in `TEAMS` after the first `NTEAM`, so loop over teams with `NTEAM`.
- Nets: `inNets()` is true in practice and academy nets. `buildCage` / `setNets` show the cage and hide the fielders, `netShot` stops the ball in the net and keeps what the shot was worth. `quiet()` mutes commentary in practice, nets and academy matches.
- `startMatch`, `bowl`, `frame`: match start, a delivery, the main loop.
- Two innings: `mt` (which innings, who you are, two players), `sel.bat` / `sel.bowl` are always the sides batting and bowling right now, `leaveMatch` puts your choice back. `sel.full` = bat and bowl, `sel.vs` = two players. Test and career are bat only. `openToss`, `openBreak`, `afterInnings`: toss, innings break, what comes next. `score.first` = no target yet.
- Player bowling: `plan` (ball `k`, aim spot `x`/`z` in metres, `side` of the wicket), `REL` (release meter), `releaseBall`, `letGo`. `aiSwing` in `CK` picks the computer's shot, `AI_SIG` is its timing error per difficulty. `simBall` / `skipOver` play overs without showing them.
- Bowling view: the camera starts high behind the bowler (`runMark`), runs with him, and ends behind the umpire, who stands in the middle (`umpire`); then it moves in towards the batter (in `frame`). Order of a ball: aim, run in, then swing (`plan.k`) and speed (`plan.sp`, `SPEEDS`, `paceOf`) are chosen during the run-up (`drawRun`, `#runP`; phone `#pickPad`, one drag area like a controller stick: left/right swing, up/down speed; `SIDES` is the left to right order), then let go. `REL` is in parts of the run-up, so change it if the run-up times in `bowl` change. `runner` / `runBat` / `animateRunner`: the batter at the other end, hidden in nets. `setAim` / `nudge` / `aimAt`: move the aim circle (keys, mouse, phone pad). `bend` / `bowlTilt`: aftertouch in the run-up. `spotFor` / `stumpX`: aim spot to line at the stumps and back; the circle moves by itself when the side or bowler changes so the line stays. `CK.makeDelivery` lands the ball on `bx`/`bz` when a person bowls.
- Fielder speed: `RUN_V` and `NEAR_V` in `CK` (metres a second). Between balls `animateField` moves the fielders and `animateBowler` the bowler; never let both move the same man, or he shakes.
- Fields: `CK.FIELDS` (six presets), `FIELD_BASE` (the wanted places), `layout` (2 men outside the circle in a powerplay, 5 after it), `moveFielder`, `placeName`. Yours: `plan.field` (-1 = moved by hand), `moveMan`, key P, phone tab "Set the field" (`#fieldPad`). The computer: `noteHit` keeps your last 60 shots (`ckHits` in the browser), `captain` picks the field that guards them best and moves one man to the gap. `aiSwing` looks for gaps in your field with `gapAt`.
- Two players: `menu.mine` / `menu.mine2` are the sides of player 1 and 2 on the team page (`#tsP1`, `#tsP2`; phone `#sideBox`). Different sides = `mt.vs`, same side = `mt.co`; `two()` is either. In one team player 1 has batter 0 and player 2 batter 1 (`batPl`), and they bowl by turns, over by over.
- Running in one team: `co` and the `co...` functions (`coPress`, `coTick`, `coField`, `coStep`, `coArrive`, `coEarly`), run buttons on both phones, keys F and P, strip `#coP`. Here runs are what the players really run, also inside the circle; `CO_V` is their speed. `finish` takes `slot` (who is out), `str` (who faces next), `bye` and `dead` for this.
- Toss with two players: `toss.by` calls (they take turns, `tossBy`), `tossPl()` says whose turn it is, `tossNo` ignores the other phone, and `sendState` sends that phone a waiting line. Against each other the winner picks bat or bowl; in one team the caller picks, or the computer if it wins.
- `coCam`: in one team the camera stays with the two batters after the shot and turns so the ball is behind them. The strip `#coP` shows only after the ball was played (`drawCo`).
- Extras and outs in `finish`: wide, no ball, free hit (`score.free`, not in Test), LBW (`padHit`), stumping (`passedBat`), run out (`tryRun`, `runMore`). None in nets. They have no recorded voice, so commentary shows text only.
- `sup` / `startSuper`: super over after a tie (also career finals and World Cup). `replayOf` / `stepReplay`: replays. `warm`: six easy balls before a new player's first match (`ckWarm`). `saveTour` / `loadTour`: the cup is kept in `cricketTour`.
- QR screen: `pairShow` / `setPhone`. It stays open after the first phone so a second one can scan, with a Continue button there and on the phone (`sendState` sends that one-row menu while `pairOpen`). With two phones it closes by itself.
- Phones: `Hub` seats two phones (`phone`, `phone2`) by the `pid` each one sends; messages to the TV carry `pl` (1 or 2). `links` = one direct link per phone. Outside two player mode any phone works.
- Batting keys (owner's choice): S swings, the arrows held choose where (`KEY_DIR`): up straight, right + up covers, right = off side, left = leg side (the ball goes to the side pressed on the screen), down = behind. Shift held = lofted, Space block. `arrowsBowl()`: the arrows aim the ball when a person bowls, unless that bowler has a phone.
- Atmosphere: `T.air` in `TIMES` = haze start, haze end, haze strength. `haze`, `sunGlow`, `beamMat` (floodlight shafts), `motes`, `starSky`; `moveAir` moves them. `roomMat` = lit rooms between decks, `flagMat` = waving flags. `Batch.quad` takes light per corner (`sh`), `roundOff` makes curves look round. `fanCol` / `dressCrowd`: crowd in team colours. `paintGrass` also paints the stand shadow.
- Smooth edges: low mode uses `smoothEdges` (FXAA, about 3 ms a frame on the owner's laptop; the browser's own smoothing cost about 10), normal mode uses the browser's. It is off with the old three.js r124, where it gives a black picture. Low mode draws every pixel of the screen (`AQ_PR` 1): at 0.9 and 0.8 the owner saw a blurred, blocky picture, and it won only about 5 to 7 fps. `autoQ` goes below 1 there only under about 22 fps. `smoothEdges` follows each edge and sharpens the rest a little (`sh`).
- Graphics setting: `gfx` (saved as `ckGfx`), `autoQ` lowers quality below about 49 fps and goes back if nothing helped.
- `split_models`: cuts the 3D bodies out of `TV_HTML` at start and serves them as `/model/*.js`, cached for good. The old mannequin is only fetched if the human body fails.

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
- Order: Academy, then a club and a country side together (Under 16, Under 19, national team with a World Cup). Joining one never means leaving the other. The player bats only as himself or herself; the rest of the innings is worked out.
- The player types his or her own name (laptop keys or the phone's name box); no ready-made names.
- Academy: pass 2 of 3 nets and play 3 academy matches, then offers open (Under 16 or domestic clubs). Staying in the academy is always allowed.
- Done: academy, offers, club league and final, Under 16, Under 19, national team, World Cup, skills, seasons, history. Bowling by the player works in quick matches and tournaments, not in career yet.

## Known gaps
- Three.js loads from a CDN, so the laptop needs internet to start the game.
- Idea, not started: run the server inside the phone app so no laptop program is needed.

## Website
Website: / is the home screen, /play is the game (phones are sent on to /bat, `?tv=1` stops that), /bat is the phone page. Hosted on Render using render.yaml. Every push to main updates the live site. python server.py --online gives every TV its own 5-character code; without --online there is one room and no code. Keep /tts off in online mode.

Sharing: `.share` buttons on the home screen and `#pShare` on the phone after a match, online only. `og_image` adds the picture for link previews (needs `RENDER_EXTERNAL_URL`, which Render sets). Counter: `tally` adds to `COUNTS` (home, screens, phones, started, finished), `print_counts` writes a `COUNT` line to the server log every ten minutes. Totals only: never store who the visitors are.

Home screen (`HOME_HTML`): a game website with modes, an 8-lesson tutorial (timing trainer, shot wheel, bowling meter), controls, stadiums and help. It also opens in TV browsers, so the same ES5 and CSS limits as the TV page apply. `HOME_IMG` holds its pictures (base64, taken in the game), served as `/img/<name>.jpg` and cached for good; never read those lines. If controls, shots, bowling zones (`REL`) or modes change in the game, change the lessons too. Look: Swiss poster. White, one font family (Helvetica / Arial, no web fonts), black hairlines, square corners, text on the left, and one red `#e4002b` for the ball, the main button and the chosen item. No other colours except the game's own zones in the bowling meter.
