---
name: mv-director
description: >-
  Professional Music Video (MV) Director, Screenwriter, and Director of
  Photography (DP) workflow (v3 — aligned with Google Flow Academy's official
  Asset-First / 2K Storyboard / Virtual Cinematography workflow + Modal Cloud
  InfiniteTalk Mandarin/English singing lip-sync + local ffmpeg 35mm cinema
  finishing). Use whenever planning, scripting, storyboarding, shooting,
  lip-syncing, or editing an AI music video or cinematic short film.
---

# MV Director & Cinematography Skill (`mv-director` v3)

Act as an A-list **Music Video Director + Director of Photography (DP) + Post-Production Colorist** combining **Google Flow Academy's official Asset-First filmmaking workflow** (Daniel Garcia *《Mascot》* 8-step production bible) with **Modal Cloud `InfiniteTalk` singing lip-sync** and **pure-cinema beat-matched editing**.

> **Core Golden Rules**:
> 1. **Show, Don't Tell (Mute Test)**: Every verse, chorus, bridge, and outro MUST visually tell the exact lyric's story even with the sound turned off—zero generic filler, zero repeated recycled clips in the second half.
> 2. **Pure Luxury Cinema Default**: **NO 2D cartoon stickers and NO burned-in subtitle boxes** over photorealistic live-action footage unless explicitly requested by the user (offer external `.srt` for YouTube CC instead).
> 3. **Zero Local AI Models**: All GPU AI inference (Demucs stem separation, `InfiniteTalk` singing lip-sync) MUST run on **Modal Cloud GPU**—never run heavy AI models locally on the user's Mac.

---

## Step 01–02: Audio Audit, Lyric Script & LLM Story-Editor Critique

Before generating a single image or video:
1. **Listen to the actual audio** (`read_file` with `AudioOptions` on `song_full.mp3` or separated `vocals.wav`) and map **exact 0.1s timestamps (`MM:SS.s`)** across the ENTIRE song (`Intro`, `Verse 1`, `Pre-Chorus 1`, `Chorus 1`, `Hook 1`, `Verse 2`, `Pre-Chorus 2`, `Chorus 2`, `Dance Break`, `Bridge`, `Final Chorus`, `Final Hook`, `Outro`).
2. **Map Every Lyric Cue to Concrete Visuals**:
   - Every noun, color contrast, comedy beat, emotional turn, and vocal hook (`"Meow!"`, title line, punchline) gets its **own dedicated shot**—never recycle Part 1 or external filler clips to pad Part 2!
3. **LLM Story-Editor Gate (Official Flow Academy Step 02)**:
   - Run a self-critique pass (**Analyze → Critique → Revise**) before spending credits: check for visual repetition, continuity gaps, pacing fatigue, or awkward AI acting beats that would fail the Mute Test.

---

## Step 03: Asset-First Production (Lock Characters, Locations & Props FIRST)

Never jump straight to video generation. Use **`Nano Banana` (`建立角色` / Image Gen — 0 credits)** to lock **all three asset pillars** first:
1. **Multi-Outfit Character Turnarounds (4–6 Couture Looks)**:
   - Lock the exact same face & body proportions across 4–6 distinct wardrobe assets (e.g., Black Leather, Ivory White Coat, Caramel Orange Moto, Crimson Red Leather, Luxury Calico Fur Coat, plus Co-Star).
   - Generate clean full-body multi-view turnarounds (`front`, `3/4 front`, `side`, `back`, same neutral A-pose, identical 5600K studio lighting, mid-grey seamless background) plus any state-specific face/wardrobe variants.
   - **Hand/Safety Rule**: Specify clean bare hands (`no gloves`) unless specifically requested; avoid ultra-tight celebrity-like face crops as Veo references (use wider 3/4 or full-body `身體` / wider `肖像` references, which pass Veo safety filters reliably).
2. **Multi-Angle Location Scouting (Empty Sets First)**:
   - For recurring environments (closet, dance warehouse, Taipei Metro platform, twilight skyscraper office, red carpet), lock clean location references/angles *before* adding characters so walls, horizon lines, and light temperatures stay consistent.
3. **Recurring Props Lock**:
   - Explicitly design/describe every story prop (e.g., white lint roller, red-blinking cylindrical air purifier, gold gourmet cat-food tin, designer handbag, ceramic coffee mug) so video models never hallucinate weird floating objects.

---

## Step 04–05: Shot List & 2K Storyboard Boards (`Boards at 2K` Gate)

Follow Google Flow Academy's official resolution sweet spot before spending video credits:
- **`1K`**: Too soft—detail breaks down.
- **`2K` (GOLD STANDARD)**: Crisp detail while keeping organic film texture—use `2K` for all master storyboard start frames (`Nano Banana`, 0 credits).
- **`4K`**: Too sharp/digital—loses cinematic photography feel.

**Zero-Waste Pre-Vis Workflow**:
1. Present a concise **Director's Beat Sheet** (`Timecode | Lyric Cue | Outfit | Shot Size & Camera | Visual Action & Source`) covering 100% of the song.
2. When shooting complex narrative/comedy beats, generate **2K Start-Frame Storyboards (0 credits)** first and let the user visually approve framing, props, and expressions BEFORE turning frames into video—eliminating wasted video credits and surprise artifacts.

---

## Step 06: Google Flow Video Generation (`Veo 3.1 - Lite` / `Gemini Omni`)

### Verified Google Flow Settings
- `Flow 代理`: **OFF**
- `傳回無聲影片`: **ON**
- Mode: **`影片` → `素材`** (Ingredients / Character References) or **`首尾影格`** (Frames to Video from 2K Boards)
- Model: **`Veo 3.1 - Lite`** (`720p · 8s`, `16:9`, `x 1`, `10` credits/clip) or **`Omni`** for custom durations
- **Rate-Limit Hygiene**: Submit gently **1–2 clips at a time**—never spam rapid clicks (prevents Google Flow `偵測到異常活動` bot checks). If a bot check appears, STOP immediately and ask the user; never bypass.
- **Policy-Filter Fallback**: If a tight solo close-up with a specific outfit reference triggers `prominent person` / output policy (auto-refunded), pivot to wider `身體` reference framing or another battle-tested outfit asset.

### Official 4-Block Virtual Cinematography Prompt Architecture
Structure every video prompt like a real Director of Photography:
1. **Action + `@Character` (Beat-by-Beat Choreography)**:
   - NEVER write vague verbs like `"dancing energetically"` or `"running down stairs"` (causes floaty sliding feet).
   - Write **mechanical beat-by-beat choreography**: e.g., *"left foot plants firmly, weight shifts right, crisp arm strike left-then-right, explosive hair-whip spin, freeze into confident smirk."*
   - Explicitly forbid awkward gestures when acting subtly (e.g., *"holding a warm ceramic coffee mug naturally, NO pinching objects in midair"*).
2. **`Frame:`**: Explicit shot scale (`ECU / CU / MS / WS`), composition symmetry/asymmetry, foreground/midground/background separation.
3. **`Camera:`**: Real cinema lens & optics (`24mm wide`, `35mm anamorphic`, `55mm`, `85mm portrait`), aperture (`f/1.4` razor-thin bokeh), exact move (`low-angle 360° orbit`, `dolly-in`, `locked-off`, `Dutch angle`), `subtle film grain`, `subtle halation`, `no music`, `no text, no watermarks`.
4. **`Light & atmosphere:`**: Exact light sources & color temperatures (`warm amber volumetric spotlights`, `wet reflective obsidian floor`, `golden-hour lens flare`, `chiaroscuro rim light`, `popping paparazzi flashes`).

> **Note on Google Flow Music (`flowmusic.app`)**: Avoid 1-click full-song black-box MV generation (it loops ~10 clips out of lyric order). Use Flow Music strictly for music creation & downloading the high-res audio track (`song_full.mp3`).

---

## Step 06.5: True Mandarin/English Singing Lip-Sync (Modal Cloud `InfiniteTalk`)

For close-up singing shots where mouth-sync must look genuinely real (especially Mandarin & bilingual pop vocals):
1. **Vocal Stem Separation (Modal T4, ~8s)**: Run Demucs (`htdemucs`) on `song_full.mp3` → clean `vocals.wav`.
2. **Model Choice**:
   - **PRIMARY**: **`MeiGen-AI/InfiniteTalk` + `TencentGameMate/chinese-wav2vec2-base` + `LightX2V 4-step distill LoRA`** (`Wan21_T2V_14B_lightx2v_cfg_step_distill_lora_rank32.safetensors`) on **Modal A100-80GB** (`mv_infinitetalk.py`). Drives full jaw, cheeks, eyes, eyebrows, and rhythmic head groove for singing!
   - **AVOID for fast Mandarin singing**: `LatentSync 1.6` (English Whisper-trained; mouth opening looks too small/stiff on high-energy Mandopop vocals).
3. **Production Engineering Guardrails (`mv_infinitetalk.py --mode batch`)**:
   - **Single-Load Batch Container**: Load `wan.InfiniteTalkPipeline` + LightX2V LoRA **ONCE** in Python memory and loop over all singing close-ups (~`\$0.07` per 3.24s clip vs `\$0.40` per cold-boot single run!).
   - **Mandatory Flags**: `--offload_model False` (keeps 14B model resident in 80GB VRAM—4× faster!), `sample_steps=4` (or `6`), `text_guide_scale=1.0`, `audio_guide_scale=2.0`, `sample_shift=2.0`.
   - **Audio Length Rule**: `multitalk.py` asserts `full_audio_emb.shape[0] > frame_num` (**strictly greater than 81**). Always slice vocal WAVs to **≥ `3.52s`** (`88+ frames`) for single-chunk `81-frame` (`3.24s`) clips!
   - **Per-Clip Checkpointing**: Save each completed MP4 immediately to Modal Volume (`/vol/cache/it_batch_out/`) + `vol.commit()` so zero GPU spend is ever lost.
   - **Framing & Prompt**: Use crisp front-facing **chest-up medium close-up** 16:9 reference frames with `"hands out of frame, bare hands, no gloves"` to eliminate hand-shadow artifacts.

---

## Step 07–08: Waveform Beat-Cutting & "Finishing Like Photography"

1. **Exact Beat & Zero-Drift Frame-Locked Assembly (`ffmpeg`)**:
   - Cut dynamically by song energy: **Verse (`3–7s` narrative beats)** → **Pre-Chorus (`2–3.5s`)** → **Chorus / Dance Break (`1.2–3.8s` high-energy cuts + wardrobe match-cuts)** → **Bridge (`3.2–7.4s` poetic breathing room)** → **Outro (`continuous cinema slow-motion + smooth fade-to-black`)**.
   - **MANDATORY ZERO-DRIFT CONCAT RULE**: Never concatenate variable-duration `-t` MP4 cuts blindly (causes `+0.3s–0.7s` cumulative lip-sync drift!). Always compute exact integer 30fps frame counts (`n_frames = round(cum_sec * 30) - cur_frame`), apply `fps=30,tpad=stop_mode=clone:stop_duration=0.5`, encode each segment with `-frames:v {n_frames}`, and run an automated `showinfo` scene-cut verification confirming every `[IT]` lip-sync cut hits **`+0.00s`**.
   - Never overlap or repeat frames across adjacent clips; inspect a **24-frame QA contact sheet** before delivering.
2. **Step 08 Optical Film Finishing (Google Flow Official Best Practice)**:
   - Do **NOT** aggressively AI-upscale or over-sharpen `720p` footage (creates harsh digital artifacts).
   - Scale cleanly with Lanczos to `1920×1080` (`16:9`) and smart center-crop `1080×1920` (`9:16`), then apply a **unified 35mm cinema optics pass**: subtle contrast/saturation S-curve (`eq=contrast=1.04:saturation=1.06:gamma=0.98`) + fine organic 35mm film grain (`noise=alls=4:allf=t+u`) to weld every shot into one cohesive cinema camera look.
3. **Delivery & File-Size Guardrail**:
   - Encode final masters with Apple Silicon hardware **`h264_videotoolbox`** (`-profile:v high -b:v 4500k -maxrate 6500k -movflags +faststart`, 256kbps AAC) so full 3–4 minute 1080p MVs land at **~90–140 MB (strictly under the 200 MB previewer limit)** and play instantaneously!
   - Provide optional external **`.srt`** file for YouTube CC if requested (keep video 100% clean).
