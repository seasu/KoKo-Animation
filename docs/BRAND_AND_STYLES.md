# KoKo Studio 品牌調性與雙路線製片規範（Brand & Style Guide）

本文件定義 **KoKo Studio** 的核心頻道調性與兩條正式內容路線，供所有腳本企劃、AI Agent 與工程流程遵循。

---

## 1. 頻道核心調性（Brand Voice & Tone）

- **核心定位**：結合「**台灣／東亞節氣、年節習俗與在地美食**」的治癒系輕知識短影音（每集 35–45 秒）。
- **敘事節奏**：
  1. **開頭 3 秒鉤子（Hook）**：用反差或冷知識提問抓注意力（例如「尾牙雞頭朝誰其實超可怕？！」）。
  2. **中段視覺美食／習俗科普（2–3 鏡）**：用高質感美食特寫＋口語化小故事說明由來。
  3. **結尾暖心祝福（End Card）**：回到主角互動與祝福，留下記憶點與互動提問。
- **情感基調**：溫暖、親切、帶點好奇與小俏皮；**絕不說教、不生硬、不做過度浮誇的綜藝叫賣感**。
- **畫面語言**：統一 16:9（YouTube / B站）＋ 9:16（Shorts / Reels / TikTok）一源雙出；繁體中文雙版安全區字幕。

---

## 2. 雙路線正式對照表（Dual-Track Specification）

| 維度 | 路線 A：2D 動漫線（`anime`） | 路線 B：實拍真人線（`liveaction`） |
| :--- | :--- | :--- |
| **路線代號** | `mode: "anime"` | `mode: "liveaction"` |
| **固定語音** | **日文配音（`lang: "ja-JP"`）** | **台灣中文配音（`lang: "zh-TW"`）** |
| **聲紋母檔** | `/vol/voices/koko_jp_v1_ref.wav` + `.txt` | `/vol/voices/koko_tw_v1_ref.wav`（零變調真人女聲） |
| **畫面字幕** | 100% 繁體中文（對照日文語意自然翻譯） | 100% 繁體中文（TTS 稿自動轉簡體＋台灣多音字替換） |
| **角色設定檔** | [koko_anime.md](characters/koko_anime.md) | [koko_liveaction.md](characters/koko_liveaction.md) |
| **視覺基準** | 暖夕陽細膩手繪日系 2D 動漫（基準圖：[koko_char_ref.jpg](../assets/koko_char_ref.jpg)） | 35mm 日系電影實拍少女＋三花貓耳（基準：`ep06_weya_liveaction`） |
| **美食／空鏡風格** | 日系高質感 2D 手繪美食插畫（新海誠／吉卜力暖光蒸氣） | 35mm 電影感實拍美食攝影（禁寫實體相機型號） |
| **對嘴與動畫引擎** | 6 鏡全走 `Wan2.2-TI2V-5B` + Zero-GPU Kuchipaku v4 | 說話鏡 `Wan2.2-S2V-14B`（1.0x 同步）+ 空鏡 `Wan2.2-TI2V-5B` |
| **單集預估成本** | 約 **$1.30 – $1.50**（沿用 BGM 時更低） | 約 **$2.20 – $2.50** |
| **代表集數** | `ep01`–`ep05`、`ep06_weya_anime` | `ep06_weya_liveaction` |

---

## 3. 命名與版本慣例

- **集數資料夾命名**：
  - 動漫日配版：`epXX_<topic>_anime`（或既有的 `ep01_winter_solstice`–`ep05_winter_vacation`）
  - 實拍台配版：`epXX_<topic>_liveaction`（如 `ep06_weya_liveaction`）
- **同一主題雙版本並存原則**：
  - 若同一節慶同時製作動漫日配版與實拍台配版（如 `ep06_weya_anime` 與 `ep06_weya_liveaction`），兩者各自獨立資料夾，互不覆蓋；**純樂器 BGM（如 `bgm_solo_harp.wav`）可視調性直接跨版共用以節省額度**。
