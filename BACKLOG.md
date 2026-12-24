# KoKo Studio 製片工作清單（Production Backlog & Roadmap）

> **單一真相來源**：本檔記錄所有集數狀態、發布檔期、雙路線對應與技術升級待辦。  
> **雙路線規則**：`anime`（2D 動漫線）固定 **日文配音（`ja-JP`）**；`liveaction`（實拍真人線）固定 **台灣中文配音（`zh-TW`）**。詳見 [docs/BRAND_AND_STYLES.md](docs/BRAND_AND_STYLES.md)。

---

## 1. 集數製片總表（Episodes）

| 集數 ID | 主題 | 預定發布日 | 路線 / 語音 | 狀態 | Gate 1 (影格) | Gate 2 (音訊) | Gate 3 (母帶) | 備註 |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| `ep01_winter_solstice` | 冬至 | 2026-12-22 | `anime` / `ja-JP` | ✅ 完成 | ✅ | ✅ | ✅ | Modal Volume 已存雙版母帶 |
| `ep02_christmas_secrets` | 聖誕節 | 2026-12-25 | `anime` / `ja-JP` | ✅ 完成 | ✅ | ✅ | ✅ | v5.3.9 重製完成（分割大字封面 + Kuchipaku v4.2），已原地更新至 Google Drive |
| `ep03_new_years_day` | 元旦 | 2027-01-01 | `anime` / `ja-JP` | ✅ 完成 | ✅ | ✅ | ✅ | v5.3.9 重製完成（分割大字封面 + Kuchipaku v4.2），已原地更新至 Google Drive |
| `ep04_minor_cold` | 小寒 | 2027-01-05 | `anime` / `ja-JP` | ✅ 完成 | ✅ | ✅ | ✅ | v5.3.9 重製完成（分割大字封面 + Shot 1/5/6 Kuchipaku v4.2，Shot 3 保留原大跳躍歡呼），已原地更新至 Google Drive |
| `ep05_winter_vacation` | 寒假 | 2027-01-21 | `anime` / `ja-JP` | ✅ 完成 | ✅ | ✅ | ✅ | v5.3.9 重製完成（分割大字封面 + Shot 3/5/6 Kuchipaku v4.2，Shot 1 保留原大跳躍歡呼），已原地更新至 Google Drive |
| `ep06_weya_liveaction` | 尾牙（實拍實驗版） | 2027-01-23 | `liveaction` / `zh-TW` | ✅ 完成 | ✅ | ✅ | ✅ | 首支實拍真人 S2V＋台配驗證成功 |
| **`ep06_weya_anime`** | **尾牙（2D 動漫正式版）** | **2027-01-23** | **`anime` / `ja-JP`** | ✅ **完成** | ✅ | ✅ | ✅ | 使用者驗收通過！已存 Google Drive `anime_jp/episodes/ep06_weya_anime/` 與 `publish.json` |
| **`ep07_spring_cleaning`** | **送神＆年前大掃除／辦年貨** | **2027-01-31** | **`anime` / `ja-JP`** | ✅ **完成** | ✅ | ✅ | ✅ | 51s 雙版母帶完成（分割大字封面 + Kuchipaku v4.2 + 純木吉他），已存 Google Drive `anime_jp/episodes/ep07_spring_cleaning/` |
| **`ep08_lunar_new_year_eve`** | **除夕圍爐年夜飯** | **2027-02-05** | **`anime` / `ja-JP`** | ✅ **完成** | ✅ | ✅ | ✅ | 55s 雙版母帶一次過三道品管（零重拍！），已存 Drive 並排程 YouTube |
| `ep09_lunar_new_year_day` | 大年初一走春拜年 | 2027-02-06 | `anime` / `ja-JP` | 📋 規劃中 | ⬜ | ⬜ | ⬜ | 廟宇祈福、刮刮樂 |
| `ep10_lantern_festival` | 元宵節賞燈吃元宵 | 2027-02-20 | `anime` / `ja-JP` | 📋 規劃中 | ⬜ | ⬜ | ⬜ | 燈會、猜燈謎、冬季最終回 |

---

## 2. 系統與工作流待辦（Engineering & Asset Backlog）

### 高優先（P0）
- [ ] **製作 `ep06_weya_anime`**：確認是否沿用 Modal 上已存在的 `ep06_weya_liveaction/vo_jp/` 與 `bgm_solo_harp.wav`，以 `koko_char_ref.jpg` 跑 6 張動漫關鍵影格 → TI2V-5B → Kuchipaku v4 → 雙版母帶。
- [ ] **補上 `studio.py` 封面大字與片尾漸暗字卡支援**：對齊 `ep06_weya_liveaction` 的開頭黃字雙行標題封面與片尾漸暗字幕卡。
- [ ] **匯入舊電腦歷史檔案**：明天把舊電腦的 `ep01`–`ep06` 原始 `script.json` 同步進本 Repo 留存版本紀錄。

### 中優先（P1）
- [x] **自動社群發佈引擎 v5.1.0**（`publish.py` + `docs/PUBLISHING_SPEC.md`：YouTube 16:9/Shorts、Facebook Reels、Threads、X.com、Bluesky）。
- [ ] **綁定社群 API 金鑰（`koko-social-secrets`）**：建立 Google Cloud OAuth（YouTube）、Meta Page/Threads Token、Cloudflare R2 免費暫存桶，並實測 FB→IG 連動。
- [ ] **情緒參考音庫（Emotion-Indexed Reference Bank）**：為 `koko_tw` 與 `koko_jp` 各補齊 `curious` / `surprised` / `warm` 3 段 5 秒參考音上傳 `/vol/voices/`。
- [ ] **`Wan2.2-S2V-14B` 推論加速**：測試 FP8 量化 / SageAttention / TeaCache，目標把實拍版單集成本從 $2.30 壓到 $1.20 以內。
- [ ] **Whisper 反向聽寫自動 QA 整合**：在 `--stage qa` 啟用 `faster-whisper` 自動比對 TTS 語音與腳本一致度。

### 低優先（P2）
- [ ] **KoKo 官方網站（GitHub Pages）**：善用 Public Repo 免費 GitHub Pages（`https://seasu.github.io/KoKo-Animation/`），展示 KoKo 角色介紹、雙路線作品集與 `PUBLISH_HISTORY.md` 自動連動各平台影片連結。
- [ ] **評估 `MediaTek-Research/BreezyVoice`**：台灣繁中原生注音標記 TTS 測試，免繁簡轉換。
- [ ] **多角色擴充**：如未來新增配角，於 `docs/characters/<char_id>.md` 與 `koko_studio/characters.py` 註冊。

---

## 3. 每集標準驗收清單（3-Gate Checklist）

每開拍一集，依序勾選以下三道門檻，未通過絕不進下一階段：
1. **Gate 1（關鍵影格視覺 QA）**：檢查三花左右配色、手指數、無多餘攝影機/雜物、構圖符合 9:16 裁切安全區。
2. **Gate 2（配音與配樂音訊 QA）**：逐句試聽（動漫線確認日文自然流暢；實拍線確認零大陸腔/廣東話/多音字/機械音），確認 BGM 乾淨單樂器無雜音。
3. **Gate 3（16:9 & 9:16 雙版母帶 QA）**：檢查第 0 幀明亮無殘影、字幕不遮臉、9:16 裁切主體居中、收尾不截斷。
