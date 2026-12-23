# KoKo Studio 自動社群發佈架構規格書（Publishing Spec v1）

> **核心原則**：**$0 官方免費 API、零陸資平台（不含 TikTok / B站）、跨電腦金鑰安全託管（Modal Secrets）、防重複發佈（Idempotent）**。

---

## 1. 支援平台與分期規劃

| 階段 | 平台 | 上傳素材 | 官方免費 API | 排程 / 導流機制 |
| :--- | :--- | :---: | :--- | :--- |
| **Phase 1** | **YouTube（正片）** | `16x9` MP4 + `cover_16x9.png` | YouTube Data API v3 | 原生 `publishAt` 排程＋依路線自動歸入播放清單 |
| **Phase 1** | **YouTube Shorts** | `9x16` MP4 | YouTube Data API v3 | 原生 `publishAt` 排程＋自動帶 `#Shorts` |
| **Phase 1** | **Facebook 粉專 Reels** | `9x16` MP4 | Meta Graph API | 支援排程；實測既有的 FB→IG 自動連動（若 API 不觸發可同組 Token 補接 IG） |
| **Phase 1** | **Threads** | `9x16` MP4 | Meta Threads API | 透過公開暫存 URL 拉檔，短提問互動文案 |
| **Phase 2** | **X.com (Twitter)** | `16x9` 或 `9x16` MP4 | X Free Tier API（500則/月） | 主文僅發原生影片（防限流），自動在**第一則留言（Reply）**補上 YouTube 連結 |
| **Phase 2** | **Bluesky** | `9x16` 或 `16x9` MP4 | AT Protocol（免審核） | 直接上傳 60s 內 MP4 原生影片 |

---

## 2. 雙路線發佈分流策略

- **2D 動漫日配線（`mode: "anime"`, `lang: "ja-JP"`）**：
  - 主打 YouTube（正片＋Shorts）、X.com（日文＋繁中雙語標籤攻日本動漫圈）、Bluesky、Facebook / Threads。
- **實拍台配線（`mode: "liveaction"`, `lang: "zh-TW"`）**：
  - 主打 YouTube（正片＋Shorts）、Facebook Reels（連動 IG）、Threads（台灣在地互動提問）。

---

## 3. 安全金鑰管理（Modal Secret：`koko-social-secrets`）

**嚴禁把任何 Token / Client Secret 寫進 GitHub！** 統一建立一個 Modal Secret：

```bash
modal secret create koko-social-secrets \
  YOUTUBE_CLIENT_ID="..." \
  YOUTUBE_CLIENT_SECRET="..." \
  YOUTUBE_REFRESH_TOKEN="..." \
  YOUTUBE_PLAYLIST_ANIME="..." \
  YOUTUBE_PLAYLIST_LIVEACTION="..." \
  META_PAGE_ID="..." \
  META_PAGE_ACCESS_TOKEN="..." \
  THREADS_USER_ID="..." \
  THREADS_ACCESS_TOKEN="..." \
  X_API_KEY="..." \
  X_API_SECRET="..." \
  X_ACCESS_TOKEN="..." \
  X_ACCESS_SECRET="..." \
  BLUESKY_HANDLE="yourname.bsky.social" \
  BLUESKY_APP_PASSWORD="..." \
  PUBLIC_MEDIA_BASE_URL="https://pub-xxxx.r2.dev"
```

> **關於 Meta / Threads 影片拉取 URL**：Meta Graph API 與 Threads API 需提供公開可讀取的 MP4 URL。推薦使用 **Cloudflare R2（每月 10GB 永久免費＋免流量費）** 作為短暫中繼，發佈完成後自動清理。

---

## 4. 防重複發佈與標準指令

每集資料夾包含：
- `episodes/<episode_id>/publish.json`：各平台標題、文案、Hashtags、排程時間（可自動生成再微調）。
- `episodes/<episode_id>/publish_log.json`：已發佈平台的 `post_id` / `url` / `timestamp`，重跑時自動跳過已成功平台（除非明確加 `--force`）。

```bash
# 1. 由 script.json 自動產生 publish.json 草稿
python3 publish.py --episode episodes/ep07_template --init-config

# 2. 零成本預覽所有平台文案、標籤與排程時間（不呼叫任何 API）
python3 publish.py --episode episodes/ep07_template --dry-run

# 3. 透過 Modal 雲端安全讀取 Secret 執行發佈（Phase 1）
modal run publish.py --episode episodes/ep07_template --platforms youtube_16x9,youtube_shorts,facebook,threads

# 4. 加上 Phase 2（X.com + Bluesky）
modal run publish.py --episode episodes/ep07_template --platforms x,bluesky
```

---

## 5. GitHub Actions 自動發佈與回寫（`.github/workflows/publish.yml`）

- **手動一鍵發佈（`workflow_dispatch`）**：在 GitHub Actions 網頁或手機 App 輸入 `episode`、`platforms`（預設 `dry_run: true` 防誤觸），跑完自動將 `publish_log.json` 與 `PUBLISH_HISTORY.md` commit 回 `main`。
- **每日定時掃描（`schedule` Cron）**：每天台灣時間 `18:00`（`0 10 * * *` UTC）自動掃描 `episodes/*/publish.json`，到期且未發佈的平台自動送出。
- **GitHub Repo Secrets 只需設定 2 個 Modal 金鑰**（`MODAL_TOKEN_ID`、`MODAL_TOKEN_SECRET`），所有社群 Token 集中放在 Modal Secret `koko-social-secrets` 即可，免重複維護。

---

## 6. 實體影音檔案保存策略（三層 $0 方案）

單集雙版母帶（16:9 + 9:16）合計僅約 **25 MB**（一年 50 集約 **1.25 GB**）：

1. **GitHub（永久免費文字層）**：只放程式碼、`script.json`、`publish.json`、`publish_log.json`、`PUBLISH_HISTORY.md`、角色參照圖；**不放任何 MP4 / WAV**。
2. **Modal Volume `anime-studio-cache`（工作熱層）**：放模型快取、聲紋檔與進行中集數。發佈完成確認無誤後，可安全清除中間檔（`clips/`、試音檔）釋放空間。
3. **冷備份母帶層（Google Drive 5 TB Google One，永久保存 `final/` 與路線資產）**：
   - YouTube 會二次壓縮畫質，未來剪年度合輯或重配音時仍需要無損母帶。
   - **官方 Google Drive 歸檔結構**（根目錄 `KoKo-Animation`，Folder ID：`1ZDwUZW7mrAsg5Jf290X8vUlCnPdXUMag`）：
     ```text
     KoKo-Animation/ (1ZDwUZW7mrAsg5Jf290X8vUlCnPdXUMag)
     ├── anime_jp/ (1SnieLLAVxYRtPBlr6ZIPQOAoDt6fknPJ)
     │   ├── assets/ (19DKlTA5xJMZ1v98UfC1kTyaW5SPmOt4N)
     │   │   ├── koko_jp_v1_ref.wav / .txt
     │   │   ├── koko_char_ref.jpg
     │   │   └── koko_mouth_sprites.npz      # 動漫線專屬 Kuchipaku v4 口型精靈圖
     │   └── episodes/ (1Vh8yXFs5s8qizIIhZ-xUQCizeF_r-eai)
     │       └── <episode_id>/               # 內含 *_16x9_*.mp4 & *_9x16_*.mp4 雙版母帶
     └── liveaction_tw/ (1BPKVpGdkPFSfdep6hp0STb6PMm03V7-W)
         ├── assets/ (1Tp7J_nm6ELBBgbezWeKuyLYIoF_hRkDW)
         │   └── koko_tw_v1_ref.wav          # 實拍線專屬台灣女聲母檔（走 S2V 原生對嘴）
         └── episodes/ (1fXqiCXPVU_1knO3xDrWXCkLa5QA3sLEb)
             └── <episode_id>/               # 內含 *_16x9_*.mp4 & *_9x16_*.mp4 雙版母帶
     ```
   - **分類原則**：**路線分目錄（`anime_jp/` vs `liveaction_tw/`，各自獨立 `assets/` 與 `episodes/`）、畫幅看檔名（`_16x9_` vs `_9x16_` 放同一集資料夾）**。
   - **發佈暫存直連 URL（給 Meta / Threads 拉片用）**：使用 Modal 臨時端點或 Cloudflare R2（每月 10 GB 免費），發完即可清理。
