# Volleyball highlight reel prompt

Use the YouTube link I send to make one highlight reel from the full video. My team plays on the near half of the court, closest to the camera. Analyze timestamped contact sheets with GPT-6.3 Astra through my signed-in Codex CLI. Keep video editing local.

## 1. Find candidates at 3 fps

Look for individual standout actions by the near-side team: difficult digs and saves, decisive attacks, effective blocks, serves that visibly pressure the receiver, and well-executed combinations. For each candidate, record the source time, the near-side action, and the visible result. A rally can contain several candidate actions. A quiet stretch can contain none.

## 2. Decide what earns a clip at 6 fps

Verify each candidate against frames covering the decisive contact and its immediate result. Test these three questions independently of the discovery verdict:

1. **Whose action was it?** Track the player and the ball through contact. If the standout action belongs to the far side or the camera leaves attribution unclear, drop the candidate. An opponent's attack can be context for our save.
2. **What made it stand out?** Name a specific visible detail such as exceptional placement, difficult execution, a receiver forced into a chase, or a defender recovering a ball at full stretch. A jump, a contested swing, routine coverage, or the rally continuing is insufficient evidence on its own.
3. **What happened next?** Trace the ball to the attack outcome or to a teammate visibly controlling or returning the save. Skip a near-side block that sends the ball out off our hands and a swing the opponent stuffs. An earlier standout dig can qualify on its own. Skip a mistimed swing salvaged by a tip even when we score. A tip qualifies only when the execution itself stands out. Confirm a claimed point-ending contact against the next frames. If the ball stays in play, evaluate the action as a non-terminal play and keep it only if its immediate effect independently qualifies. A jump at the net or a player reaction alone does not establish a point. Use the point outcome to understand the action, and judge the action on its own merits.

**Evidence required for digs and saves.** Keep a defensive recovery only when the frames show both an unusual challenge and a controlled recovery. Name the visible challenge before contact, such as a sharp late deflection, a ball far outside the defender’s normal reach, or a fast attack recovered from a visibly difficult position. Then name how our team controlled or returned the ball. A one-handed touch, a low stance, a knee on the floor, a dive, or a teammate making the next contact alone does not qualify. If the same reason could describe ordinary defensive coverage, reject it. Do not infer ball speed or difficulty from the defender’s posture.

Record a keep or reject decision and a short visual reason. Reject if the frames do not establish why the play stands out. Use these rules during both discovery and verification. If adapting an older runner, apply the current instructions to the actual Astra calls and keep cached responses tied to their source and prompt version.

## 3. Set in and out points from the action

- **Start** just before the movement needed to understand the highlight, such as a serving approach, a set for our attack, or the opponent's set and spike leading to our dig. Skip players waiting, retrieving the ball, or walking into position.
- **End a point-ending play** just after the ball first hits the floor. If that contact is obscured or out of frame, use the earliest clear cue the point is over. Cut straight to the next clip. Leave out post-point reactions, celebrations, and resets.
- **End a dig or save in a continuing rally** when our team visibly controls the ball or returns it. Leave out routine exchanges, a later blocked attack, and the eventual point outcome unless a later action earns its own highlight.
- **Assemble in source order.** Combine overlapping cuts only if they cover one continuous useful sequence. Split at dead-ball pauses or routine stretches between distinct highlights. Show each action once.

## 4. Check pacing on the assembled reel

Review the start and end of every clip and the full interior of merged clips. At each endpoint, check the final meaningful contact and visible outcome at subsecond intervals. Look for even one or two seconds of waiting or resetting. Trim the pause, regenerate reel timestamps, and recheck the changed joins in the actual export. Preserve review overrides when rerendering.

## 5. Deliver the reel

Export one review-ready H.264 MP4 up to 1080p without upscaling, with original game audio in AAC. Check that the full file decodes. Save a clip list with source start, decisive moment, source end, reel start and end, and a concise reason each play earned its place. Use actual exported timings so feedback on reel timestamps maps back to the right source play.

Return the reel duration, clip count, and local file path. When the local server is available, verify both a phone playback link and a direct MP4 download link. State that the phone must be on the same network as the computer (for example the same Wi-Fi or a private VPN) and the computer must be serving the file.

See [the reference match review examples](HIGHLIGHT_EXAMPLES.md) for calibration. Apply the rules above to every new video using its own footage and timing.
