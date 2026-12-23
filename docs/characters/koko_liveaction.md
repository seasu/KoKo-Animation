# 角色檔案：KoKo（實拍真人版 · 台灣中文配音線）

- **角色 ID**：`koko_liveaction`
- **所屬路線**：實拍真人 S2V 線（`mode: "liveaction"` / `lang: "zh-TW"`）
- **視覺基準**：`ep06_weya_liveaction`（35mm 日系電影感實拍少女＋圓潤毛絨三花貓耳）
- **聲紋母檔**：`/vol/voices/koko_tw_v1_ref.wav`（零變調台灣真人女聲原音）
- **對嘴引擎**：`Wan2.2-S2V-14B`（H100 / A100，1.0x 原速原生對嘴與眼神演技）

---

## 1. 角色人設與個性調性

- **基本設定**：彷彿從動漫走進現實咖啡廳的 17 歲台灣鄰家少女感「可可」，戴著自然毛絨的三花貓耳，像朋友一樣坐在對面跟你聊台灣年節美食與冷知識。
- **性格關鍵字**：親切自然、口語生活化、帶點驚訝吐槽與暖心祝福。
- **說話調性（台灣中文配音）**：
  - 道地台灣日常口語（例如「你知道嗎？」「超有學問喔！」「超刺激的吧！」「紅包拿滿滿喔！」）。
  - **禁用中國大陸用語與捲舌播音腔**；TTS 語音稿必經 `prepare_tts_text()` 轉簡體＋台灣多音字替換（如 `刈包→挂包`、句尾 `喔→哦`），畫面字幕維持 100% 繁體中文。
  - **禁止任何 Pitch-Shift 變調**，只套用 v5 暖聲 EQ 鏈。

---

## 2. 外觀一致性鎖定（Visual Anchors）

1. **顏值與光影風格**：
   - `Japanese live-action cinema, 50mm f/1.2, soft luminous skin, baby-face 17yo East Asian girl`
   - 切忌只寫 `raw documentary realism`（容易顯老或路人感）。
2. **標誌性三花元素**：
   - 圓潤毛絨三花貓耳（`rounded fluffy calico cat ears`），搭配柔順深棕／微捲中長髮與空氣瀏海。
   - 招牌冬季穿搭：米白粗針織毛衣＋磚紅／酒紅針織圍巾，維持與動漫版一致的品牌色系。
3. **跨鏡頭鎖臉流程**：
   - Shot 1 先用 `Z-Image-Turbo` 定妝盲測鎖定單一底圖，後續說話鏡（Shot 3、Shot 6 等）一律以 **`Qwen-Image-Edit`** 鎖臉換手勢、表情與日夜光影。

---

## 3. 標準 Prompt 範本

### Shot 1 定妝底圖（`Z-Image-Turbo`）
```text
Japanese live-action cinema, 50mm f/1.2, soft luminous skin, baby-face 17yo East Asian girl with rounded fluffy calico cat ears, soft brown wavy hair with airy bangs, wearing oversized cream knit sweater and deep terracotta red knit scarf, cozy warm cafe interior by sunlit window, gentle curious expression looking at lens, shallow depth of field, 35mm film grain
```

### 後續說話鏡鎖臉（`Qwen-Image-Edit`）
```text
Keep the exact same girl face, hairstyle, rounded fluffy calico cat ears, cream knit sweater and terracotta red scarf from the reference image. [INSERT NEW POSE, EXPRESSION, AND LIGHTING HERE], 50mm f/1.2, Japanese live-action cinema, soft luminous skin
```

### 實拍美食空鏡（`Z-Image-Turbo`，嚴禁寫攝影機型號）
```text
35mm food photography close-up of [INSERT TAIWANESE DISH], rising natural steam, warm restaurant amber lighting, shallow depth of field, rich textures, natural 35mm film grain, no people, no hands, no chopsticks
```
