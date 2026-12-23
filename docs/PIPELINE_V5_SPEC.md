# Zero-Cost Cloud AI 短影音全自動製片工作流技術規格書（KoKo Studio Pipeline v5）

> **適用對象**：提供給其他 AI Agent 或工程師參考、復現、改進與效能優化。  
> **核心目標**：**$0 付費 AI API、零本機 GPU 依賴**，全雲端 Serverless 產出接近商業短影音水準的 **16:9 橫屏（YouTube / B站）＋ 9:16 豎屏（Shorts / Reels / TikTok）** 雙版本母帶，支援 **實拍級真人對嘴（Live-Action S2V）** 與 **2D 動漫對嘴（Zero-GPU Kuchipaku v4）** 雙路線。

---

## 1. 系統總覽與硬體資源設計

- **算力平台**：[Modal.com](https://modal.com) Starter 方案（每月 **$30 免費算力額度**，建議設定 Usage Limit = `$28` 確保實際帳單永遠為 `$0`）。
- **持久化快取（Modal Volume）**：掛載單一持久卷 `anime-studio-cache` → `/vol`：
  - `/vol/hf_cache/`：所有 HuggingFace 大模型權重只下載一次，後續零等待。
  - `/vol/voices/`：永久鎖定的角色聲紋母檔（台灣女聲 `koko_tw_v1_ref.wav`、日語女聲 `koko_jp_v1_ref.wav`）與動漫嘴型精靈圖快取。
  - `/vol/episodes/<episode_id>/`：每集獨立的配音（`vo_tw/`）、配樂（`bgm_*.wav`）、各鏡無聲影片（`clips/shot*_silent.mp4`）與雙版母帶（`final/`），支援**單鏡重算**與 **$0.01 純 CPU 快速重組（`--reassemble-only`）**。
- **零映像檔重建原則（Zero-Rebuild Cache Discipline）**：在 Modal 上針對不同階段維持固定不變的 Image 定義（`tts_image`、`s2v_image`、`video_bgm_image`、`assemble_image`），避免隨意改動 `pip_install` 列表導致容器重建浪費時間與額度。

### 端到端製片管線架構圖

```mermaid
flowchart TD
    A["1. 腳本與分鏡企劃<br/>script.json (繁中字幕 + TTS語音稿 + 分鏡Prompt)"] --> B["2. 關鍵影格生成 (GPU)<br/>Z-Image-Turbo (空鏡/美食)<br/>Qwen-Image-Edit (角色鎖臉換表情)"]
    B --> QA1{"QA 門檻 1<br/>人工/多模態視覺檢查<br/>(手指/雜物/構圖/一致度)"}
    QA1 -->|不通過：單張換Seed重拍| B
    QA1 -->|全數通過| C["3. 音訊平行生成 (GPU)<br/>Qwen3-TTS Base (真人台灣女聲克隆)<br/>ACE-Step 1.5 XL Turbo (純單樂器配樂)"]
    C --> QA2{"QA 門檻 2<br/>逐句試聽檢查<br/>(台灣腔/多音字/零機械音/零怪音效)"}
    QA2 -->|不通過：單句修正重錄| C
    QA2 -->|全數通過| D1["4A. 說話鏡頭平行算圖 (3x H100/A100)<br/>Wan2.2-S2V-14B<br/>音訊驅動原生真人對嘴與演技"]
    QA2 -->|全數通過| D2["4B. 空鏡/美食/動漫鏡頭平行算圖 (3x L40S)<br/>Wan2.2-TI2V-5B<br/>24fps 電影運鏡"]
    D1 --> E["5. 雲端 4-Core CPU 母帶合成 (~1分鐘, $0.01)<br/>1.0x 原速精準對嘴 + 第1鏡第0幀無縫封面<br/>16:9 & 9:16 智慧裁切/平移 + 繁中 libass 字幕<br/>側鏈閃避混音 (-14 LUFS) + faststart"]
    D2 --> E
    E --> QA3{"QA 門檻 3<br/>全片 16:9 + 9:16 雙版逐秒視聽品管"}
    QA3 -->|單鏡/裁切/字幕微調| E
    QA3 -->|100% 通過| F["6. 交付雙版本 MP4 母帶<br/>epXX_16x9_YYYYMMDD.mp4<br/>epXX_9x16_YYYYMMDD.mp4"]
```

---

## 2. 完整開源模型技術棧與實測成本（$0 付費 API）

| 階段 | 任務 | 開源模型（HuggingFace ID） | 授權 | Modal GPU | 單集實測耗時 | 單集實測額度 |
| :--- | :--- | :--- | :---: | :--- | :---: | :---: |
| **關鍵影格（空鏡/主角底圖）** | 35mm 實拍美食/場景/主角定妝 | `Tongyi-MAI/Z-Image-Turbo` | Apache 2.0 | `L40S` | ~15 秒/張 | ~$0.02 / 3張 |
| **角色跨鏡頭鎖臉** | 鎖定同張真人臉換表情、手勢、光影 | `Qwen/Qwen-Image-Edit` | Apache 2.0 | `A100-80GB` / `H100` | ~25 秒/張 | ~$0.12 / 2張 |
| **角色語音（台灣女聲）** | 零機械音純台灣腔真人少女聲線克隆 | `Qwen/Qwen3-TTS-12Hz-1.7B-Base` | Apache 2.0 | `L40S` / `A10G` / `L4` | ~45 秒 / 6句 | ~$0.03 |
| **原創配樂（BGM）** | 嚴格單樂器輕音樂（鋼琴/吉他/豎琴） | `ACE-Step/acestep-v15-xl-turbo-diffusers` | MIT | `L40S` / `A10G` | ~30 秒 / 46s | ~$0.07 |
| **真人對嘴鏡頭（S2V）** | 音訊驅動嘴型、牙齒、眨眼、耳動 | `Wan-AI/Wan2.2-S2V-14B` | Apache 2.0 | `H100` / `A100-80GB`（平行 3 顆） | ~8 分鐘 / 3鏡 | ~$1.85 / 3鏡 |
| **空鏡/美食/動漫鏡頭** | 24fps 高質感 I2V 運鏡 | `Wan-AI/Wan2.2-TI2V-5B-Diffusers` | Apache 2.0 | `L40S`（平行 3～4 顆） | ~3 分鐘 / 3鏡 | ~$0.30 / 3鏡 |
| **母帶合成與雙版輸出** | FFmpeg 剪輯、混音、繁中字幕、快啟 | `FFmpeg 7.1 + libass + Noto CJK TC` | GPL/OFL | `4-Core CPU`（0 GPU） | ~1 分 15 秒 | ~$0.01 |

- **單集全流程實測總額度（6 鏡實拍真人對嘴版）**：約 **$2.20 ～ $2.50**（Modal 每月 $30 免費額度可免費製作 **11～13 集**）。
- **單集全流程實測總額度（6 鏡 2D 動漫版，全走 TI2V-5B + 0-GPU 口型引擎）**：約 **$1.30 ～ $1.50**（每月可免費製作 **約 20 集**）。

---

## 3. 各階段關鍵實作細節與「實戰避坑指南」

### 3.1 關鍵影格與跨鏡頭鎖臉（Keyframes & Face-Locking）
- **主角顏值與風格鎖定**：實拍角色改採 `Japanese live-action cinema, 50mm f/1.2, soft luminous skin, baby-face 17yo, rounded fluffy calico cat ears`，鎖定單一底圖後，其餘說話鏡頭全用 **`Qwen/Qwen-Image-Edit`** 以該定妝圖為輸入改姿勢與光影。
- **避坑 #1（道具幻覺）**：在美食/靜物空鏡 Prompt 中**絕對不要寫出實體攝影機型號**（例如 `shot on ARRI Alexa Mini`），避免生成黑色攝影機。

### 3.2 零大陸腔、零機械音「道地台灣女聲」工程
1. 禁止純文字 `VoiceDesign` 講台灣腔。
2. 禁止對參考音檔做任何「變調（Pitch-Shift）」。
3. 零變調台灣真人女聲原音（`/vol/voices/koko_tw_v1_ref.wav`）搭配 `Qwen/Qwen3-TTS-12Hz-1.7B-Base` `generate_voice_clone(..., language="Chinese")` ＋暖聲 EQ 鏈：
   ```text
   highpass=f=85,equalizer=f=240:t=q:w=1.1:g=2.0,equalizer=f=3400:t=q:w=1.4:g=-2.8,equalizer=f=5200:t=q:w=1.6:g=-1.8,treble=g=1.2:f=10500,lowpass=f=11500
   ```
4. **避坑 #2（繁體字觸發廣東話＋台灣在地多音字）**：TTS 語音稿一律轉簡體中文送進模型，畫面 `.ass` 字幕維持 100% 繁體中文；台灣多音字如「刈包」→「挂包」、句尾「喔」→「哦」。

### 3.3 零怪音效單樂器原創配樂（BGM）
- `ACE-Step/acestep-v15-xl-turbo-diffusers`（16 steps, 48kHz），嚴格單樂器 Prompt。
- 混音：`lowpass=f=6800`、`equalizer=f=2400:g=-3.5`、音量 `0.22`、`sidechaincompress=threshold=0.015:ratio=5.0:attack=20:release=450`。

### 3.4 `Wan2.2-S2V-14B` 雲端部署與長句對嘴必補丁
1. 免編譯 `flash-attn` 的 4D PyTorch 原生 SDPA 補丁注入 `/opt/Wan2.2/wan/modules/attention.py`。
2. **避坑 #3（超過 5 秒音訊被截斷凍格）**：
   ```python
   num_clip = max(min_clips, min(2, math.ceil((vo_dur + 0.45) / 5.0)))
   ```
3. **避坑 #4（TI2V 實拍負面詞衝突）**：移除 `"photorealistic"`，改放 `"anime, cartoon, 3D CGI, people, hands, fingers, chopsticks, camera, tripod"`。

### 3.5 雲端 CPU 母帶合成與 16:9 / 9:16 一源雙出
1. `native_s2v: true` 保持 `1.0x` 原速、`0.00s` 延遲、`tpad=stop_mode=clone` 尾端補幀、`scale=1248:704:force_original_aspect_ratio=increase:flags=lanczos,crop=1248:704`。
2. Bright Frame-0 Cover（`1.65s`）：第 1 鏡為 S2V 時直接抽取 `shot1_base24.mp4` 第 0 幀且不做 `zoompan`，`1.20s` 轉場零雙眼殘影。
3. 9:16 智慧構圖：`center` / `left_focus`（`(iw-396)*0.20`）/ `pan_left_to_right`。
4. 雙版字幕：16:9 `64px` Bold 描邊 `4.0` `MarginV=34`；9:16 `58px` Bold 描邊 `4.2`（每行最多 10 字）`MarginV=195` `MarginR=46`。
5. 廣電相容：`libx264 -profile:v main -level 4.0 -pix_fmt yuv420p`、`aac -b:a 192k`、`loudnorm=I=-14:TP=-1.5:LRA=11`、`-movflags +faststart`。

---

## 4. 2D 動漫路線額外模組（Zero-GPU Real-Art Kuchipaku v4）
- 真實畫風 3 態嘴型精靈圖（`/vol/voices/koko_mouth_sprites.npz`）
- 2D 最小平方膚色平面抹除（Skin-Plane Erase）
- Dark-Ink Upper-Face PyrLK 光流追蹤 + `estimateAffinePartial2D` + Savitzky-Golay 平滑 + 12fps RMS 驅動

---

## 5. 嚴格三道品管門檻（Mandatory QA Gates）
1. **Gate 1**：關鍵影格視覺 QA（手指/一致度/雜物）
2. **Gate 2**：逐句配音與配樂音訊 QA（台灣腔/多音字/零機械音）
3. **Gate 3**：16:9 + 9:16 雙版全片視聽 QA（支援 `--reassemble-only` $0.01 1 分鐘重組）
