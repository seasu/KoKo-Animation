# KoKo-Animation — KoKo Studio Pipeline v5

Zero-Cost Cloud AI 短影音全自動製片工作流（基於 [Modal.com](https://modal.com) Serverless GPU 與持久化 Volume `anime-studio-cache`），一源雙出 **16:9 橫屏（YouTube / B站）** 與 **9:16 豎屏（Shorts / Reels / TikTok）** 廣電級 MP4 母帶。

支援雙路線（詳見 [docs/BRAND_AND_STYLES.md](docs/BRAND_AND_STYLES.md)）：
- **2D 動漫線（`anime` · 日文配音 `ja-JP`）**：以 [koko_char_ref.jpg](assets/koko_char_ref.jpg) 鎖定角色，全走 `Wan2.2-TI2V-5B` + 純 CPU OpenCV 口型引擎（`/vol/voices/koko_mouth_sprites.npz`）。角色卡：[koko_anime.md](docs/characters/koko_anime.md)。
- **實拍真人線（`liveaction` · 台灣中文配音 `zh-TW`）**：`Z-Image-Turbo` + `Qwen-Image-Edit` + `Qwen3-TTS-Base`（台灣真人女聲）+ `ACE-Step 1.5 XL Turbo` + `Wan2.2-S2V-14B` + `Wan2.2-TI2V-5B` + CPU FFmpeg 母帶合成。角色卡：[koko_liveaction.md](docs/characters/koko_liveaction.md)。

完整技術架構請參閱 [docs/PIPELINE_V5_SPEC.md](docs/PIPELINE_V5_SPEC.md)，集數排程與待辦請參閱 [BACKLOG.md](BACKLOG.md)。

---

## 目錄結構

```text
KoKo-Animation/
├── studio.py                     # 統一編排器入口 (`modal run studio.py ...`)
├── koko_studio/
│   ├── config.py                 # Modal Volume 路徑、模型 ID 與預設參數
│   ├── schema.py                 # script.json 資料模型與欄位驗證
│   ├── text_utils.py             # 台灣多音字/繁轉簡守門、ASS 雙版字幕產生器
│   ├── audio_utils.py            # 暖聲 EQ、單樂器 BGM 與側鏈閃避混音濾鏡鏈
│   ├── video_utils.py            # S2V num_clip 計算、Frame-0 封面、9:16 智慧裁切
│   ├── kuchipaku.py              # Zero-GPU Real-Art Kuchipaku v4 動漫口型引擎
│   ├── s2v_patch.py              # Wan2.2 4D PyTorch 原生 SDPA 補丁（免編譯 flash-attn）
│   └── modal_images.py           # Zero-Rebuild 固定 Modal 容器映像檔定義
├── episodes/
│   └── ep07_template/
│       └── script.json           # v5 實拍台灣配音範例腳本
├── docs/
│   └── PIPELINE_V5_SPEC.md       # 完整技術規格書
└── tests/                        # 本地單元測試（驗證腳本、字幕、濾鏡與防呆規則）
```

---

## 快速開始

### 1. 登入 Modal（確認使用 `seasuwang` workspace）
```bash
uv tool install modal
modal token new
```

### 2. 分階段執行（搭配三道品管門檻 QA Gates）

```bash
# Gate 1：產出關鍵影格（Z-Image-Turbo + Qwen-Image-Edit 鎖臉）
modal run studio.py --episode episodes/ep07_template --stage keyframes --download

# 單鏡不滿意，花 ~$0.01 換 seed 重拍第 2 鏡
modal run studio.py --episode episodes/ep07_template --stage keyframes --shots 2 --seed-offset 101 --download

# Gate 2：產出台灣女聲配音 + 單樂器 BGM
modal run studio.py --episode episodes/ep07_template --stage audio --download

# 單句重錄第 4 鏡配音
modal run studio.py --episode episodes/ep07_template --stage audio --shots 4 --download

# Step 4：平行算圖（S2V 說話鏡頭走 H100/A100，空鏡/美食走 L40S）
modal run studio.py --episode episodes/ep07_template --stage render

# Gate 3：4-Core CPU 快速母帶合成（~$0.01，~1 分鐘產出 16:9 + 9:16）
modal run studio.py --episode episodes/ep07_template --reassemble-only --download

# 自動化品管檢查（Gate 1–3）
modal run studio.py --episode episodes/ep07_template --stage qa

# 查詢 Modal Volume 所有集數進度 / 下載成片
python3 scripts/vol_sync.py status
python3 scripts/vol_sync.py download ep06_weya_liveaction --target final
```

### 3. 本地驗證測試（免 GPU、免網路）
```bash
python3 -m pytest
```
